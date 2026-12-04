# Análisis de `lk_a.bin` (Ontim) y Desbloqueo Persistente del Bootloader — Moto E22 (`borag`)

Fecha de verificación: 2026-12-04  
Dispositivo: Motorola Moto E22 (`XT2239-9`, `borag_retail`, MT6765H, build `SOVS32.121-56-47`, parche `2024-11-05`).

## 1. Problema Observado: `seccfg unlock` se re-bloqueaba automáticamente

Tras validar el acceso completo en Preloader mode (`0e8d:2000`) usando `da_files/Moto-E22.bin` (entrada dedicada `0x6765` / `hw_ver=0xca00`, firmada con `sig_len=0x100`, carga limpia de Stage 1 + Stage 2 + DA Extensions en `0x4fff0000`) y respaldar las 20 particiones críticas (406 MB), se ejecutó inicialmente:

```bash
mtk.py da seccfg unlock --loader da_files/Moto-E22.bin
```

Aunque `mtkclient` escribió correctamente `seccfg` v4 (cifrado por hardware SEJ/HACC, `hwtype found: V4`), al arrancar Android el bootloader volvió a reportar:
- `ro.boot.flash.locked = 1`
- `ro.boot.vbmeta.device_state = locked`
- `ro.boot.verifiedbootstate = green`

## 2. Hallazgo por Ingeniería Inversa de `lk_a.bin` (`ontim_verify.c`)

Desensamblando `lk_a.bin` (base `0x48000000`, Thumb-2, código del ODM **Ontim** en `app/mt_boot/ontim_verify.c`):

1. **Comprobación en arranque (`0x48028fcc`, invocada desde `0x480251e2`):**
   - Si `seccfg` reporta estado desbloqueado (`0x48070aac == 1`), LK llama a **`0x48029804`**, que lee **1 byte** en la partición **`proinfo` offset `0xcd9`**.
   - Si `proinfo[0xcd9] == 'a'` (`0x61`, valor de fábrica confirmado en `proinfo.bin` stock), imprime `"lock device ..."` y **re-bloquea automáticamente `seccfg`** (`bl 0x4806f238`).
2. **Flujo legítimo de desbloqueo dentro de LK (`0x48031738..0x48031746`):**
   - Después de desbloquear `seccfg`, LK llama a **`0x48029840`** para escribir **`'b'` (`0x62`)** en **`proinfo[0xcd9]`** (exactamente 1 byte, sin checksum ni firma adicional sobre ese campo).

## 3. Procedimiento de Desbloqueo Verificado (2 pasos)

1. **Parchear `proinfo` (exactamente 1 byte):**
   - Partiendo del respaldo stock `proinfo.bin` (3,145,728 bytes), generar `proinfo_unlocked.bin` modificando únicamente el offset `0xcd9`: `0x61 ('a') -> 0x62 ('b')`.
   - Verificar con `cmp -l` que existe exactamente 1 byte de diferencia (`3290 141 142`, 1-indexed = offset `0xcd9`).
2. **Paso 1 — Escribir `proinfo_unlocked.bin` en Preloader mode (`0e8d:2000`, sin botones):**
   ```bash
   ./scripts/unlock-borag.sh step1
   ```
3. **Paso 2 — Desbloquear `seccfg` (v4 HACC):**
   - Desconectar USB, mantener **Power ~12 s** para sacar el equipo del modo DA y volver a conectar apagado sin botones:
   ```bash
   ./scripts/unlock-borag.sh step2
   ```
4. **Arranque y verificación por ADB:**
   - El equipo muestra el aviso estándar **Orange State** y arranca a Android con el estado persistente verificado en [adb-unlocked-snapshot.txt](../evidence/adb-unlocked-snapshot.txt):
     - `ro.boot.flash.locked = 0`
     - `ro.boot.vbmeta.device_state = unlocked`
     - `ro.boot.verifiedbootstate = orange`

## 4. Reversión a Stock

Para revertir completamente el desbloqueo en cualquier momento:

```bash
mtk.py w proinfo dumps/<backup>/proinfo.bin --loader da_files/Moto-E22.bin
mtk.py da seccfg lock --loader da_files/Moto-E22.bin
```

## 5. Hallazgo Posterior: Kernel Stock ya Incluye USB-HID Gadget (ConfigFS)

Al extraer `/proc/config.gz` del equipo desbloqueado ([kernel-config-stock.txt](../evidence/kernel-config-stock.txt), kernel `4.19.191-g8fdf588337fb-dirty`, `aarch64`, Android Clang 11.0.1), se confirmó que el kernel stock **ya viene compilado con soporte USB-HID Gadget**:

- `CONFIG_CONFIGFS_FS=y`
- `CONFIG_USB_GADGET=y`
- `CONFIG_USB_CONFIGFS=y`
- `CONFIG_USB_F_HID=y`
- `CONFIG_USB_CONFIGFS_F_HID=y`

Esto permite exponer dispositivos `/dev/hidg0` / `/dev/hidg1` vía ConfigFS (`/config/usb_gadget/g1/functions/hid.usb0`) únicamente con acceso **root** (Magisk sobre `boot_a.bin` + desactivación de verificación AVB en `vbmeta_a`), sin necesidad de recompilar el kernel salvo que se requieran módulos/drivers adicionales.
