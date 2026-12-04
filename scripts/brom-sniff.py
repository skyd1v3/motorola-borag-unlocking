#!/usr/bin/env python3
"""
Diagnóstico USB de bajo nivel (100% solo lectura) para handshake BROM/Preloader MTK.

A diferencia del poll estándar de 300ms, sondea 0e8d:0003 y 0e8d:2000 cada 10ms,
registra exactamente qué bytes responde el dispositivo al handshake (A0 0A 50 05)
y, si el handshake responde, consulta únicamente:
  - 0xFD GET_HW_CODE
  - 0xFC GET_HW_SW_VER
  - 0xD8 GET_TARGET_CONFIG (SBC / SLA / DAA)
"""

import os
import struct
import sys
import time
from datetime import datetime
from pathlib import Path

import usb.core
import usb.util

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT / "evidence" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / f"sniff-{datetime.now().strftime('%Y%m%d-%H%M%S')}.log"

TARGET_PIDS = {
    0x0003: "BROM",
    0x2000: "PRELOADER",
    0x0B40: "META",
}


def log(msg: str):
    line = f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] {msg}"
    print(line, flush=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def find_cdc_endpoints(dev):
    cfg = dev.get_active_configuration()
    # Buscar interfaz CDC Data (class 0x0A) o cualquier interfaz con bulk IN + OUT
    for intf in cfg:
        ep_out = usb.util.find_descriptor(
            intf,
            custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_OUT
            and usb.util.endpoint_type(e.bmAttributes) == usb.util.ENDPOINT_TYPE_BULK,
        )
        ep_in = usb.util.find_descriptor(
            intf,
            custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_IN
            and usb.util.endpoint_type(e.bmAttributes) == usb.util.ENDPOINT_TYPE_BULK,
        )
        if ep_out and ep_in:
            return intf, ep_out, ep_in
    return None, None, None


def read_exact(ep_in, n, timeout=500):
    buf = bytearray()
    deadline = time.monotonic() + (timeout / 1000.0)
    while len(buf) < n and time.monotonic() < deadline:
        try:
            chunk = bytes(ep_in.read(max(n - len(buf), ep_in.wMaxPacketSize), timeout=100))
            if chunk:
                buf.extend(chunk)
        except usb.core.USBTimeoutError:
            continue
    return bytes(buf)


def cmd_read(ep_out, ep_in, cmd_byte: int, resp_len: int):
    ep_out.write(bytes([cmd_byte]), timeout=500)
    echo = read_exact(ep_in, 1, timeout=500)
    if echo != bytes([cmd_byte]):
        log(f"  cmd {cmd_byte:#04x}: eco inesperado {echo.hex()} (esperado {cmd_byte:02x})")
        return None
    return read_exact(ep_in, resp_len, timeout=500)


def probe_device(dev):
    pid = dev.idProduct
    mode = TARGET_PIDS.get(pid, hex(pid))
    log(f"Detectado 0e8d:{pid:04x} ({mode}) bus={dev.bus} addr={dev.address}")
    if pid == 0x0B40:
        log("El dispositivo entró en META MODE (0e8d:0b40). No responde handshake BROM/Preloader.")
        return False

    try:
        cfg = dev.get_active_configuration()
    except Exception:
        cfg = None
    if cfg is None:
        try:
            dev.set_configuration()
            cfg = dev.get_active_configuration()
        except Exception as e:
            log(f"Aviso en set_configuration: {e}")

    try:
        if cfg is not None:
            for intf in cfg:
                if dev.is_kernel_driver_active(intf.bInterfaceNumber):
                    log(f"Desacoplando driver del kernel en interfaz {intf.bInterfaceNumber}...")
                    dev.detach_kernel_driver(intf.bInterfaceNumber)
    except Exception as e:
        log(f"Aviso al desacoplar kernel driver: {e}")

    intf, ep_out, ep_in = find_cdc_endpoints(dev)
    if not ep_out or not ep_in:
        log("ERROR: No se encontraron endpoints Bulk IN/OUT.")
        return False

    log(
        f"Interfaz {intf.bInterfaceNumber} (class={intf.bInterfaceClass:#x}) "
        f"EP_OUT={ep_out.bEndpointAddress:#x} EP_IN={ep_in.bEndpointAddress:#x}"
    )

    try:
        usb.util.claim_interface(dev, intf.bInterfaceNumber)
    except Exception as e:
        log(f"ERROR al reclamar interfaz: {e}")
        return False

    # Configurar línea CDC-ACM (921600 8N1) + RTS (igual que mtkclient Port.py)
    try:
        line_coding = struct.pack("<IBBB", 921600, 0, 0, 8)
        dev.ctrl_transfer(0x21, 0x20, 0, 0, line_coding, timeout=100)
        dev.ctrl_transfer(0x21, 0x22, 0x02, 0, None, timeout=100)
        log("CDC line coding + RTS configurados.")
    except Exception as e:
        log(f"Aviso en CDC ctrl_transfer: {e}")

    # Handshake MTK estándar: enviar 0xA0 hasta recibir 0x5F, luego 0x0A->0xF5, 0x50->0xAF, 0x05->0xFA
    seq = [0xA0, 0x0A, 0x50, 0x05]
    idx = 0
    raw_trace = []
    t0 = time.monotonic()

    for attempt in range(80):
        b = seq[idx]
        expected = (~b) & 0xFF
        try:
            ep_out.write(bytes([b]), timeout=100)
            resp = bytes(ep_in.read(ep_in.wMaxPacketSize, timeout=40))
            raw_trace.append((f"{b:02x}", resp.hex(), repr(resp)))
            if resp and resp[-1] == expected:
                idx += 1
                if idx == len(seq):
                    dt = (time.monotonic() - t0) * 1000
                    log(f"HANDSHAKE EXITOSO en {dt:.1f} ms! Traza={raw_trace[-4:]}")
                    break
            else:
                idx = 0
        except usb.core.USBTimeoutError:
            raw_trace.append((f"{b:02x}", "TIMEOUT", ""))
            idx = 0
        except Exception as e:
            log(f"Excepción USB en intento {attempt + 1} (byte {b:02x}): {e}")
            break
    else:
        log(f"Handshake NO completado. Traza completa (últimos 12): {raw_trace[-12:]}")
        return False

    if idx < len(seq):
        log(f"Handshake interrumpido. Traza: {raw_trace[-12:]}")
        return False

    # Consultas de solo lectura tras handshake exitoso
    try:
        hw = cmd_read(ep_out, ep_in, 0xFD, 4)
        if hw and len(hw) >= 4:
            hwcode, status = struct.unpack(">HH", hw[:4])
            log(f"GET_HW_CODE (0xFD): hwcode={hwcode:#06x} status={status:#06x} raw={hw.hex()}")

        ver = cmd_read(ep_out, ep_in, 0xFC, 8)
        if ver and len(ver) >= 8:
            hwsub, hwver, swver, status = struct.unpack(">HHHH", ver[:8])
            log(f"GET_HW_SW_VER (0xFC): hwsub={hwsub:#06x} hwver={hwver:#06x} swver={swver:#06x} status={status:#06x}")

        cfg = cmd_read(ep_out, ep_in, 0xD8, 6)
        if cfg and len(cfg) >= 6:
            tcfg, status = struct.unpack(">IH", cfg[:6])
            sbc = bool(tcfg & 0x01)
            sla = bool(tcfg & 0x02)
            daa = bool(tcfg & 0x04)
            swjtag = bool(tcfg & 0x08)
            epp = bool(tcfg & 0x10)
            cert = bool(tcfg & 0x20)
            memread = bool(tcfg & 0x40)
            memwrite = bool(tcfg & 0x80)
            cmdc8 = bool(tcfg & 0x100)
            log(
                f"GET_TARGET_CONFIG (0xD8): raw={tcfg:#010x} status={status:#06x} | "
                f"SBC={sbc} SLA={sla} DAA={daa} SWJTAG={swjtag} EPP={epp} CERT={cert} "
                f"MEM_READ_AUTH={memread} MEM_WRITE_AUTH={memwrite} CMD_C8_BLOCKED={cmdc8}"
            )
    except Exception as e:
        log(f"Error en comandos de identificación: {e}")

    try:
        usb.util.release_interface(dev, intf.bInterfaceNumber)
    except Exception:
        pass
    return True


def main():
    log(f"Log guardado en: {LOG_FILE}")
    log("Esperando 0e8d:0003 (BROM), 0e8d:2000 (Preloader) o 0e8d:0b40 (META)...")
    log("Conectá el Moto E22 apagado (sin botones). Ctrl+C para salir.")
    try:
        while True:
            for pid in (0x0003, 0x2000, 0x0B40):
                dev = usb.core.find(idVendor=0x0E8D, idProduct=pid)
                if dev is not None:
                    ok = probe_device(dev)
                    if ok:
                        log("Diagnóstico completado (solo lectura). Si queda en pantalla negra, mantené Power ~12s.")
                        return
                    # Esperar a que desaparezca antes de reintentar
                    time.sleep(1.5)
            time.sleep(0.01)
    except KeyboardInterrupt:
        log("Detenido por el usuario.")


if __name__ == "__main__":
    main()
