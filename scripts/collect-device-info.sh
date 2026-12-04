#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_FILE="${1:-$ROOT_DIR/evidence/adb-device-snapshot.txt}"
mkdir -p "$(dirname "$OUT_FILE")"

{
  echo "=== TIMESTAMP ==="
  date -Iseconds
  echo ""
  echo "=== ADB DEVICES ==="
  adb devices -l
  echo ""
  echo "=== LSUSB ==="
  lsusb
  echo ""
  echo "=== KEY DEVICE PROPERTIES ==="
  adb shell getprop | grep -E "ro\.product\.|ro\.build\.fingerprint|ro\.build\.version\.|ro\.boot\.|ro\.hardware|ro\.board|ro\.mediatek|ro\.vendor\.mtk|ro\.oem_unlock|sys\.oem_unlock|ro\.crypto|sys\.boot\.reason|persist\.sys\.boot\.reason" | sort
  echo ""
  echo "=== PARTITION LAYOUT (by-name) ==="
  adb shell 'ls -la /dev/block/by-name 2>/dev/null || ls -la /dev/block/platform/bootdevice/by-name 2>/dev/null'
} > "$OUT_FILE"

echo "Snapshot guardado en: $OUT_FILE"
