#!/usr/bin/env bash
set -euo pipefail

# Paso completo de desbloqueo para Motorola Moto E22 (borag / Ontim LK):
#   1) Escribe proinfo_unlocked.bin (idéntico al stock salvo proinfo[0xcd9]: 'a' -> 'b')
#      para que ontim_verify.c (0x48028fcc) no re-bloquee seccfg al arrancar.
#   2) Ejecuta `mtk da seccfg unlock` (SECCFG v4 hardware HACC).
#
# Uso:
#   ./scripts/unlock-borag.sh [step1|step2]
#   - step1: escribe únicamente proinfo_unlocked.bin
#   - step2: ejecuta da seccfg unlock

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MTK_DIR="$ROOT_DIR/tools/mtkclient"
DA_FILE="$ROOT_DIR/da_files/Moto-E22.bin"
PROINFO_PATCHED="$ROOT_DIR/dumps/proinfo_unlocked.bin"
STEP="${1:-step1}"
TS="$(date +%Y%m%d-%H%M%S)"

export PATH="$HOME/.local/bin:$PATH"

if [[ ! -f "$DA_FILE" ]]; then
  echo "ERROR: Falta $DA_FILE"
  exit 1
fi
if [[ ! -f "$PROINFO_PATCHED" ]]; then
  echo "ERROR: Falta $PROINFO_PATCHED"
  exit 1
fi

cd "$MTK_DIR"
rm -f .state

case "$STEP" in
  step1)
    LOG="$ROOT_DIR/evidence/logs/write-proinfo-${TS}.log"
    echo "[*] Paso 1/2: Escribiendo proinfo_unlocked.bin (proinfo[0xcd9]: 'a' -> 'b')"
    echo "[*] Log: $LOG"
    echo "[*] Conectá el Moto E22 apagado sin botones cuando pida PreLoader VCOM."
    uv run --no-sync python mtk.py w proinfo "$PROINFO_PATCHED" --loader "$DA_FILE" 2>&1 | tee "$LOG"
    ;;
  step2)
    LOG="$ROOT_DIR/evidence/logs/unlock-seccfg-${TS}.log"
    echo "[*] Paso 2/2: Desbloqueando seccfg (v4)"
    echo "[*] Log: $LOG"
    echo "[*] Desconectá, mantené Power ~12s (apagado) y conectá sin botones cuando pida PreLoader VCOM."
    uv run --no-sync python mtk.py da seccfg unlock --loader "$DA_FILE" 2>&1 | tee "$LOG"
    ;;
  *)
    echo "Uso: $0 [step1|step2]"
    exit 1
    ;;
esac
