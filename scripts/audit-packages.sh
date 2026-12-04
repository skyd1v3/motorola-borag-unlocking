#!/usr/bin/env bash
set -euo pipefail

# Inventario read-only por ADB de todos los paquetes, InputMethods y particiones
# dinámicas del Moto E22 (borag) antes de armar el perfil de debloat/degoogle.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_FILE="${1:-$ROOT_DIR/evidence/borag-packages-stock.txt}"
mkdir -p "$(dirname "$OUT_FILE")"

if ! adb get-state >/dev/null 2>&1; then
  echo "ERROR: No hay dispositivo ADB conectado (revisá 'adb devices -l')."
  exit 1
fi

{
  echo "=== TIMESTAMP ==="
  date -Iseconds
  echo ""
  echo "=== DEVICE / LOCK STATE ==="
  adb shell getprop | grep -E "ro\.build\.fingerprint|ro\.boot\.flash\.locked|ro\.boot\.verifiedbootstate|ro\.boot\.slot_suffix|ro\.boot\.veritymode" | sort
  echo ""
  echo "=== INPUT METHODS (ime list -a) ==="
  adb shell ime list -a
  echo ""
  echo "=== DYNAMIC PARTITIONS (/dev/block/mapper) ==="
  adb shell ls -la /dev/block/mapper 2>/dev/null || true
  echo ""
  echo "=== MOUNTS & DISK USAGE ==="
  adb shell 'df -h / /system_ext /product /vendor /vendor_dlkm /odm 2>/dev/null || df -h'
  echo ""
  echo "=== DISABLED PACKAGES ==="
  adb shell pm list packages -d | sort
  echo ""
  echo "=== ALL PACKAGES WITH PATHS (pm list packages -f) ==="
  adb shell pm list packages -f | sort
} > "$OUT_FILE"

echo "[+] Inventario guardado en: $OUT_FILE"
echo ""
echo "=== RESUMEN RÁPIDO ==="
total="$(grep -c '^package:' "$OUT_FILE" || true)"
google="$(grep -icE '^package:.*=(com\.google\.|com\.android\.vending|com\.android\.chrome)' "$OUT_FILE" || true)"
moto="$(grep -icE '^package:.*=(com\.motorola\.|com\.lenovo\.|com\.ontim\.)' "$OUT_FILE" || true)"
bloat="$(grep -icE '^package:.*=(facebook|meta\.|amazon|claro|tim|vivo|tiktok|netflix|booking|opera|aura|ironsource|dti|payjoy)' "$OUT_FILE" || true)"
echo "  Total paquetes         : $total"
echo "  Google / GMS / Chrome  : $google"
echo "  Motorola / Lenovo/Ontim: $moto"
echo "  Posible bloat/carrier  : $bloat"
echo ""
echo "=== INPUT METHODS DETECTADOS ==="
grep -iE "mId=|packageName=|latin|gboard|keyboard|ime" "$OUT_FILE" | head -n 30 || true
