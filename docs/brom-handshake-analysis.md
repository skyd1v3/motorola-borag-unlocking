# Análisis Técnico: Estado de BROM, Fallos de Handshake y Rol del Archivo DA

> **ACTUALIZACIÓN VERIFICADA (2026-12-04):** La prueba directa en el host ([host-handshake-result.txt](../evidence/host-handshake-result.txt)) completó el handshake con el Preloader (`0e8d:2000`) en **188.0 ms** sin presionar botones (`HW_CODE=0x0766`, `HW_SUB=0x8a00`, `HW_VER=0xca00`, `TARGET_CFG=0x00000005`: `SBC=True`, `SLA=False`, `DAA=True`).
>
> **Conclusión definitiva:** el BROM/Preloader está completamente sano (no hace falta despegar la tapa ni desconectar la batería). Los fallos de handshake en la VM KVM/QEMU se debían a la latencia de enumeración/passthrough USB (>1 s), que excedía la ventana de handshake del Preloader.

## 1. ¿Quedó el BROM "encendido a medias" o corrupto? ¿Sirve desconectar la batería?

**Respuesta corta: NO. No hace falta llevar el teléfono a un servicio técnico solo para desconectar la batería y "resetear BROM".**

### Por qué:
1. **BROM (BootROM)** es código inmutable grabado en silicio (Mask ROM) dentro del MT6765. Solo se ejecuta al salir de reset usando SRAM interna del SoC, **antes** del Preloader, LK y Linux.
2. El teléfono **arranca normalmente a Android** y responde por ADB (`ro.boot.boot_mode=0,NORMAL`). Cada vez que el teléfono llega a Android, el SoC ejecutó un ciclo limpio completo `Reset → BROM → Preloader → LK → Kernel Linux`, y la SRAM que usó BROM quedó completamente sobrescrita. BROM no tiene estado persistente propio que pueda quedar "a medias" entre reinicios.
3. Cuando una sesión de Preloader o BROM queda colgada en pantalla negra (sin arrancar Android), mantener presionado **Power ~10–15 segundos** dispara el reset de hardware del PMIC (`LONG_POWKEY`, precisamente el valor que figura hoy en `ro.boot.boot_reason=31,LONG_POWKEY`), lo que ya equivale a un reinicio eléctrico del SoC.

> **Cuándo SÍ tendría sentido abrir la tapa trasera:** únicamente si se descartan las vías por software y se decide usar el **Test Point (TP) físico de BROM (`KCOL0`)** en la placa madre para forzar `0e8d:0003` por hardware.

---

## 2. Por qué funcionó una primera vez y después da fallos de handshake / META Mode

En MediaTek MT6765 (`borag`) existen **tres modos USB de bajo nivel distintos**, y confundirlos explica exactamente lo ocurrido:

| Modo | USB VID:PID | Cómo suele dispararse en Moto E22 (`borag`) | ¿Sirve para `mtkclient`? |
|---|---|---|---|
| **BROM** | `0e8d:0003` | Test Point físico, o crash desde Preloader (si no está bloqueado) | **Sí (ideal)** — permite `kamakiri2` (`mt6765_payload.bin`) para desactivar DAA/SBC |
| **Preloader VCOM** | `0e8d:2000` | Teléfono **apagado** → conectar USB **sin botones** (o solo un botón de volumen); ventana breve de ~1–3 s | **Parcial** — responde al handshake inicial, pero con `DAA=on` requiere **crash a BROM** o **DA firmado por el fabricante + Carbonara** |
| **META Mode** | `0e8d:0b40` | Mantener **Vol+ + Vol-** al conectar USB (confirmado en `bkerler/mtkclient#398`) | **No** — no habla el protocolo BROM/Preloader; cualquier handshake falla |

### Las 4 causas reales de los errores de handshake posteriores

1. **Entrada a META Mode (`0e8d:0b40`) por combinación de botones:**
   - Al mantener `Vol+ + Vol-` en `borag`, el Preloader desvía el arranque a META (`0e8d:0b40`). En ese modo, el handshake de `mtkclient` (`0xA0 0x0A 0x50 0x05` → eco invertido `0x5F 0xF5 0xAF 0xFA`, ver `tools/mtkclient/mtkclient/Library/Port.py:147`) **siempre falla**.
   - En el primer intento exitoso con `mtkclientgui`, muy probablemente el timing o la combinación de botones atrapó la ventana breve de **Preloader (`0e8d:2000`)** antes de que saltara a META o al modo carga.

