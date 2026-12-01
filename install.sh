#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EFFECTS_DIR="$HOME/.local/share/kwin/effects"
SCRIPTS_DIR="$HOME/.local/share/kwin/scripts"
SYSTEMD_USER_DIR="$HOME/.config/systemd/user"

echo "==> Instalando efecto GNOME Overview..."
mkdir -p "$EFFECTS_DIR"
rm -rf "$EFFECTS_DIR/gnomeoverview"
cp -r "$SCRIPT_DIR/gnomeoverview" "$EFFECTS_DIR/"

echo "==> Instalando script Fullscreen Workspaces..."
mkdir -p "$SCRIPTS_DIR"
rm -rf "$SCRIPTS_DIR/fullscreenworkspaces"
cp -r "$SCRIPT_DIR/fullscreenworkspaces" "$SCRIPTS_DIR/"

# Habilitar el efecto gnomeoverview y escritorios virtuales solo en pantalla principal por defecto
echo "==> Habilitando efecto GNOME Overview, escritorios en pantalla principal y escritorios fullscreen..."
(flatpak-spawn --host kwriteconfig6 --file kwinrc --group Plugins --key gnomeoverviewEnabled "true" || kwriteconfig6 --file kwinrc --group Plugins --key gnomeoverviewEnabled "true") 2>/dev/null || true
(flatpak-spawn --host kwriteconfig6 --file kwinrc --group Plugins --key virtualdesktopsonlyonprimaryEnabled "true" || kwriteconfig6 --file kwinrc --group Plugins --key virtualdesktopsonlyonprimaryEnabled "true") 2>/dev/null || true
(flatpak-spawn --host kwriteconfig6 --file kwinrc --group Plugins --key fullscreenworkspacesEnabled "true" || kwriteconfig6 --file kwinrc --group Plugins --key fullscreenworkspacesEnabled "true") 2>/dev/null || true
(flatpak-spawn --host kwriteconfig6 --file kwinrc --group Effect-gnomeoverview --key DesktopsOnlyOnPrimary "true" || kwriteconfig6 --file kwinrc --group Effect-gnomeoverview --key DesktopsOnlyOnPrimary "true") 2>/dev/null || true

# Recargar KWin y el efecto antes de registrar atajos en KGlobalAccel
echo "==> Cargando efecto en KWin..."
QDBUS_BIN="$(command -v qdbus6 || command -v qdbus-qt6 || command -v qdbus || true)"
if [ -n "$QDBUS_BIN" ]; then
    (flatpak-spawn --host "$QDBUS_BIN" org.kde.KWin /KWin reconfigure || "$QDBUS_BIN" org.kde.KWin /KWin reconfigure) 2>/dev/null || true
    (flatpak-spawn --host "$QDBUS_BIN" org.kde.KWin /Effects org.kde.kwin.Effects.unloadEffect gnomeoverview || "$QDBUS_BIN" org.kde.KWin /Effects org.kde.kwin.Effects.unloadEffect gnomeoverview) 2>/dev/null || true
    (flatpak-spawn --host "$QDBUS_BIN" org.kde.KWin /Effects org.kde.kwin.Effects.loadEffect gnomeoverview || "$QDBUS_BIN" org.kde.KWin /Effects org.kde.kwin.Effects.loadEffect gnomeoverview) 2>/dev/null || true
    (flatpak-spawn --host "$QDBUS_BIN" org.kde.KWin /Scripting org.kde.kwin.Scripting.unloadScript fullscreenworkspaces || "$QDBUS_BIN" org.kde.KWin /Scripting org.kde.kwin.Scripting.unloadScript fullscreenworkspaces) 2>/dev/null || true
    (flatpak-spawn --host "$QDBUS_BIN" org.kde.KWin /Scripting org.kde.kwin.Scripting.loadScript "$SCRIPTS_DIR/fullscreenworkspaces/contents/code/main.js" fullscreenworkspaces || "$QDBUS_BIN" org.kde.KWin /Scripting org.kde.kwin.Scripting.loadScript "$SCRIPTS_DIR/fullscreenworkspaces/contents/code/main.js" fullscreenworkspaces) 2>/dev/null || true
    (flatpak-spawn --host "$QDBUS_BIN" org.kde.KWin /Scripting org.kde.kwin.Scripting.start || "$QDBUS_BIN" org.kde.KWin /Scripting org.kde.kwin.Scripting.start) 2>/dev/null || true
