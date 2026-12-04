# Perfil del Dispositivo — Motorola Moto E22 (`borag` / XT2239-9)

Datos verificados por ADB en solo lectura el 2026-12-04 (snapshot completo en `evidence/adb-device-snapshot.txt`).

## Identificación de Hardware y Software

| Campo | Valor |
|---|---|
| Modelo | `moto e22` (`XT2239-9`, `ss` single-SIM, `PVT`) |
| Codename / Producto | `borag` / `borag_retail` |
| Carrier / Región | `retar_retag` (`borag_retail.retail.US`) |
| Serial / PSN | `<REDACTED_PSN>` |
| SoC / Plataforma | MediaTek **MT6765** (MT6765H / Helio G37) — verificado por Preloader: `HW_CODE=0x0766`, `HW_SUB=0x8a00`, `HW_VER=0xca00`, `SW_VER=0x0000` |
| Target Config (`0xD8`) | `0x00000005` — **`SBC=True`, `SLA=False`, `DAA=True`, `MEM_R_AUTH=False`, `MEM_W_AUTH=False`** |
| Almacenamiento | eMMC (`11230000.mmc`, `mmcblk0`, A/B + particiones dinámicas `super`) |
| Android / SDK | Android 12 (API 31), `first_api_level=30/31` |
| Build ID | `SOVS32.121-56-47` |
| Fingerprint | `motorola/borag_retail/borag:12/SOVS32.121-56-47/67eca:user/release-keys` |
| Security Patch | `2024-11-05` |
| Bootloader | `borag_retail-33ed6e2-20240508154037-20241026000330` |
| Kernel Stock | `4.19.191-g8fdf588337fb-dirty` (`aarch64`, Android Clang 11.0.1; incluye `CONFIG_USB_F_HID=y` y `CONFIG_USB_CONFIGFS_F_HID=y`, ver `evidence/kernel-config-stock.txt`) |
| TEE | Trustonic (`ro.hardware.gatekeeper=trustonic`) |

## Estado de Seguridad y Arranque

Snapshots: stock en `evidence/adb-device-snapshot.txt`, post-desbloqueo verificado en `evidence/adb-unlocked-snapshot.txt`.

| Propiedad | Stock (inicial) | Actual (desbloqueado) | Significado |
|---|---|---|---|
| `ro.boot.flash.locked` | `1` | **`0`** | Bootloader desbloqueado |
| `ro.boot.vbmeta.device_state` | `locked` | **`unlocked`** | Estado AVB 1.2 desbloqueado |
| `ro.boot.verifiedbootstate` | `green` | **`orange`** | Aviso Orange State activo |
| `ro.boot.veritymode` | `enforcing` | `enforcing` | dm-verity aún activo en `vbmeta_a` (`flags=0x0`) |
| `ro.boot.securefuse` | `true` | `true` | Secure Boot (SBC) activo en eFuse |
| `sys.oem_unlock_allowed` | `1` | `1` | Toggle "Desbloqueo OEM" habilitado en Android |
| `ro.boot.slot_suffix` | `_a` | `_a` | Slot activo A |

## Hallazgo Clave en la Tabla de Particiones

A diferencia de los dispositivos **Motorola MTK CID** (donde existe una partición `cid` vinculada a RPMB que impide el desbloqueo por `seccfg`), el `borag` **NO tiene partición `cid`**:

- Presentes: `seccfg` (`mmcblk0p11`), `sec1` (`mmcblk0p13`), `proinfo` (`mmcblk0p14`), `efuse` (`mmcblk0p15`), `lk_a/b`, `boot_a/b`, `vendor_boot_a/b`, `dtbo_a/b`, `vbmeta_a/b`, `vbmeta_system_a/b`, `vbmeta_vendor_a/b`, `tee_a/b`, `preloader_raw_a/b`, `para`, `boot_para`, `frp`, `persist`, `nvram`, `nvdata`, `nvcfg`, `super`, `userdata`.
- Ausente: `cid`.

Esto confirmó que el Moto E22 (`borag`) es un modelo **MTK ODM (Ontim)** cuyo desbloqueo depende de `seccfg` v4 + el byte de control `proinfo[0xcd9]` (`'a'` → `'b'`), verificado en [ontim-lk-unlock-analysis.md](ontim-lk-unlock-analysis.md).

## Referencias Cruzadas

- Issue en `mtkclient`: [bkerler/mtkclient#398](https://github.com/bkerler/mtkclient/issues/398) — reporta en `borag` (XT2239-10 y XT2239-9): `SBC=on`, `SLA=off`, `DAA=on`, `mem read/write auth=off`, y caída a META (`0e8d:0b40`) con Vol+ + Vol-.
- Solicitud de fuentes de kernel: [MotorolaMobilityLLC/kernel-mtk#321](https://github.com/MotorolaMobilityLLC/kernel-mtk/issues/321) (`SOVS32.121-56-47`).
- Árbol de kernel LineageOS para el mismo SoC: [LineageOS/android_kernel_motorola_mt6765](https://github.com/LineageOS/android_kernel_motorola_mt6765).
