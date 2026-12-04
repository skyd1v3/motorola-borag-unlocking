#!/usr/bin/env bash
set -euo pipefail

# Respaldo de la partición `super` (~5.5 GiB, 0x160000000 bytes) del Moto E22 (borag)
# + verificación de espacio libre y SHA-256.
# Recomendado ejecutar en el HOST para máxima estabilidad y velocidad USB (~20-25 MB/s, ~4-5 min).
#
# Uso:
#   ./scripts/backup-super.sh [ruta_al_DA.bin]

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MTK_DIR="$ROOT_DIR/tools/mtkclient"
DA_FILE="${1:-$ROOT_DIR/da_files/Moto-E22.bin}"
OUT_DIR="$ROOT_DIR/dumps/stock-super-$(date +%Y%m%d-%H%M%S)"
LOG_FILE="$ROOT_DIR/evidence/logs/backup-super-$(date +%Y%m%d-%H%M%S).log"

export PATH="$HOME/.local/bin:$PATH"

if [[ ! -f "$DA_FILE" ]]; then
  echo "ERROR: No se encontró el DA file en: $DA_FILE"
  exit 1
fi

# Verificar al menos 6.5 GiB libres en el filesystem destino
mkdir -p "$ROOT_DIR/dumps" "$(dirname "$LOG_FILE")"
AVAIL_KB="$(df -Pk "$ROOT_DIR/dumps" | awk 'NR==2 {print $4}')"
NEED_KB=$((6800 * 1024))
if (( AVAIL_KB < NEED_KB )); then
  echo "ERROR: Espacio insuficiente en $ROOT_DIR/dumps (disponible: $((AVAIL_KB/1024)) MiB, mínimo recomendado: 6800 MiB)."
  exit 1
fi

mkdir -p "$OUT_DIR"

echo "[*] Destino : $OUT_DIR/super.img (~5.5 GiB, 0x160000000 bytes)"
echo "[*] Log     : $LOG_FILE"
echo "[*] Tiempo estimado en USB 2.0 High-Speed: ~4-6 minutos (no mover el cable)."
echo "[*] Desconectá el teléfono, apagalo por completo y enchufalo sin botones"
echo "    cuando aparezca 'Waiting for PreLoader VCOM'."
echo "------------------------------------------------------------"

cd "$MTK_DIR"
rm -f .state
uv run --no-sync python mtk.py r super "$OUT_DIR/super.img" --loader "$DA_FILE" 2>&1 | tee "$LOG_FILE"

EXPECTED_SIZE=$((0x160000000))
ACTUAL_SIZE="$(stat -c%s "$OUT_DIR/super.img")"
echo ""
echo "[*] Tamaño esperado: $EXPECTED_SIZE bytes"
echo "[*] Tamaño obtenido: $ACTUAL_SIZE bytes"
if [[ "$ACTUAL_SIZE" -ne "$EXPECTED_SIZE" ]]; then
  echo "[!] ADVERTENCIA: el tamaño de super.img no coincide con 0x160000000. Revisá el log antes de confiar en este dump."
  exit 1
fi

echo "[*] Calculando SHA-256 (puede tardar ~15-30s por ser 5.5 GiB)..."
sha256sum "$OUT_DIR/super.img" | tee "$OUT_DIR/SHA256SUMS.txt"
ls -lh "$OUT_DIR/super.img"