2. **Confusión entre fallo de Handshake y fallo de DAA/DA:**
   - En `mtkclient`, el **handshake inicial ocurre ANTES de enviar ningún archivo DA**.
   - Por lo tanto:
     - Si el error es literalmente `Handshake failed` → el problema es el **modo USB** (META `0e8d:0b40` en lugar de `2000`/`0003`), **timing de Preloader**, **`ModemManager`** o **passthrough USB de la VM**. Un DA file distinto **no cambia el handshake**.
     - Si el handshake pasa (`Device detected :)`, reporta `HW code: 0x766`, `SBC: True`, `DAA: True`) y falla recién al enviar el DA o al hacer `printgpt` → **ahí sí** entra en juego el **DA file firmado** (o la necesidad de llegar a BROM).

3. **`ModemManager` activo en Linux y falta de reglas udev:**
   - En esta máquina `ModemManager` está activo y no existen reglas udev para `0e8d`. Cuando aparece un puerto CDC-ACM (`0e8d:0003` o `0e8d:2000`), `ModemManager` lo abre inmediatamente y envía sondas AT que corrompen el handshake de 4 bytes.
   - Solución preparada: `scripts/install-udev-rules.sh` (agrega `ENV{ID_MM_DEVICE_IGNORE}="1"` para `0e8d` y permisos `0666`/`plugdev`/`dialout`).

4. **Entorno de máquina virtual (QEMU USB Passthrough):**
   - `lsusb` muestra `0627:0001 Adomax Technology Co., Ltd QEMU Tablet`, lo que indica que este Linux corre dentro de una VM.
   - Actualmente solo se ve `0e8d:201d` (ADB). Cuando el teléfono se apague y re-enumere como `0e8d:2000` (durante 1–3 segundos) o `0e8d:0003`, **si el hipervisor solo hace passthrough del PID `0e8d:201d` (o demora >1s en adjuntar el nuevo PID), la VM nunca verá el dispositivo en Preloader/BROM**.
   - Recomendación: configurar passthrough por **puerto USB físico del host** o por **Vendor ID `0e8d` (cualquier PID)**, o ejecutar las pruebas críticas de `mtkclient` directamente en el host si la re-enumeración en VM tiene demasiada latencia.

---

## 3. Sobre el DA file de ROMProvider (`Moto-E22.rar`)

- La URL `https://romprovider.com/download-motorola-e22-latest-da-file/` enlaza a:
  `https://www.mediafire.com/file/yqvkbou3lh6j4p7/Moto-E22.rar/file`
- MediaFire utiliza protección anti-bot/CAPTCHA en navegador, por lo que no se descargó automáticamente; debe bajarse manualmente desde navegador a `da_files/Moto-E22.rar`.

### Qué verificar en cuanto se descargue (`scripts/inspect-da.py`)

El script `scripts/inspect-da.py` verifica automáticamente cuatro cosas cruciales:
1. **¿Es distinto al `MTK_DA_V5.bin` genérico de `mtkclient`?** Muchos sitios de "DA files" resuben el mismo `MTK_AllInOne_DA` sin firmar para Motorola.
2. **¿Incluye entrada para `hw_code=0x6765` (`hw_ver=0xca00`)?**
3. **¿Tiene firma RSA (`m_sig_len=0x100`) con un hash de DA1 distinto al genérico?** Si está firmado con la clave ODM/Motorola de `borag`, el Preloader (`0e8d:2000`) lo aceptará incluso con `DAA=on`.
4. **¿Está libre del parche contra Carbonara?** En `mtkclient` (`xflash_lib.py:1156` + `carbonara.py`), si el Preloader acepta un **DA1 firmado** que no tiene el parche V5 (`06 9B 4F F0 80 40 02 A9`), `mtkclient` puede **parchear DA2 al vuelo en Preloader mode** y obtener acceso completo de lectura/escritura **sin necesidad de entrar a BROM ni abrir el teléfono**.
