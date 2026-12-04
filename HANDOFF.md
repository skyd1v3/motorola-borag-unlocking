# Handoff — Estado Actual del Desbloqueo de Motorola Moto E22 (`borag` / XT2239-9)

Fecha: 2026-12-04  
Workspace: `motorola-borag-unlocking`

## 1. Resumen Ejecutivo (qué ya está resuelto y verificado)

1. **BROM/Preloader está 100% sano:**
   - El Preloader (`0e8d:2000`) responde al handshake estándar en **188 ms** en el host sin presionar botones (`HW_CODE=0x0766`, `HW_SUB=0x8a00`, `HW_VER=0xca00`, `SW_VER=0x0000`, `TARGET_CFG=0x5`: `SBC=True`, `SLA=False`, `DAA=True`).
   - Los fallos previos en VM KVM/QEMU se debieron a latencia de enumeración SPICE y duplicación entre `<hostdev>` (`usb 1-2`) y SPICE (`usb 1-4`). Trabajar directo en el **host** elimina esos cortes.
2. **Acceso completo en Preloader mode SIN abrir el teléfono:**
   - El DA file `da_files/Moto-E22.bin` (SHA-256 `e120cc0dab70e18852cc8f204a66efce2813055887f8727e829251cba1db014f`, entrada dedicada `0x6765` / `hw_ver=0xca00`, firmada con `sig_len=0x100`) carga Stage 1, Stage 2 y **DA Extensions (`0x4fff0000`)** limpiamente en `mtkclient` v2.1.4.
3. **Respaldo stock completo (406 MB) YA REALIZADO:**
   - Guardado en `dumps/stock-20261204-151931/` con `SHA256SUMS.txt` (20 particiones: `seccfg`, `lk_a`, `lk_b`, `boot_a`, `boot_b`, `vendor_boot_a`, `dtbo_a`, `vbmeta_a`, `vbmeta_system_a`, `vbmeta_vendor_a`, `proinfo`, `sec1`, `para`, `boot_para`, `persist`, `protect1`, `protect2`, `nvcfg`, `nvdata`, `nvram`).
   - **Nota:** `seccfg` es v4 protegido por hardware SEJ/HACC (`hwtype found: V4`).
4. **Hallazgo crítico por ingeniería inversa de `lk_a.bin` (por qué `da seccfg unlock` solo se re-bloqueó):**
   - Ejecutamos `mtk da seccfg unlock` y escribió `seccfg` v4 con éxito, pero al arrancar Android volvió a reportar `ro.boot.flash.locked=1` / `verifiedbootstate=green`.
   - Al desensamblar `dumps/stock-20261204-151931/lk_a.bin` (base `0x48000000`, Thumb-2, `app/mt_boot/ontim_verify.c`, ODM **Ontim**):
     - **`0x48028fcc`** (llamada en arranque desde `0x480251e2`): si `seccfg` está desbloqueado (`0x48070aac == 1`), llama a **`0x48029804`** que lee **1 byte en `proinfo[0xcd9]`**.
     - Si `proinfo[0xcd9] == 'a'` (`0x61`, valor de fábrica verificado en `dumps/stock-20261204-151931/proinfo.bin`), imprime `"lock device ..."` y **re-bloquea automáticamente `seccfg`** (`bl 0x4806f238`).
     - En el flujo legítimo de desbloqueo de LK (`0x48031738..0x48031746`), tras desbloquear `seccfg`, LK llama a **`0x48029840`** para escribir **`'b'` (`0x62`)** en **`proinfo[0xcd9]`** (1 solo byte, sin checksum).
5. **Imagen parcheada de `proinfo` escrita y `seccfg` v4 desbloqueado en el host (COMPLETADO):**
   - `dumps/proinfo_unlocked.bin` (3,145,728 bytes, SHA-256 `0d57c633b0170c383c1a07735d21b5415725c400c26dc5b7d7c92d1f02c494bf`, diff exacto de 1 byte en `0xcd9`: `0x61 -> 0x62`) escrita exitosamente vía `./scripts/unlock-borag.sh step1` (`15.5 MB/s`, sector `512000`).
   - `seccfg` v4 desbloqueado exitosamente vía `./scripts/unlock-borag.sh step2` (`SecCfgV4 - hwtype found: V4`, `Successfully wrote seccfg.`).
   - **Verificado por ADB** (`evidence/adb-unlocked-snapshot.txt`):
     - `ro.boot.flash.locked = 0`
     - `ro.boot.vbmeta.device_state = unlocked`
     - `ro.boot.verifiedbootstate = orange`
6. **Hallazgo clave en el kernel stock (`evidence/kernel-config-stock.txt`):**
   - Kernel en ejecución: `4.19.191-g8fdf588337fb-dirty` (`aarch64`, Android Clang 11.0.1).
   - **Ya trae compilados `CONFIG_USB_F_HID=y`, `CONFIG_USB_CONFIGFS_F_HID=y`, `CONFIG_USB_CONFIGFS=y` y `CONFIG_CONFIGFS_FS=y`.**
   - Para exponer gadgets USB-HID (`/dev/hidg0` / `/dev/hidg1` vía `/config/usb_gadget/g1/functions/hid.usb0`) **no hace falta recompilar el kernel**: basta con acceso root (Magisk sobre `boot_a.bin` + desactivar AVB en `vbmeta_a`).

---

## 2. Próximos Pasos (Etapa Post-Desbloqueo)

1. **Verificar acceso `fastboot` desbloqueado:**
   ```bash
   adb reboot bootloader
   fastboot getvar unlocked
   ```
2. **Desactivar verificación AVB y flashear `boot_a` con root (Magisk):**
   - Parchear `dumps/stock-20261204-151931/boot_a.bin` (Android Boot Image v2 con footer `AVBf`) con Magisk.
   - Desactivar verity/verification en `vbmeta_a` (`flags=0x0` en stock) y flashear `boot_a` parcheado.
3. **Validar USB-HID Gadget via ConfigFS sobre el kernel stock:**
   - Con root (`su`), crear `/config/usb_gadget/g1/functions/hid.usb0`, configurar descriptor HID, enlazar a `configs/b.1/` y verificar `/dev/hidg0` en el host.
4. **Opcional:**
   - Respaldar `preloader` crudo de `EMMC_BOOT1` (`mtk.py r preloader dumps/preloader_boot1.bin --parttype boot1 --loader da_files/Moto-E22.bin`).
   - Evaluar compilación de kernel custom solo si se necesitan módulos/drivers adicionales ausentes en `evidence/kernel-config-stock.txt` (ej. adaptadores Wi-Fi externos en modo monitor/inyección).

## 3. Reversión Completa (si alguna vez se quisiera volver a stock)
```bash
# Restaurar proinfo original ('a' en 0xcd9) y re-bloquear seccfg:
# mtk.py w proinfo dumps/stock-20261204-151931/proinfo.bin --loader da_files/Moto-E22.bin
# mtk.py da seccfg lock --loader da_files/Moto-E22.bin
```
