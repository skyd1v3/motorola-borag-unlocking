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
5. **Imagen parcheada de `proinfo` YA GENERADA y verificada:**
   - Archivo: `dumps/proinfo_unlocked.bin` (3,145,728 bytes, SHA-256 `0d57c633b0170c383c1a07735d21b5415725c400c26dc5b7d7c92d1f02c494bf`).
   - Diferencia exacta contra stock `proinfo.bin` (`db94868dd05e2f39c5455ce184d8458cd4916fc2fbcfed055bb2a5ec3dee5984`): **exactamente 1 byte** en offset `0xcd9`: `0x61 ('a') → 0x62 ('b')`.
   - Todavía **NO** se escribió a la eMMC (el intento previo en VM se cortó en Stage 1 por duplicación SPICE antes de escribir nada).

---

## 2. Próximos Pasos Exactos en el Host

Asegurarse de que en el host el `.venv` de `tools/mtkclient` esté sincronizado para el host (no el del guest) y que el passthrough USB a la VM esté desactivado:

```bash
cd /home/skyd1v3/Documents/desarrollos/motorola-borag-unlocking
```

### Paso 1 — Escribir `proinfo_unlocked.bin` (`proinfo[0xcd9]: 'a' -> 'b'`)
Con el Moto E22 apagado, ejecutar y enchufar **sin botones** cuando pida `PreLoader VCOM`:
```bash
./scripts/unlock-borag.sh step1
```

### Paso 2 — Desbloquear `seccfg` (v4)
Desconectar USB, mantener **Power ~12 s** (dejar apagado), ejecutar y enchufar **sin botones**:
```bash
./scripts/unlock-borag.sh step2
```

### Paso 3 — Arrancar y verificar por ADB
Encender el teléfono (debería mostrar aviso **Orange State**; si pide factory reset, confirmar que no haya datos sin respaldar) y verificar por ADB:
```bash
adb shell getprop | grep -E "ro\.boot\.flash\.locked|ro\.boot\.vbmeta\.device_state|ro\.boot\.verifiedbootstate|ro\.boot\.veritymode"
```
Esperado:
- `ro.boot.flash.locked = 0`
- `ro.boot.vbmeta.device_state = unlocked`
- `ro.boot.verifiedbootstate = orange`

### Paso 4 (opcional / siguiente etapa)
- Desactivar verificación AVB en `vbmeta_a` si se va a flashear `boot_a` modificado o GSI.
- Respaldar también `preloader` crudo de `EMMC_BOOT1` (`mtk.py r preloader dumps/preloader_boot1.bin --parttype boot1 --loader da_files/Moto-E22.bin`).
- Avanzar hacia el kernel con soporte **USB-HID** (seguimiento de `MotorolaMobilityLLC/kernel-mtk#321` y análisis de `LineageOS/android_kernel_motorola_mt6765` + extracción de `boot_a.bin` / `vendor_boot_a.bin` / `dtbo_a.bin` ya respaldados).

## 3. Reversión Completa (si alguna vez se quisiera volver a stock)
```bash
# Restaurar proinfo original ('a' en 0xcd9) y re-bloquear seccfg:
# mtk.py w proinfo dumps/stock-20261204-151931/proinfo.bin --loader da_files/Moto-E22.bin
# mtk.py da seccfg lock --loader da_files/Moto-E22.bin
```
