import json
import os
import pathlib
import stat
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _write_executable(path: pathlib.Path, content: str) -> None:
    path.write_text(content)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def test_fresh_user_install_and_shortcuts():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        fake_home = tmp_path / "home"
        fake_home.mkdir()
        fake_bin = tmp_path / "bin"
        fake_bin.mkdir()
        fake_py = tmp_path / "py"
        fake_py.mkdir()
        log_file = tmp_path / "calls.jsonl"

        # Force install.sh to take the native branch instead of flatpak-spawn --host
        _write_executable(fake_bin / "flatpak-spawn", "#!/bin/sh\nexit 1\n")

        for tool in ("kwriteconfig6", "qdbus6", "systemctl"):
            _write_executable(
                fake_bin / tool,
                f"""#!/usr/bin/env python3
import json, sys
with open({str(log_file)!r}, "a") as f:
    f.write(json.dumps({{"tool": {tool!r}, "args": sys.argv[1:]}}) + "\\n")
""",
            )

        # Fake dbus module that records KGlobalAccel.setShortcutKeys calls
        (fake_py / "dbus.py").write_text(
            f"""import json

class Int32(int):
    pass

class UInt32(int):
    pass

class Array(list):
    def __init__(self, items=(), signature=None):
        super().__init__(items)
        self.signature = signature

class Struct(tuple):
    def __new__(cls, items, signature=None):
        return super().__new__(cls, items)

class SessionBus:
    def get_object(self, service, path):
        return (service, path)

class Interface:
    def __init__(self, obj, iface):
        self.obj = obj
        self.iface = iface

    def setShortcutKeys(self, action_id, keys, flags):
        plain_keys = [[int(x) for x in seq[0]] for seq in keys]
        with open({str(log_file)!r}, "a") as f:
            f.write(json.dumps({{
                "tool": "kglobalaccel.setShortcutKeys",
                "action_id": list(action_id),
                "keys": plain_keys,
                "flags": int(flags),
            }}) + "\\n")
"""
        )

        env = os.environ.copy()
        env["HOME"] = str(fake_home)
        env["PATH"] = f"{fake_bin}:{env.get('PATH', '')}"
        env["PYTHONPATH"] = f"{fake_py}:{env.get('PYTHONPATH', '')}".rstrip(":")

        proc = subprocess.run(
            ["bash", str(ROOT / "install.sh")],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        assert "¡Listo!" in proc.stdout

        # 1. Effect and script files copied to fresh user's local KWin directories
        effect_dir = fake_home / ".local/share/kwin/effects/gnomeoverview"
        assert (effect_dir / "metadata.json").is_file()
        assert (effect_dir / "contents/ui/ScreenView.qml").is_file()
        assert (effect_dir / "contents/ui/DesktopBar.qml").is_file()
        assert (effect_dir / "contents/ui/main.qml").is_file()

        script_dir = fake_home / ".local/share/kwin/scripts/fullscreenworkspaces"
        assert (script_dir / "metadata.json").is_file()
        assert (script_dir / "contents/code/main.js").is_file()

        calls = [json.loads(line) for line in log_file.read_text().splitlines() if line.strip()]

        # 2. kwinrc plugin & primary-screen defaults written
        kw_calls = [c["args"] for c in calls if c["tool"] == "kwriteconfig6"]
        assert ["--file", "kwinrc", "--group", "Plugins", "--key", "gnomeoverviewEnabled", "true"] in kw_calls
        assert ["--file", "kwinrc", "--group", "Plugins", "--key", "virtualdesktopsonlyonprimaryEnabled", "true"] in kw_calls
        assert ["--file", "kwinrc", "--group", "Plugins", "--key", "fullscreenworkspacesEnabled", "true"] in kw_calls
        assert ["--file", "kwinrc", "--group", "Effect-gnomeoverview", "--key", "DesktopsOnlyOnPrimary", "true"] in kw_calls

        # 3. Effect loaded before shortcuts are registered
        load_idx = next(
            i for i, c in enumerate(calls)
            if c["tool"] == "qdbus6" and c["args"][-2:] == ["org.kde.kwin.Effects.loadEffect", "gnomeoverview"]
        )
        first_shortcut_idx = next(
            i for i, c in enumerate(calls) if c["tool"] == "kglobalaccel.setShortcutKeys"
        )
        assert load_idx < first_shortcut_idx

        # 4. Global shortcuts configured cleanly without conflicts
        shortcuts = {
            c["action_id"][1]: [seq[0] for seq in c["keys"]]
            for c in calls
            if c["tool"] == "kglobalaccel.setShortcutKeys"
        }
        assert shortcuts["Overview"] == []
        assert shortcuts["Window Quick Tile Left"] == []
        assert shortcuts["Window Quick Tile Right"] == []
        assert shortcuts["GNOME Overview"] == [16777250, 268435543]  # Meta, Meta+W
        assert shortcuts["Switch One Desktop to the Left"] == [285212690, 352321554, 16777313]
        assert shortcuts["Switch One Desktop to the Right"] == [285212692, 352321556, 16777314]

        # 5. Systemd user service created and enabled/restarted
        service_file = fake_home / ".config/systemd/user/gnome-meta-scroll.service"
        assert service_file.is_file()
        service_text = service_file.read_text()
        assert f"ExecStart=/usr/bin/python3 {ROOT / 'gnome-meta-scroll/gnome_meta_scroll.py'}" in service_text

        sc_calls = [c["args"] for c in calls if c["tool"] == "systemctl"]
        assert ["--user", "daemon-reload"] in sc_calls
        assert ["--user", "enable", "--now", "gnome-meta-scroll.service"] in sc_calls
        assert ["--user", "restart", "gnome-meta-scroll.service"] in sc_calls


if __name__ == "__main__":
    test_fresh_user_install_and_shortcuts()
    print("PASSED: test_fresh_user_install_and_shortcuts")
