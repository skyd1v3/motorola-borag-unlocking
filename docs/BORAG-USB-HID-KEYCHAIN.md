# `borag` USB HID Keychain (`offgrid-keychain` Branch)

> **Current Status (Source-Built Air-Gap Kernel + `BoragKeychain` v2.3.1):** Following Motorola's release of `MMI-SOVS32.121-56-47` (`MotorolaMobilityLLC/kernel-mtk#321`), the 4-byte binary patch below has been superseded by clean, versioned C kernel patches:
> - [`0001-f_hid-honor-configfs-report-desc.patch`](../kernel/patches/0001-f_hid-honor-configfs-report-desc.patch) — clean C `else` branch in `f_hid.c:hidg_alloc()`.
> - [`0002-tcpc-wusb3801-prefer-try-snk.patch`](../kernel/patches/0002-tcpc-wusb3801-prefer-try-snk.patch) — pure hardware `WUSB3801_SNK` (`0x80` `Rd`) default + instant non-blocking `/sys/bus/i2c/devices/6-0068/borag_cc_mode` (`snk`/`drp`) for plug-and-play USB-C-to-USB-C keyboard operation without MTP/Files popups.
> - [`0003-mtk-charger-borag-charge-limit.patch`](../kernel/patches/0003-mtk-charger-borag-charge-limit.patch) — native TI `BQ25601` hardware bypass/idle guard paired with `BoragBattery` v1.0.
> - `BoragKeychain` v2.3.1 uses Android 12 Material You Dynamic Color (Day/Night, EN/ES), wraps `/product/bin/borag-hid` (using `ln -sn` to avoid `toybox ln -f` `rename()` `-EPERM` on ConfigFS) and `/product/bin/borag-firewall` (`BORAG_OUT` + `BORAG_IN`), and supports both rootless (`borag_ctl` + `sys.borag.hid_req`) and optional rooted modes.

- **Architecture (Model 1 — Pure HID Injector + KeePassDX/Magikeyboard):**
  - **KeePassDX 4.6.0 Libre** (`/product/app/KeePassDX/`) manages `.kdbx` v4 vaults with FPC fingerprint unlock and injects credentials via **Magikeyboard** (`InputConnection`, zero Android clipboard exposure).
  - **`BoragKeychain.apk`** (`/product/app/BoragKeychain/`, `com.borag.keychain`, **49.6 KB**, **zero `INTERNET` permission**, `FLAG_SECURE`) receives text from **Magikeyboard** or **Binary Eye** (`ACTION_SEND`), types it over `/dev/hidg0` with **ES-LATAM / ES-ES / US** layouts and configurable speed (`5–120 ms`), and **immediately wipes the input buffer from memory**.
  - Includes a built-in **USB & Off-Grid** tab wrapping `/product/bin/borag-hid` and `/product/bin/borag-radios`.

---

## 1. Surgical 4-Byte Kernel Fix for MediaTek `f_hid` (`boot_a.img`)

During live hardware validation on `borag` (`SOVS32.121-56-47`, kernel `4.19.191`), `lsusb -v` revealed that MediaTek's stock `drivers/usb/gadget/function/f_hid.c:hidg_alloc()` had a missing `else` branch after `kmemdup(opts->report_desc)`: even when userspace wrote a 63-byte Boot Keyboard descriptor to ConfigFS, execution fell straight through into MediaTek's hardcoded KPOC charger-mode fallback (`0x195ace0`: `sub=0, proto=0, len=4, desc=05 01 09 00 a1 01 c0`), leaking the `kmemdup` buffer and breaking HID keyboard enumeration.

- **Fix ([`scripts/patch_boot_hid.py`](../scripts/patch_boot_hid.py)):** 1 ARM64 instruction (4 bytes) at kernel Image offset `0xa68a90`:
  - Original: `40 05 00 b4` (`cbz x0, 0xa68b38`)
  - Patched : `20 02 00 b5` (`cbnz x0, 0xa68ad4` → jumps directly to `mutex_unlock(&opts->lock)` when `report_desc` is configured; preserves KPOC fallback when `report_desc == NULL`).
- **Result:** 100% stock `vendor_a` `.ko` ABI compatibility, `dm-verity` `enforcing`, `SELinux` `Enforcing`, RSA-4096 AVB-signed `boot_a.img`, and true **USB HID 1.11 Boot Keyboard** enumeration (`bInterfaceClass=3`, `bInterfaceSubClass=1`, `bInterfaceProtocol=1`, `wDescriptorLength=63`, `wMaxPacketSize=8`, Linux `/dev/input/by-id/*-event-kbd`).

---

## 2. USB HID Controller (`/product/bin/borag-hid`)

| Command | Behavior |
|---|---|
| `borag-hid adb+hid` | Composite ADB + HID Boot Keyboard (`0x0e8d:0x201c`, `f1 -> ffs.adb`, `f2 -> hid.gs0`, `/dev/hidg0`) |
| `borag-hid hid-only` | Pure USB Keyboard (`0x1d6b:0x0104`, `100 mA`, `Generic / USB Keyboard`, stops `adbd`, `os_desc/use=0`) |
| `borag-hid reset` | Restores stock Motorola ADB profile (`0x0e8d:0x201c`, starts `adbd`) |
| `borag-hid ufp` | Requests USB-C `port0` Peripheral (`device`/`sink`) role for C-to-C cables |
| `borag-hid status` | Prints active UDC, VID:PID, linked functions, `hid.gs0` attrs, `/dev/hidg*`, and `typec/port0` |
| `borag-hid test` | Sends `"ok\n"` over `/dev/hidg*` after 2 seconds |

> **Default on boot:** `borag` boots in normal ADB mode; activate `HID Solo` or `ADB + HID` with 1 tap inside **Borag Keychain → USB & Off-Grid**.
