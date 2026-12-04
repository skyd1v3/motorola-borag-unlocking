# Candidate DA / Preloader Files (`da_files/`)

Coloca aquí cualquier Download Agent (`DA`) o `preloader_borag.bin` que descargues para analizar o probar con `mtkclient`.

> Los archivos binarios (`.bin`, `.rar`, `.zip`, `.auth`) están ignorados en `.gitignore` para no subir binarios propietarios al repositorio.

## Descarga manual del DA de ROMProvider (Moto E22)

La página `https://romprovider.com/download-motorola-e22-latest-da-file/` enlaza al archivo en MediaFire:

- **URL de MediaFire**: `https://www.mediafire.com/file/yqvkbou3lh6j4p7/Moto-E22.rar/file`

MediaFire aplica verificación anti-bot/CAPTCHA en navegador, por lo que debes descargarlo manualmente desde tu navegador y guardarlo en este directorio (`da_files/Moto-E22.rar`).

## Cómo extraer y auditar el DA antes de usarlo

1. Extrae el archivo `.rar` (si falta `unrar`/`7z`, instálalo con `sudo apt install p7zip-full` o `unrar`):
   ```bash
   mkdir -p da_files/extracted
   7z x da_files/Moto-E22.rar -oda_files/extracted/
   ```
2. Audita el `.bin` resultante con nuestro script (verifica si contiene entrada para `MT6765` / `0x6765`, si tiene firma RSA, si coincide con el `MTK_DA_V5.bin` genérico de `mtkclient`, y si es vulnerable o está parcheado contra **Carbonara**):
   ```bash
   python3 scripts/inspect-da.py da_files/extracted/<archivo>.bin
   ```
3. Si el DA contiene entrada para `0x6765` y está firmado para Motorola `borag`, pruébalo en modo **solo lectura** (`printgpt`):
   ```bash
   ./scripts/mtk-probe.sh --loader da_files/extracted/<archivo>.bin printgpt
   ```
