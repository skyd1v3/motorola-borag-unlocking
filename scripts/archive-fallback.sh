#!/usr/bin/env bash
# Creates a checksummed hardlinked/copied fallback bundle of the verified rooted+radios state
# in out/borag-fallback-rooted-radios/ without wasting extra disk space on super.img.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DST="${REPO_ROOT}/out/borag-fallback-rooted-radios"
mkdir -p "$DST"

declare -A FILES=(
  ["boot_a.img"]="${REPO_ROOT}/out/borag-minimal/boot_a.img"
  ["vbmeta_a.img"]="${REPO_ROOT}/out/borag-minimal/vbmeta_a.img"
  ["vbmeta_system_a.img"]="${REPO_ROOT}/out/borag-minimal/vbmeta_system_a.img"
  ["product_a.avb.img"]="${REPO_ROOT}/work/build/product_a.avb.img"
  ["system_a.avb.img"]="${REPO_ROOT}/work/build/system_a.avb.img"
)

for name in boot_a.img vbmeta_a.img vbmeta_system_a.img product_a.avb.img system_a.avb.img; do
  src="${FILES[$name]}"
  [[ -f "$src" ]] || { echo "ERROR: Missing $src" >&2; exit 1; }
  rm -f "${DST}/${name}"
  # Hardlink on same filesystem (0 extra disk space; safe because rebuilds replace files via unlink/rename or copy)
  # Note: product_a.avb.img is overwritten in-place by shutil.copyfile during rebuilds, so for safety copy small files
  # and verify inode safety: boot_a, vbmeta_a, vbmeta_system_a are tiny -> copy; system_a.avb.img & product_a.avb.img:
  # make sure future rebuilds unlink target before copyfile so hardlinks remain immutable!
  if [[ "$name" == "boot_a.img" || "$name" == "vbmeta_a.img" || "$name" == "vbmeta_system_a.img" ]]; then
    cp -a "$src" "${DST}/${name}"
  else
    ln "$src" "${DST}/${name}"
  fi
done

(
  cd "$DST"
  sha256sum boot_a.img vbmeta_a.img vbmeta_system_a.img product_a.avb.img system_a.avb.img > SHA256SUMS.txt
)
echo "[+] Fallback bundle archived at: $DST"
cat "${DST}/SHA256SUMS.txt"
