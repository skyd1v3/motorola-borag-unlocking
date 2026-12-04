# motorola-borag-unlocking

Espacio de desarrollo e investigación para el desbloqueo del bootloader y desarrollo de kernel/GSI (con objetivo USB-HID) en **Motorola Moto E22** (`borag`, `XT2239-9`, MediaTek MT6765H / Helio G37, Android 12 `SOVS32.121-56-47`).

## Estructura del Workspace

```text
motorola-borag-unlocking/
├── HANDOFF.md                     # Resumen técnico completo y procedimiento verificado de desbloqueo
├── docs/
│   ├── device-profile.md          # Hardware, firmware, fuses (SBC/DAA/SLA) y tabla de particiones
│   ├── brom-handshake-analysis.md # Diagnóstico Preloader/BROM, latencia VM vs host y rol del DA
│   └── unlock-roadmap.md          # Hoja de ruta técnica y respaldo obligatorio
├── scripts/
│   ├── collect-device-info.sh     # Captura snapshot read-only por ADB en evidence/
│   ├── install-udev-rules.sh      # Instala reglas udev 0e8d + ID_MM_DEVICE_IGNORE (Debian/Arch/Fedora)
│   ├── usb-watch.sh               # Monitor USB en vivo (0e8d:0003 / 2000 / 0b40 / 201d)
│   ├── brom-sniff.py              # Diagnóstico USB read-only de handshake cada 10 ms
│   ├── host-handshake-test.py     # Prueba mínima stdlib de handshake en /dev/ttyACM0 para el host
│   ├── inspect-da.py              # Audita archivos DA (MT6765, firma, hash vs MTK_DA_V5, Carbonara)
│   ├── mtk-probe.sh               # Ejecuta mtkclient con --debugmode guardando logs en evidence/logs/
│   ├── backup-critical.sh         # Respaldo de las 20 particiones críticas (~406 MB) + SHA256SUMS
│   ├── unlock-seccfg.sh           # Ejecuta `mtk da seccfg unlock` con Moto-E22.bin
│   └── unlock-borag.sh            # Flujo completo en 2 pasos: proinfo[0xcd9] ('a'->'b') + seccfg unlock
├── da_files/                      # Directorio para DA/preloader descargados (binarios gitignored)
├── evidence/                      # Snapshots ADB, tabla GPT, resultado de handshake y logs (gitignored)
├── dumps/                         # Backups de particiones e imágenes parcheadas (gitignored)
└── tools/mtkclient/               # bkerler/mtkclient v2.1.4 + entorno uv Python 3.12 (gitignored)
```

## Hallazgos Verificados

- **Dispositivo (`<REDACTED_PSN>`)**: `XT2239-9` (`borag_retail`), `MT6765` (`HW_CODE=0x0766`, `HW_SUB=0x8a00`, `HW_VER=0xca00`), `SOVS32.121-56-47` (parche `2024-11-05`), `TARGET_CFG=0x00000005` (`SBC=True`, `SLA=False`, `DAA=True`).
- **BROM/Preloader sano (sin abrir el teléfono)**: el Preloader (`0e8d:2000`) responde al handshake en ~188 ms sin presionar botones; los fallos iniciales dentro de la VM KVM/QEMU se debían a latencia de enumeración USB / redirección SPICE duplicada.
- **Acceso completo por software con `Moto-E22.bin`**: el DA específico de Moto E22 (`hw_code=0x6765`, `hw_ver=0xca00`, firmado) carga Stage 1, Stage 2 y DA Extensions (`0x4fff0000`) en Preloader mode, permitiendo lectura/escritura completa y respaldo de las 20 particiones críticas.
- **Mecanismo anti-rebloqueo de Ontim en `lk_a.bin` (`app/mt_boot/ontim_verify.c`)**:
  - `seccfg` es v4 (protegido por SEJ/HACC, `hwtype=V4`) y no existe partición `cid`.
  - Sin embargo, al arrancar, `0x48028fcc` verifica si `seccfg` está desbloqueado y lee 1 byte en **`proinfo[0xcd9]`** (`0x48029804`). Si vale **`'a'` (`0x61`)**, `lk_a` imprime `"lock device ..."` y re-bloquea `seccfg` automáticamente.
  - Escribir **`'b'` (`0x62`)** en `proinfo[0xcd9]` (idéntico al flujo propio de `lk_a` en `0x48031746`) seguido de `mtk da seccfg unlock` mantiene el bootloader desbloqueado (`unlock-borag.sh`).

## Referencias

- Kernel LineageOS MT6765: https://github.com/LineageOS/android_kernel_motorola_mt6765
- Solicitud de kernel oficial (`SOVS32.121-56-47`): https://github.com/MotorolaMobilityLLC/kernel-mtk/issues/321
- Issue en `mtkclient` sobre `borag` (XT2239-10 / XT2239-9): https://github.com/bkerler/mtkclient/issues/398
- Bootloader Unlock Wall of Shame (Motorola): https://github.com/zenfyrdev/bootloader-unlock-wall-of-shame/blob/main/brands/motorola/README.md