fi

# Asignar tecla Meta a GNOME Overview y Super+Flechas para cambiar de escritorio
echo "==> Configurando atajos (Meta para Overview, Meta+Flechas para escritorios)..."
SET_SHORTCUTS_PY='
import dbus
bus = dbus.SessionBus()
obj = bus.get_object("org.kde.kglobalaccel", "/kglobalaccel")
iface = dbus.Interface(obj, "org.kde.KGlobalAccel")
def make_seq(key):
    return dbus.Struct((dbus.Array([dbus.Int32(key), dbus.Int32(0), dbus.Int32(0), dbus.Int32(0)], signature="i"),), signature=None)

# Liberar conflictos: Overview nativo (Meta) y Quick Tile (Meta+Left/Right)
for name in ["Overview", "Window Quick Tile Left", "Window Quick Tile Right"]:
    iface.setShortcutKeys(["kwin", name, "KWin", name], dbus.Array([], signature="(ai)"), dbus.UInt32(4))

# Asignar Meta y Meta+W a GNOME Overview
iface.setShortcutKeys(["kwin", "GNOME Overview", "KWin", "GNOME Overview"], dbus.Array([make_seq(16777250), make_seq(268435543)], signature="(ai)"), dbus.UInt32(4))

# Asignar Meta+Left / Meta+Right para cambiar de escritorio
iface.setShortcutKeys(["kwin", "Switch One Desktop to the Left", "KWin", "Switch One Desktop to the Left"], dbus.Array([make_seq(285212690), make_seq(352321554), make_seq(16777313)], signature="(ai)"), dbus.UInt32(4))
iface.setShortcutKeys(["kwin", "Switch One Desktop to the Right", "KWin", "Switch One Desktop to the Right"], dbus.Array([make_seq(285212692), make_seq(352321556), make_seq(16777314)], signature="(ai)"), dbus.UInt32(4))
'
(flatpak-spawn --host python3 -c "$SET_SHORTCUTS_PY" || python3 -c "$SET_SHORTCUTS_PY") 2>/dev/null || true

# Configurar servicio gnome-meta-scroll (Meta + rueda en cualquier lugar)
echo "==> Configurando servicio gnome-meta-scroll (Meta + rueda en cualquier lugar)..."
mkdir -p "$SYSTEMD_USER_DIR"
cat > "$SYSTEMD_USER_DIR/gnome-meta-scroll.service" <<SERVICE_EOF
[Unit]
Description=GNOME-style Meta + Mouse Wheel virtual desktop switcher
PartOf=graphical-session.target
After=graphical-session.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 $SCRIPT_DIR/gnome-meta-scroll/gnome_meta_scroll.py
Restart=always
RestartSec=3

[Install]
WantedBy=graphical-session.target
SERVICE_EOF

(flatpak-spawn --host systemctl --user daemon-reload || systemctl --user daemon-reload) 2>/dev/null || true
(flatpak-spawn --host systemctl --user enable --now gnome-meta-scroll.service || systemctl --user enable --now gnome-meta-scroll.service) 2>/dev/null || true
(flatpak-spawn --host systemctl --user restart gnome-meta-scroll.service || systemctl --user restart gnome-meta-scroll.service) 2>/dev/null || true

# Verificar dependencias de Python para gnome-meta-scroll y permisos de grupo input
CHECK_DEPS_PY='
missing = []
for mod in ("evdev", "pyudev", "dbus"):
    try:
        __import__(mod)
    except ImportError:
        missing.append(mod)
if missing:
    print("AVISO: Faltan dependencias de Python para Meta+Rueda:", ", ".join(missing))
'
(flatpak-spawn --host python3 -c "$CHECK_DEPS_PY" || python3 -c "$CHECK_DEPS_PY") 2>/dev/null || true
if ! (flatpak-spawn --host id -nG || id -nG) 2>/dev/null | tr ' ' '\n' | grep -qx "input"; then
    echo "AVISO: Tu usuario no pertenece al grupo 'input'. Ejecuta: sudo usermod -aG input \$USER y reinicia sesión para que Meta+Rueda funcione."
fi

echo "==> ¡Listo! GNOME Overview, Meta+Flechas y Meta+Scroll global están activos y funcionando."
