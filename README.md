# motorola-borag-unlocking

Espacio de desarrollo e investigación para el desbloqueo del bootloader y desarrollo de kernel/root (con objetivo USB-HID) en **Motorola Moto E22** (`borag`, `XT2239-9`, MediaTek MT6765H / Helio G37, Android 12 `SOVS32.121-56-47`).

> **Estado actual (2026-12-04): BOOTLOADER DESBLOQUEADO Y VERIFICADO** (`ro.boot.flash.locked=0`, `ro.boot.vbmeta.device_state=unlocked`, `ro.boot.verifiedbootstate=orange`), sin abrir el teléfono, mediante Preloader + DA firmado + parche de 1 byte en `proinfo[0xcd9]` (`ontim_verify.c`). Además, se verificó en `/proc/config.gz` que **el kernel stock ya incluye `CONFIG_USB_F_HID=y` y `CONFIG_USB_CONFIGFS_F_HID=y`**.

## Estructura del Workspace

```text
motorola-borag-unlocking/
├── HANDOFF.md                       # Estado actual verificado y próximos pasos (root/AVB/USB-HID)
├── docs/
│   ├── device-profile.md            # Hardware, firmware, propiedades ADB y tabla de particiones (sin CID)
│   ├── brom-handshake-analysis.md   # Diagnóstico BROM/Preloader/META, latencia USB en VM vs host y rol del DA
│   ├── ontim-lk-unlock-analysis.md  # Ingeniería inversa de lk_a.bin (proinfo[0xcd9]) y procedimiento de desbloqueo
│   └── unlock-roadmap.md            # Hoja de ruta original de investigación y validación
├── scripts/
│   ├── collect-device-info.sh       # Captura snapshot read-only por ADB en evidence/
│   ├── install-udev-rules.sh        # Instala reglas udev 0e8d + ID_MM_DEVICE_IGNORE para ModemManager
│   ├── usb-watch.sh                 # Monitor USB en vivo (0e8d:0003 / 2000 / 0b40 / 201d)
│   ├── inspect-da.py                # Audita archivos DA (MT6765, firma, hash vs MTK_DA_V5, Carbonara)
│   ├── brom-sniff.py                # Sonda de handshake Preloader/BROM
│   ├── host-handshake-test.py       # Prueba de latencia de handshake en el host Linux
│   ├── mtk-probe.sh                 # Ejecuta mtkclient con --debugmode guardando logs en evidence/logs/
│   ├── backup-critical.sh           # Respaldo de las 20 particiones críticas con SHA256SUMS.txt
│   ├── unlock-seccfg.sh             # Script inicial de desbloqueo seccfg
│   └── unlock-borag.sh              # Desbloqueo completo en 2 pasos (step1: proinfo[0xcd9], step2: seccfg v4)
├── da_files/                        # Documentación para DA/preloader (binarios y .rar gitignored)
├── evidence/                        # Snapshots ADB (pre/post desbloqueo), GPT y kernel-config-stock.txt
├── dumps/                           # Backups de particiones e imágenes parcheadas (gitignored)
└── tools/mtkclient/                 # bkerler/mtkclient v2.1.4 + entorno uv Python 3.12 (gitignored)
```

## Resumen de Resultados Verificados

- **Dispositivo**: `XT2239-9` (`borag_retail`), `MT6765` (`HW_CODE=0x0766`, `hwrev=0xca00`), `SOVS32.121-56-47` (parche `2024-11-05`), `SBC=True`, `SLA=False`, `DAA=True`, sin partición `cid`.
- **Acceso Preloader sin Test Point**: el DA firmado `Moto-E22.bin` (`0x6765` / `hw_ver=0xca00`) carga Stage 1, Stage 2 y DA Extensions (`0x4fff0000`) en `mtkclient` v2.1.4 directamente desde el host Linux (sin la latencia/duplicación USB de KVM/SPICE).
- **Causa raíz del re-bloqueo (`lk_a.bin`)**: `app/mt_boot/ontim_verify.c` (`0x48028fcc`) lee `proinfo[0xcd9]` al arrancar y, si contiene `'a'` (`0x61`), vuelve a bloquear `seccfg`. Al cambiar ese único byte a `'b'` (`0x62`) y desbloquear `seccfg` v4, el desbloqueo persiste (`ro.boot.flash.locked=0`, `orange`).
- **USB-HID en el kernel stock**: `/proc/config.gz` ([evidence/kernel-config-stock.txt](evidence/kernel-config-stock.txt)) confirma `CONFIG_USB_F_HID=y` y `CONFIG_USB_CONFIGFS_F_HID=y` en `4.19.191-g8fdf588337fb-dirty`, por lo que basta con root + ConfigFS para exponer `/dev/hidg0` sin recompilar el kernel.

## Referencias

- Kernel LineageOS MT6765: https://github.com/LineageOS/android_kernel_motorola_mt6765
- Solicitud de kernel oficial (`SOVS32.121-56-47`): https://github.com/MotorolaMobilityLLC/kernel-mtk/issues/321
- Issue en `mtkclient` sobre `borag` (XT2239-10 / XT2239-9): https://github.com/bkerler/mtkclient/issues/398
- Bootloader Unlock Wall of Shame (Motorola): https://github.com/zenfyrdev/bootloader-unlock-wall-of-shame/blob/main/brands/motorola/README.md
