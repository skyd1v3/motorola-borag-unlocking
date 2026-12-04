#!/usr/bin/env python3
"""
Audita un archivo Download Agent (DA) de MediaTek para Moto E22 (borag / MT6765).

Verifica:
  1. SHA-256 del archivo y comparación contra los loaders integrados de mtkclient.
  2. Si contiene una entrada para MT6765 (dacode 0x6765 / hwcode 0x0766).
  3. Regiones DA1 / DA2, direcciones de carga y longitud de firma (m_sig_len).
  4. Si DA1 presenta los patrones de parche contra el exploit Carbonara.
"""

import hashlib
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MTK_LOADER_DIR = ROOT / "tools" / "mtkclient" / "mtkclient" / "Loader"

CARBONARA_PATTERNS = [
    (b"\x01\x01\x54\xE3\x01\x14\xA0\xE3", "V6 Carbonara patch #1"),
    (b"\x08\x00\xa8\x52\xff\x02\x08\xeb", "V6 Carbonara patch #2"),
    (b"\x01\x01\x50\xE3\x01\x14\xA0\xE3", "V6 Carbonara patch #3"),
    (b"2nd DA address is invalid", "V6 Carbonara patch #4"),
    (b"\x06\x9B\x4F\xF0\x80\x40\x02\xA9", "V5 Carbonara patch"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_da_entries(data: bytes):
    if len(data) < 0x70:
        return []
    header = data[:0x68]
    magic_str = header[:32].split(b"\x00", 1)[0].decode("ascii", errors="replace")
    count_da = struct.unpack_from("<I", data, 0x68)[0]
    if count_da == 0 or count_da > 500:
        return []
    entries = []
    for i in range(count_da):
        off = 0x6C + i * 0xDC
        if off + 0x14 > len(data):
            break
        hdr = struct.unpack_from("<10H", data, off)
        (
            magic,
            hw_code,
            hw_sub_code,
            hw_version,
            sw_version,
            reserved1,
            pagesize,
            reserved3,
            entry_region_index,
            entry_region_count,
        ) = hdr
        regions = []
        reg_off = off + 0x14
        for r in range(min(entry_region_count, 10)):
            if reg_off + 20 > len(data):
                break
            m_buf, m_len, m_start_addr, m_start_offset, m_sig_len = struct.unpack_from(
                "<5I", data, reg_off
            )
            regions.append(
                {
                    "idx": r,
                    "m_buf": m_buf,
                    "m_len": m_len,
                    "m_start_addr": m_start_addr,
                    "m_start_offset": m_start_offset,
                    "m_sig_len": m_sig_len,
                }
            )
            reg_off += 20
        entries.append(
            {
                "magic_str": magic_str,
                "magic": magic,
                "hw_code": hw_code,
                "hw_sub_code": hw_sub_code,
                "hw_version": hw_version,
                "sw_version": sw_version,
                "entry_region_index": entry_region_index,
                "regions": regions,
            }
        )
    return entries


def main():
    if len(sys.argv) < 2:
        print(f"Uso: {sys.argv[0]} <ruta_al_DA.bin>")
        sys.exit(1)

    target = Path(sys.argv[1])
    if not target.is_file():
        print(f"ERROR: No existe el archivo: {target}")
        sys.exit(1)

    data = target.read_bytes()
    digest = sha256_file(target)
    print(f"Archivo : {target}")
    print(f"Tamaño  : {len(data):,} bytes")
    print(f"SHA-256 : {digest}")

    # Comparar contra loaders integrados de mtkclient
    if MTK_LOADER_DIR.is_dir():
        matched_builtin = False
        for builtin in sorted(MTK_LOADER_DIR.glob("*.bin")):
            if sha256_file(builtin) == digest:
                print(f"[!] IDÉNTICO al loader integrado de mtkclient: {builtin.name}")
                matched_builtin = True
        if not matched_builtin:
            print("[+] Hash distinto a los loaders genéricos incluidos en mtkclient.")

    entries = parse_da_entries(data)
    if not entries:
        print("\n[!] No se detectó una tabla MTK_DOWNLOAD_AGENT estándar en offset 0x68.")
        print("    Puede ser un archivo .auth, un preloader, un DA V6/XML empaquetado diferente, o estar comprimido/cifrado.")
        print(f"    Primeros 64 bytes: {data[:64]!r}")
        sys.exit(0)

    print(f"\nHeader  : {entries[0]['magic_str']!r}")
    print(f"Entradas DA totales: {len(entries)}")

    mt6765_entries = [e for e in entries if e["hw_code"] in (0x6765, 0x0766)]
    print(f"Entradas para MT6765 (0x6765 / 0x0766): {len(mt6765_entries)}")

    if not mt6765_entries:
        codes = sorted({hex(e["hw_code"]) for e in entries})
        print(f"[!] Este DA NO incluye MT6765. Códigos presentes: {', '.join(codes[:25])}")
        sys.exit(0)

    for idx, e in enumerate(mt6765_entries):
        print(f"\n--- Entrada MT6765 #{idx + 1} ---")
        print(
            f"hw_code={hex(e['hw_code'])} sub={hex(e['hw_sub_code'])} "
            f"hw_ver={hex(e['hw_version'])} sw_ver={hex(e['sw_version'])}"
        )
        for reg in e["regions"]:
            print(
                f"  Region[{reg['idx']}]: buf={hex(reg['m_buf'])} len={hex(reg['m_len'])} "
                f"addr={hex(reg['m_start_addr'])} sig_len={hex(reg['m_sig_len'])}"
            )
        if len(e["regions"]) >= 2:
            r1 = e["regions"][1]
            da1 = data[r1["m_buf"] : r1["m_buf"] + r1["m_len"]]
            da1_sha = hashlib.sha256(da1).hexdigest()
            print(f"  DA1 SHA-256 : {da1_sha}")
            print(f"  DA1 firmada : {'SÍ (sig_len=' + hex(r1['m_sig_len']) + ')' if r1['m_sig_len'] else 'NO (sig_len=0)'}")
            patched = [label for pat, label in CARBONARA_PATTERNS if pat in da1]
            if patched:
                print(f"  Carbonara   : PARCHEADO ({', '.join(patched)})")
            else:
                print("  Carbonara   : Sin firma de parche detectada (potencialmente vulnerable si el Preloader acepta esta firma DA1!)")


if __name__ == "__main__":
    main()
