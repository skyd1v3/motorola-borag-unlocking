#!/usr/bin/env bash
set -euo pipefail

# Instala reglas udev para MediaTek (BROM/Preloader/ADB) e impide que ModemManager
# secuestre /dev/ttyACM* durante el handshake de mtkclient.
# Compatible con Ubuntu/Debian (plugdev/dialout), Fedora (dialout) y Arch (uucp).

if [[ $EUID -ne 0 ]]; then
  echo "Ejecuta este script con sudo:"
  echo "  sudo $0"
  exit 1
fi

TARGET_USER="${SUDO_USER:-$USER}"
RULE_FILE="/etc/udev/rules.d/52-mtk-borag.rules"

cat > "$RULE_FILE" <<'EOF'
# MediaTek BROM (0e8d:0003), Preloader (0e8d:2000), META (0e8d:0b40 / 2007), ADB/MTP (0e8d:201d)
SUBSYSTEM=="usb", ATTR{idVendor}=="0e8d", MODE="0666", TAG+="uaccess"
# Evita que ModemManager envíe comandos AT y corrompa el handshake BROM/Preloader
ATTRS{idVendor}=="0e8d", ENV{ID_MM_DEVICE_IGNORE}="1"
ATTRS{idVendor}=="0e8d", ATTRS{idProduct}=="0003", ENV{ID_MM_DEVICE_IGNORE}="1"
ATTRS{idVendor}=="0e8d", ATTRS{idProduct}=="2000", ENV{ID_MM_DEVICE_IGNORE}="1"
ATTRS{idVendor}=="0e8d", ATTRS{idProduct}=="0b40", ENV{ID_MM_DEVICE_IGNORE}="1"
EOF

echo "[+] Regla udev instalada en $RULE_FILE"

ADDED_GROUPS=()
for grp in plugdev dialout uucp; do
  if getent group "$grp" >/dev/null 2>&1; then
    usermod -aG "$grp" "$TARGET_USER"
    ADDED_GROUPS+=("$grp")
  fi
done

if [[ ${#ADDED_GROUPS[@]} -gt 0 ]]; then
  echo "[+] Usuario '$TARGET_USER' agregado a grupos disponibles: ${ADDED_GROUPS[*]}"
else
  echo "[*] No se encontraron grupos plugdev/dialout/uucp (MODE=0666 + TAG+=uaccess ya otorga acceso)."
fi

udevadm control --reload-rules
udevadm trigger
echo "[+] Reglas udev recargadas."

if systemctl is-active --quiet ModemManager 2>/dev/null; then
  echo "[!] ModemManager está activo. La regla ID_MM_DEVICE_IGNORE debería evitar que toque 0e8d."
  echo "    Si notas interferencias durante pruebas BROM/Preloader, puedes pausarlo temporalmente con:"
  echo "      sudo systemctl stop ModemManager"
fi

if [[ ${#ADDED_GROUPS[@]} -gt 0 ]]; then
  echo "[*] Cierra sesión y vuelve a iniciar (o ejecuta 'newgrp ${ADDED_GROUPS[0]}') si necesitás el grupo en esta terminal."
fi
