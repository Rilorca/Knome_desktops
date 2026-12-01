#!/usr/bin/env python3
import asyncio
import os
import sys
import time
import evdev
from evdev import ecodes
import pyudev

class MetaScrollManager:
    HI_RES_THRESHOLD = 120

    def __init__(self, debounce_interval=0.18, dbus_interface=None):
        self.debounce_interval = debounce_interval
        self.last_trigger_time = 0.0
        self.pressed_keys = set()
        self.hi_res_accumulator = 0
        self.dbus_interface = dbus_interface
        if self.dbus_interface is None:
            self._init_dbus()

    @property
    def meta_pressed(self):
        return len(self.pressed_keys) > 0

    def release_device_keys(self, device_path):
        self.pressed_keys = {k for k in self.pressed_keys if k[0] != device_path}

    def _init_dbus(self):
        try:
            import dbus
            bus = dbus.SessionBus()
            obj = bus.get_object("org.kde.kglobalaccel", "/component/kwin")
            self.dbus_interface = dbus.Interface(obj, "org.kde.kglobalaccel.Component")
        except Exception as e:
            self.dbus_interface = None

    def trigger_switch(self, direction):
        now = time.time()
        if now - self.last_trigger_time < self.debounce_interval:
            return False
        self.last_trigger_time = now

        action = "Switch One Desktop to the Left" if direction > 0 else "Switch One Desktop to the Right"
        try:
            if not self.dbus_interface:
                self._init_dbus()
            if self.dbus_interface:
                self.dbus_interface.invokeShortcut(action)
                return True
        except Exception as e:
            self._init_dbus()
        return False

    def handle_event(self, event, device_path="default"):
        if event.type == ecodes.EV_KEY:
            if event.code in (ecodes.KEY_LEFTMETA, ecodes.KEY_RIGHTMETA):
                if event.value > 0:
                    self.pressed_keys.add((device_path, event.code))
                else:
                    self.pressed_keys.discard((device_path, event.code))
                    if not self.meta_pressed:
                        self.hi_res_accumulator = 0
        elif event.type == ecodes.EV_REL and self.meta_pressed:
            # Standard wheel: 1 tick == 1 full notch (120 hi-res units)
            if event.code == ecodes.REL_WHEEL and event.value != 0:
                self.hi_res_accumulator = 0
                return self.trigger_switch(event.value)
            elif hasattr(ecodes, "REL_WHEEL_HI_RES") and event.code == ecodes.REL_WHEEL_HI_RES and event.value != 0:
                if self.hi_res_accumulator * event.value < 0:
                    self.hi_res_accumulator = 0
                self.hi_res_accumulator += event.value
                if abs(self.hi_res_accumulator) >= self.HI_RES_THRESHOLD:
                    direction = 1 if self.hi_res_accumulator > 0 else -1
                    self.hi_res_accumulator = 0
                    return self.trigger_switch(direction)
        return False


def is_candidate_device(dev):
    try:
        caps = dev.capabilities()
        has_meta = ecodes.EV_KEY in caps and (
            ecodes.KEY_LEFTMETA in caps[ecodes.EV_KEY] or ecodes.KEY_RIGHTMETA in caps[ecodes.EV_KEY]
        )
        has_wheel = ecodes.EV_REL in caps and (
            ecodes.REL_WHEEL in caps[ecodes.EV_REL]
            or (hasattr(ecodes, "REL_WHEEL_HI_RES") and ecodes.REL_WHEEL_HI_RES in caps[ecodes.EV_REL])
            or ecodes.REL_HWHEEL in caps[ecodes.EV_REL]
            or (hasattr(ecodes, "REL_HWHEEL_HI_RES") and ecodes.REL_HWHEEL_HI_RES in caps[ecodes.EV_REL])
        )
        return has_meta or has_wheel
    except Exception:
        return False


class DeviceWatcher:
    def __init__(self, dev, task):
        self.dev = dev
        self.task = task


async def handle_device(dev, manager):
    try:
        async for event in dev.async_read_loop():
            manager.handle_event(event, dev.path)
    except Exception:
        pass
    finally:
        try:
            dev.close()
        except Exception:
            pass
        manager.release_device_keys(dev.path)


async def monitor_hotplug(watchers, manager):
    loop = asyncio.get_running_loop()
    context = pyudev.Context()
    monitor = pyudev.Monitor.from_netlink(context)
    monitor.filter_by(subsystem='input')
    monitor.start()

    while True:
        device = await loop.run_in_executor(None, monitor.poll, 2.0)
        if device and device.device_node and device.device_node.startswith('/dev/input/event'):
            node = device.device_node
            action = device.action
            if action == 'remove':
                if node in watchers:
                    w = watchers.pop(node)
                    w.task.cancel()
                    try:
                        w.dev.close()
                    except Exception:
                        pass
                    manager.release_device_keys(node)
            elif action == 'add':
                await asyncio.sleep(0.5)  # give permissions/udev time to settle
                if node in watchers:
                    w = watchers.pop(node)
                    w.task.cancel()
                    try:
                        w.dev.close()
                    except Exception:
                        pass
                    manager.release_device_keys(node)
                try:
                    dev = evdev.InputDevice(node)
                    if is_candidate_device(dev):
                        task = asyncio.create_task(handle_device(dev, manager))
                        watchers[node] = DeviceWatcher(dev, task)
                except Exception:
                    pass


async def main():
    manager = MetaScrollManager()
    watchers = {}

    for path in evdev.list_devices():
        try:
            dev = evdev.InputDevice(path)
            if is_candidate_device(dev):
                task = asyncio.create_task(handle_device(dev, manager))
                watchers[dev.path] = DeviceWatcher(dev, task)
        except Exception:
            pass

    asyncio.create_task(monitor_hotplug(watchers, manager))

    while True:
        # Check active watchers and prune dead/stale devices
        for path, w in list(watchers.items()):
            if w.task.done():
                try:
                    w.dev.close()
                except Exception:
                    pass
                del watchers[path]
                continue

            # Proactively check if device was disconnected or destroyed
            try:
                w.dev.active_keys()
            except OSError:
                w.task.cancel()
                try:
                    w.dev.close()
                except Exception:
                    pass
                manager.release_device_keys(path)
                del watchers[path]

        # Scan for any candidate devices that might not have triggered a udev netlink event
        for path in evdev.list_devices():
            if path not in watchers:
                try:
                    dev = evdev.InputDevice(path)
                    if is_candidate_device(dev):
                        task = asyncio.create_task(handle_device(dev, manager))
                        watchers[path] = DeviceWatcher(dev, task)
                except Exception:
                    pass

        await asyncio.sleep(2)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
