#!/usr/bin/env bash
set -euo pipefail

# Respaldo obligatorio de particiones críticas del Moto E22 (borag) antes de
# cualquier operación de escritura o desbloqueo.
# Nota: corre sin --debugmode para evitar logs hexadecimales de varios GB.
#
# Uso:
#   ./scripts/backup-critical.sh [ruta_al_DA.bin]

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MTK_DIR="$ROOT_DIR/tools/mtkclient"
DA_FILE="${1:-$ROOT_DIR/da_files/Moto-E22.bin}"
OUT_DIR="$ROOT_DIR/dumps/stock-$(date +%Y%m%d-%H%M%S)"
LOG_FILE="$ROOT_DIR/evidence/logs/backup-$(date +%Y%m%d-%H%M%S).log"

export PATH="$HOME/.local/bin:$PATH"

if [[ ! -f "$DA_FILE" ]]; then
  echo "ERROR: No se encontró el DA file en: $DA_FILE"
  exit 1
fi

mkdir -p "$OUT_DIR" "$(dirname "$LOG_FILE")"

PARTS=(
  seccfg
  lk_a
  lk_b
  boot_a
  boot_b
  vendor_boot_a
  dtbo_a
  vbmeta_a
  vbmeta_system_a
  vbmeta_vendor_a
  proinfo
  sec1
  para
  boot_para
  persist
  protect1
  protect2
  nvcfg
  nvdata
  nvram
)

PART_LIST="$(IFS=,; echo "${PARTS[*]}")"
FILE_LIST=""
for p in "${PARTS[@]}"; do
  FILE_LIST+="${FILE_LIST:+,}$OUT_DIR/${p}.bin"
done

echo "[*] Guardando respaldo crítico en: $OUT_DIR"
echo "[*] Log de progreso: $LOG_FILE"
echo "[*] Particiones (${#PARTS[@]}): $PART_LIST"
echo "[*] Desconectá el teléfono, mantené Power ~12s si quedó en sesión DA previa,"
echo "    asegurate de que esté apagado y enchufalo sin botones cuando pida PreLoader VCOM."
echo "------------------------------------------------------------"

cd "$MTK_DIR"
rm -f .state
uv run --no-sync python mtk.py r "$PART_LIST" "$FILE_LIST" --loader "$DA_FILE" 2>&1 | tee "$LOG_FILE"

echo ""
echo "[*] Respaldando preloader crudo (EMMC_BOOT1)..."
uv run --no-sync python mtk.py r preloader "$OUT_DIR/preloader_boot1.bin" --parttype boot1 --loader "$DA_FILE" 2>&1 | tee -a "$LOG_FILE" || echo "[!] Aviso: no se pudo leer preloader desde boot1 (no crítico para seguir)."

echo ""
echo "[+] Calculando SHA-256 de los dumps..."
sha256sum "$OUT_DIR"/*.bin | tee "$OUT_DIR/SHA256SUMS.txt"
ls -lh "$OUT_DIR"
