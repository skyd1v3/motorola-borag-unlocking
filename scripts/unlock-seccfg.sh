#!/usr/bin/env bash
set -euo pipefail

# Desbloquea el bootloader del Moto E22 (borag) modificando seccfg (v4) vía DA Extensions.
# Requiere haber realizado previamente el respaldo completo con ./scripts/backup-critical.sh.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MTK_DIR="$ROOT_DIR/tools/mtkclient"
DA_FILE="${1:-$ROOT_DIR/da_files/Moto-E22.bin}"
LOG_FILE="$ROOT_DIR/evidence/logs/unlock-seccfg-$(date +%Y%m%d-%H%M%S).log"

export PATH="$HOME/.local/bin:$PATH"

if [[ ! -f "$DA_FILE" ]]; then
  echo "ERROR: No se encontró el DA file en: $DA_FILE"
  exit 1
fi

mkdir -p "$(dirname "$LOG_FILE")"

echo "[*] Log: $LOG_FILE"
echo "[*] Comando: mtk da seccfg unlock --loader $DA_FILE"
echo "[*] Asegurate de que el teléfono esté completamente apagado y enchufalo sin botones"
echo "    cuando aparezca 'Waiting for PreLoader VCOM'."
echo "------------------------------------------------------------"

cd "$MTK_DIR"
rm -f .state
uv run --no-sync python mtk.py da seccfg unlock --loader "$DA_FILE" 2>&1 | tee "$LOG_FILE"
