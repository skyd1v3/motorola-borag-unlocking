#!/usr/bin/env bash
set -euo pipefail

# Wrapper seguro para ejecutar mtkclient usando el entorno uv del workspace
# y guardar SIEMPRE un log completo con --debugmode en evidence/logs/.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MTK_DIR="$ROOT_DIR/tools/mtkclient"
LOG_DIR="$ROOT_DIR/evidence/logs"
mkdir -p "$LOG_DIR"

export PATH="$HOME/.local/bin:$PATH"

if [[ ! -d "$MTK_DIR/.venv" ]]; then
  echo "ERROR: No se encontró el entorno virtual en $MTK_DIR/.venv"
  echo "Ejecuta: (cd \"$MTK_DIR\" && uv sync --frozen --python 3.12)"
  exit 1
fi

if [[ $# -eq 0 ]]; then
  echo "Uso: $0 [opciones_mtk] <comando>"
  echo ""
  echo "Ejemplos de diagnóstico (solo lectura):"
  echo "  $0 printgpt"
  echo "  $0 --loader \"$ROOT_DIR/da_files/extracted/DA.bin\" printgpt"
  echo "  $0 --preloader \"$ROOT_DIR/da_files/extracted/preloader_borag.bin\" printgpt"
  echo "  $0 --crashmode 0 printgpt"
  echo "  $0 da seccfg"
  exit 0
fi

TS="$(date +%Y%m%d-%H%M%S)"
LOG_FILE="$LOG_DIR/mtk-${TS}.log"

echo "[*] Guardando log completo en: $LOG_FILE"
echo "[*] Comando: mtk $* --debugmode"
echo "------------------------------------------------------------"

cd "$MTK_DIR"
# Nota: --debugmode va al final para que el subparser no sobreescriba el flag
uv run --no-sync python mtk.py "$@" --debugmode 2>&1 | tee "$LOG_FILE"
