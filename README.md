# motorola-borag-unlocking

Workspace completo de ingeniería inversa, desbloqueo de bootloader, compilación de kernel **Air-Gap** y desarrollo del llavero **USB HID** + **protector nativo de batería** para **Motorola Moto E22** (`borag`, `XT2239-9`, MediaTek `MT6765H` / Helio G37, Android 12 `SOVS32.121-56-47`, kernel `4.19.191`).

> **Estado actual (PROYECTO COMPLETADO Y VERIFICADO EN HARDWARE):**
> - **Bootloader desbloqueado sin abrir el equipo** (`main`, tag `v1.1-borag-minimal-base`): Preloader + DA firmado + parche de 1 byte en `proinfo[0xcd9]` (`ontim_verify.c`, `'a' → 'b'`) + `seccfg` v4 (`ro.boot.flash.locked=0`, `orange`, **`dm-verity=enforcing`**, **`SELinux=Enforcing`**).
> - **Kernel Air-Gap compilado desde fuentes oficiales** (`offgrid-keychain`, `MotorolaMobilityLLC/kernel-mtk` tag `MMI-SOVS32.121-56-47` resuelto en [`#321`](https://github.com/MotorolaMobilityLLC/kernel-mtk/issues/321)): pila inalámbrica (`WIRELESS`/`CFG80211`/`WLAN`/`BT`/`MTK_COMBO`/`GPS`/`FMRADIO`) eliminada en `defconfig`, con 3 parches C (`0001` `f_hid` ConfigFS, `0002` `WUSB3801` pure-SNK `0x80` + `borag_cc_mode`, `0003` protector nativo `BQ25601` bypass `~0 mA` en `mtk_charger.c`).
> - **Apps nativas Material You (sin permiso `INTERNET`, Day/Night, ES/EN):** `BoragKeychain` v2.3.1, `BoragBattery` v1.0 y `BoragWallpapers` v2.2 (*Art by Google Pixel*, 70 obras, rotación en apagado con 0 ms en boot).
> - **Firewall bidireccional en kernel (`borag-firewall`):** reemplaza `AFWall+` con `BORAG_OUT` (`xt_owner` default-DROP IPv4+IPv6) + `BORAG_IN` (`conntrack` stateful default-DROP), más sincronización de reloj/RTC para 2FA (`scripts/sync-borag-clock.sh`).
> - **Pipeline `no-root` completo y verificado** (`scripts/patch_system_sepolicy_noroot.py` validado con `/system/bin/secilc` + `boot_a-airgap-noroot.img` verificado por AVB), conservando una variante rooted opcional (`Magisk v31.1`) + snapshot fallback inmutable con radios (`v2.0-offgrid-keychain-rooted-fallback`) para iteración rápida.
> - **Repo showcase público:** [`skyd1v3/moto-e22-borag-hid-keychain`](https://github.com/skyd1v3/moto-e22-borag-hid-keychain)

---

## Bootanimation (Android 12 Easter Egg)

<p align="center">
  <img src="assets/bootanimation-preview.gif" alt="borag Android 12 Easter Egg Bootanimation" width="240" />
</p>

<p align="center">
  <sub>Reconstrucción fiel a 720×1600 @ 30 fps del Easter Egg real de Android 12 (<code>PlatLogoActivity$BubblesDrawable</code> + vectores oficiales <code>clock_dial.xml</code>, <code>clock_hand_*.xml</code> y <code>platlogo.xml</code> extraídos del <code>framework.jar</code> / <code>framework-res.apk</code> stock de <code>borag</code>, 645 burbujas empaquetadas sin superposición). Reproducible con <a href="scripts/make_bootanimation_easter_egg.py"><code>scripts/make_bootanimation_easter_egg.py</code></a>.</sub>
</p>

---

## Estructura del Workspace

```text
motorola-borag-unlocking/
├── HANDOFF.md                       # Registro histórico del desbloqueo inicial (Preloader/LK/proinfo)
├── assets/                          # Preview animada de bootanimation, Powered by android PNG y descriptor HID
├── battery-app/                     # BoragBattery v1.0 (com.borag.battery) — Material You, 0 INTERNET
├── keychain-app/                    # BoragKeychain v2.3.1 (com.borag.keychain) — Inyector USB HID, 0 INTERNET
├── kernel/
│   ├── configs/borag_airgap.fragment # Deshabilita stacks inalámbricos/Connsys en compilación
│   └── patches/                     # 0001 f_hid, 0002 WUSB3801 pure-SNK, 0003 BQ25601 charge guard
├── device-scripts/                  # borag-hid, borag-firewall, borag-charge, borag-radios, borag-oob-setup.sh, .rc
├── docs/
│   ├── device-profile.md            # Hardware, firmware, propiedades ADB y particiones (sin CID)
│   ├── brom-handshake-analysis.md   # Diagnóstico BROM/Preloader/META y latencia USB VM vs host
│   ├── ontim-lk-unlock-analysis.md  # Ingeniería inversa de lk_a.bin (proinfo[0xcd9]) y desbloqueo
│   ├── BORAG-MINIMAL-OOB.md         # Debloat físico, overlays RRO, AVB y recuperación stock
│   ├── BORAG-OFFGRID-KEYCHAIN.md    # Kernel Air-Gap, firewall bidireccional, BoragBattery y flujo fastbootd
│   ├── BORAG-USB-HID-KEYCHAIN.md    # Parches f_hid/WUSB3801, borag-hid y arquitectura BoragKeychain
│   └── BORAG-FALLBACK-RECOVERY.md   # Recuperación del snapshot fallback v2.0 (rooted + radios)
├── scripts/                         # Unlock, kernel build/repack, APK/overlay builders, AVB super, no-root sepolicy, RTC sync
├── evidence/                        # Snapshots ADB sanitizados, tabla GPT y kernel-config-stock.txt
├── apks/SHA256SUMS.txt              # Checksums de APKs FOSS preinstalados (binarios .apk gitignored)
├── da_files/                        # Documentación DA (binarios OEM gitignored)
├── dumps/ | keys/ | out/ | work/    # Artefactos locales y llaves AVB privadas (gitignored)
└── tools/mtkclient/                 # bkerler/mtkclient (gitignored)
```

---

## Hallazgos Técnicos Clave

- **Acceso Preloader sin Test Point:** `MT6765` (`HW_CODE=0x0766`, `hwrev=0xca00`, `SBC=True`, `SLA=False`, `DAA=True`, sin partición `cid`) carga Stage 1/2 y DA Extensions en `mtkclient` directamente desde host Linux con el DA firmado OEM.
- **Causa raíz del re-bloqueo (`lk_a.bin`):** `app/mt_boot/ontim_verify.c` (`0x48028fcc`) lee `proinfo[0xcd9]` al arrancar y, si vale `'a'` (`0x61`), vuelve a bloquear `seccfg`. Cambiar ese único byte a `'b'` (`0x62`) + `seccfg` v4 persiste el desbloqueo.
- **USB HID Boot Keyboard + WUSB3801 pure-SNK:** parche C limpio en `f_hid.c:hidg_alloc()` (`0001`) + inicialización hardware `WUSB3801_SNK` (`0x80`) con sysfs no bloqueante `borag_cc_mode` (`0002`) + `ln -sn` en `borag-hid` (evitando `rename()` `-EPERM` de `toybox ln -f` sobre `configfs`).
- **Protección nativa de batería (`BQ25601`):** parche `0003` en `drivers/power/supply/mtk_charger.c` (Bypass/Battery Idle real `~0 mA`, 80 %/75 %, 42 °C, `VREG`, calibración 100 % única) controlado por `BoragBattery` (52 KB) sin demonios externos.

## Referencias

- Repo showcase público: https://github.com/skyd1v3/moto-e22-borag-hid-keychain
- Kernel oficial publicado (`MMI-SOVS32.121-56-47`): https://github.com/MotorolaMobilityLLC/kernel-mtk/issues/321
- Issue en `mtkclient` sobre `borag` (XT2239-10 / XT2239-9): https://github.com/bkerler/mtkclient/issues/398
- Kernel LineageOS MT6765: https://github.com/LineageOS/android_kernel_motorola_mt6765
