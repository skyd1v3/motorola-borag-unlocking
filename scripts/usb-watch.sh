#!/usr/bin/env bash
set -euo pipefail

# Observa en vivo la aparición/desaparición de dispositivos USB MediaTek (VID 0e8d)
# para identificar exactamente en qué modo arranca el Moto E22 (borag):
#   0e8d:0003 -> MTK BROM (BootROM real, vulnerable a kamakiri2 en MT6765)
#   0e8d:2000 -> MTK Preloader VCOM (ventana de 1-3s; requiere crash a BROM o DA firmado + Carbonara)
#   0e8d:0b40 -> Motorola/MTK META mode (NO usable por mtkclient)
#   0e8d:2007 -> MTK META/ATCI
#   0e8d:201d -> Android ADB/MTP
#   22b8:*    -> Motorola Fastboot / ADB

echo "Observando eventos USB para VID 0e8d / 22b8 (Ctrl+C para salir)..."
echo "Estado inicial:"
lsusb | grep -iE "0e8d|22b8|mediatek|motorola" || echo "  (ninguno conectado)"
echo "---"

prev=""
while true; do
  curr="$(lsusb | grep -iE "0e8d|22b8|mediatek|motorola" || true)"
  if [[ "$curr" != "$prev" ]]; then
    ts="$(date '+%H:%M:%S.%3N')"
    if [[ -z "$curr" ]]; then
      echo "[$ts] DESCONECTADO"
    else
      while IFS= read -r line; do
        tag="OTRO"
        case "$line" in
          *"0e8d:0003"*) tag="BROM (0e8d:0003) <-- OBJETIVO IDEAL" ;;
          *"0e8d:2000"*) tag="PRELOADER (0e8d:2000) <-- VCOM Preloader" ;;
          *"0e8d:0b40"*) tag="META MODE (0e8d:0b40) <-- No usable por mtkclient" ;;
          *"0e8d:2007"*) tag="META/ATCI (0e8d:2007)" ;;
          *"0e8d:201d"*) tag="ANDROID ADB/MTP (0e8d:201d)" ;;
          *"22b8:"*)     tag="MOTOROLA FASTBOOT/ADB" ;;
        esac
        echo "[$ts] [$tag] $line"
      done <<< "$curr"
    fi
    prev="$curr"
  fi
  sleep 0.15
done
