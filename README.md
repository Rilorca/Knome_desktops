# Knome Desktops

Una experiencia fiel al flujo de trabajo de **GNOME Shell Workspaces** integrada nativamente en **KDE Plasma 6 (Wayland)**.

![KDE Plasma 6](https://img.shields.io/badge/KDE-Plasma%206-blue?logo=kde)
![Wayland](https://img.shields.io/badge/Display-Wayland-brightgreen)
![License](https://img.shields.io/badge/License-GPLv2-blue.svg)

---

## ✨ Características

- 🔍 **GNOME Overview con KRunner nativo**:
  - Tira superior horizontal de escritorios virtuales al estilo GNOME 40+.
  - Búsqueda integrada completa con Milou/KRunner (abre aplicaciones, busca archivos, calcula operaciones y ejecuta comandos directamente).
  - Activación con solo presionar la tecla **Meta (Super)** o `Meta + W`.
- 🔄 **Navegación con Rueda y Teclado (GNOME-style)**:
  - **En el Overview**: Gira la rueda del mouse o usa `Super + Flecha Izquierda / Derecha` para alternar entre escritorios virtuales.
  - **Global (`Meta + Rueda` y `Meta + Flechas`)**: Mantén presionada `Meta` y gira la rueda del mouse o usa las flechas izquierda/derecha en cualquier ventana o espacio libre para cambiar de escritorio inmediatamente. Soporta ruedas normales y de alta resolución (Logitech MagSpeed, MX Master, etc.).
- 🖥️ **Escritorios virtuales solo en pantalla principal (Multi-monitor perfeccionado)**:
  - Por defecto, los escritorios virtuales solo existen y cambian en el monitor principal.
  - Las pantallas secundarias permanecen estáticas y no se desplazan ni duplican escritorios al navegar.
- 🚫 **Sin hot corner molesto por defecto**:
  - La esquina caliente superior derecha viene desactivada por defecto y puede activarse opcionalmente en la configuración del efecto.
- 🖥️ **Escritorio dedicado para apps en pantalla completa**:
  - Al poner una aplicación en fullscreen, se mueve automáticamente a un escritorio nuevo dedicado con el nombre de la aplicación, y vuelve a su escritorio original al salir (desactivable en *Preferencias del Sistema > Gestión de ventanas > Guiones de KWin > Fullscreen Workspaces*).

---

## 🚀 Instalación rápida

### Opción 1: Un solo comando (Recomendado)

Copia y pega la siguiente línea en tu terminal:

```bash
git clone https://github.com/Rilorca/Knome_desktops.git && cd Knome_desktops && ./install.sh
```

---

### Opción 2: Paso a paso

1. **Clonar el repositorio**:
   ```bash
   git clone https://github.com/Rilorca/Knome_desktops.git
   cd Knome_desktops
   ```

2. **Ejecutar el instalador**:
   ```bash
   ./install.sh
   ```

---

## ⚙️ Requisitos

- **KDE Plasma 6** con **KWin Wayland**.
- **Python 3** con `python-evdev`, `python-pyudev` y `python-dbus` (usados por el instalador y el servicio `Meta + Rueda`).
  - En **Arch / Manjaro / CachyOS**: `sudo pacman -S python-evdev python-pyudev python-dbus`
  - En **Fedora**: `sudo dnf install python3-evdev python3-pyudev python3-dbus`
  - En **Ubuntu / Debian**: `sudo apt install python3-evdev python3-pyudev python3-dbus`
  - *Nota*: Tu usuario debe pertenecer al grupo `input` para leer eventos del ratón (`sudo usermod -aG input $USER` y reiniciar sesión).

---

## 🛠️ ¿Qué hace `install.sh`?

1. Instala y habilita el efecto `gnomeoverview` en `~/.local/share/kwin/effects/gnomeoverview` y el script `fullscreenworkspaces` en `~/.local/share/kwin/scripts/fullscreenworkspaces`.
2. Activa la opción para mantener los escritorios virtuales exclusivamente en la pantalla principal.
3. Carga el efecto en KWin y configura vía `KGlobalAccel` la tecla `Meta` / `Meta+W` para el Overview y `Meta+Flecha Izquierda/Derecha` para navegar entre escritorios.
4. Habilita y arranca el servicio de usuario de systemd `gnome-meta-scroll.service` para el cambio de escritorio con `Meta + Rueda`.

---

## 🧪 Tests

Para ejecutar la suite de pruebas unitarias:

```bash
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install pytest
pytest -v tests
```

---

## 📄 Licencia

GPLv2 o posterior.

