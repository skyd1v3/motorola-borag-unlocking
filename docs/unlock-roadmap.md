# Hoja de Ruta para Análisis y Desbloqueo — Moto E22 (`borag`)

## Fase 0: Preparar el entorno Linux / USB (sin riesgo para el teléfono)

1. Instalar reglas udev e ignorar `0e8d` en `ModemManager`:
   ```bash
   sudo ./scripts/install-udev-rules.sh
   ```
2. Verificar en el hipervisor de la VM que el passthrough USB cubra **todo el Vendor `0e8d`** (o el puerto USB físico completo) y no solo `0e8d:201d`.
3. Abrir una terminal con el observador USB en vivo:
   ```bash
   ./scripts/usb-watch.sh
   ```

## Fase 1: Mapear qué modo USB dispara cada combinación de teclas (solo lectura)

Con `usb-watch.sh` corriendo, apagar completamente el Moto E22 y probar una por una (desconectando entre intentos):

1. **Sin presionar ningún botón** → conectar USB → observar si aparece `PRELOADER (0e8d:2000)` por 1–3 s.
2. **Solo Vol-** → conectar USB → registrar VID:PID.
3. **Solo Vol+** → conectar USB → registrar VID:PID.
4. **Vol+ + Vol-** → conectar USB → confirmar si entra en `META MODE (0e8d:0b40)`.
5. **Con `mtk-probe.sh printgpt` ya esperando antes de conectar** → conectar apagado sin botones (para capturar la ventana de `0e8d:2000` antes de que expire).

> Si el teléfono queda en pantalla negra tras una prueba de Preloader, mantener **Power ~12 segundos** para reiniciarlo.

## Fase 2: Evaluar las dos vías de acceso real con `mtkclient`

### Vía A — Preloader (`0e8d:2000`) + DA firmado de Moto E22 + Carbonara (sin abrir el teléfono)

1. Descargar manualmente `Moto-E22.rar` desde MediaFire (`https://www.mediafire.com/file/yqvkbou3lh6j4p7/Moto-E22.rar/file`) y guardarlo en `da_files/`.
2. Extraer y auditar:
   ```bash
   mkdir -p da_files/extracted
   7z x da_files/Moto-E22.rar -oda_files/extracted/
   python3 scripts/inspect-da.py da_files/extracted/<archivo>.bin
   ```
3. Si el archivo tiene una entrada `0x6765` firmada y distinta al genérico, probar **solo lectura**:
   ```bash
   ./scripts/mtk-probe.sh --loader da_files/extracted/<archivo>.bin printgpt
   ```
   - Si el Preloader acepta DA1 y Carbonara parchea DA2 → tendremos acceso completo sin abrir el equipo.
   - Si además conseguimos el `preloader_borag.bin` del firmware stock `SOVS32.121-56-47` (para configurar DRAM/EMI si hiciera falta), pasar `--preloader da_files/extracted/preloader_borag.bin`.

### Vía B — BROM (`0e8d:0003`) + `kamakiri2` (`mt6765_payload.bin`)

1. Primero verificar por software si `mtkclient` logra crashear el Preloader a BROM:
   ```bash
   ./scripts/mtk-probe.sh --crash printgpt
   ```
2. Si el Preloader `2024-11-05` tiene parcheado el crash a BROM **y** no se consigue un DA firmado vulnerable a Carbonara:
   - La única vía conocida en MT6765 con `DAA=on` es forzar **BROM (`0e8d:0003`) mediante Test Point físico (`KCOL0` a GND)** al conectar USB.
   - Una vez en `0e8d:0003` (siempre que BROM USBDL no esté bloqueado en eFuse), `mtkclient` soporta nativamente `MT6765` (`0x766`) con `kamakiri2` (`mt6765_payload.bin`).

## Fase 3: Backups obligatorios y desbloqueo (SOLO cuando `printgpt` funcione)

> **Regla de oro:** NUNCA escribir ni desbloquear nada antes de volcar copias intactas de las particiones críticas en `dumps/`.

1. Respaldo mínimo obligatorio:
   ```bash
   ./scripts/mtk-probe.sh r preloader_a,seccfg,lk_a,lk_b,boot_a,vbmeta_a,vbmeta_system_a,vbmeta_vendor_a,proinfo,nvram,nvdata,nvcfg,persist \
     dumps/preloader_a.bin,dumps/seccfg.bin,dumps/lk_a.bin,dumps/lk_b.bin,dumps/boot_a.bin,dumps/vbmeta_a.bin,dumps/vbmeta_system_a.bin,dumps/vbmeta_vendor_a.bin,dumps/proinfo.bin,dumps/nvram.bin,dumps/nvdata.bin,dumps/nvcfg.bin,dumps/persist.bin
   ```
2. Inspeccionar `dumps/lk_a.bin` (verificar si el bootloader únicamente valida `seccfg` o si tiene comprobaciones adicionales del ODM).
3. Desbloquear `seccfg` y preparar AVB (`vbmeta`) para arrancar kernel modificado / GSI con soporte USB-HID.
