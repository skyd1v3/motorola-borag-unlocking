#!/usr/bin/env python3
"""
Prueba mínima de handshake MTK (100% stdlib, sin dependencias externas, solo lectura)
pensada para ejecutar directamente en el HOST Linux y descartar latencia de VM/QEMU.

Uso en el host (con el passthrough USB a la VM desactivado temporalmente):
  sudo python3 host-handshake-test.py
"""

import os
import select
import struct
import sys
import termios
import time


def set_raw(fd):
    attrs = termios.tcgetattr(fd)
    attrs[0] = 0  # iflag
    attrs[1] = 0  # oflag
    attrs[2] = termios.CS8 | termios.CREAD | termios.CLOCAL  # cflag
    attrs[3] = 0  # lflag
    attrs[4] = termios.B921600
    attrs[5] = termios.B921600
    attrs[6][termios.VMIN] = 0
    attrs[6][termios.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSANOW, attrs)


def read_wait(fd, n, timeout=0.05):
    buf = bytearray()
    deadline = time.monotonic() + timeout
    while len(buf) < n:
        rem = deadline - time.monotonic()
        if rem <= 0:
            break
        r, _, _ = select.select([fd], [], [], rem)
        if not r:
            break
        chunk = os.read(fd, n - len(buf))
        if not chunk:
            break
        buf.extend(chunk)
    return bytes(buf)


def cmd_read(fd, cmd, resp_len):
    os.write(fd, bytes([cmd]))
    echo = read_wait(fd, 1, 0.3)
    if echo != bytes([cmd]):
        print(f"  cmd {cmd:#04x}: eco inesperado {echo.hex()}")
        return None
    return read_wait(fd, resp_len, 0.3)


def main():
    dev_path = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyACM0"
    print(f"[*] Esperando {dev_path} en el HOST (poll 5ms, solo lectura)...")
    print("[*] Conectá el Moto E22 apagado (sin botones). Ctrl+C para salir.")
    try:
        while True:
            if not os.path.exists(dev_path):
                time.sleep(0.005)
                continue

            t_open = time.monotonic()
            try:
                fd = os.open(dev_path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
            except OSError as e:
                time.sleep(0.01)
                continue

            print(f"[+] Abierto {dev_path}!")
            try:
                set_raw(fd)
                seq = [0xA0, 0x0A, 0x50, 0x05]
                idx = 0
                trace = []
                while time.monotonic() - t_open < 3.0:
                    b = seq[idx]
                    expected = (~b) & 0xFF
                    try:
                        os.write(fd, bytes([b]))
                    except OSError as e:
                        print(f"[!] Error write: {e}")
                        break
                    resp = read_wait(fd, 64, 0.03)
                    if resp:
                        trace.append((f"{b:02x}", resp.hex(), repr(resp)))
                        if resp[-1] == expected:
                            idx += 1
                            if idx == len(seq):
                                dt = (time.monotonic() - t_open) * 1000
                                print(f"[OK] HANDSHAKE EXITOSO en {dt:.1f} ms! traza={trace[-4:]}")
                                hw = cmd_read(fd, 0xFD, 4)
                                if hw and len(hw) >= 4:
                                    hwc, st = struct.unpack(">HH", hw[:4])
                                    print(f"  HW_CODE={hwc:#06x} status={st:#06x}")
                                ver = cmd_read(fd, 0xFC, 8)
                                if ver and len(ver) >= 8:
                                    sub, hv, sv, st = struct.unpack(">HHHH", ver[:8])
                                    print(f"  HW_SUB={sub:#06x} HW_VER={hv:#06x} SW_VER={sv:#06x}")
                                cfg = cmd_read(fd, 0xD8, 6)
                                if cfg and len(cfg) >= 6:
                                    tc, st = struct.unpack(">IH", cfg[:6])
                                    print(
                                        f"  TARGET_CFG={tc:#010x} | "
                                        f"SBC={bool(tc&1)} SLA={bool(tc&2)} DAA={bool(tc&4)} "
                                        f"MEM_R_AUTH={bool(tc&0x40)} MEM_W_AUTH={bool(tc&0x80)}"
                                    )
                                print("[*] Listo (solo lectura). Si queda pantalla negra, mantené Power ~12s.")
                                return
                        else:
                            idx = 0
                    else:
                        trace.append((f"{b:02x}", "TIMEOUT", ""))
                        idx = 0
                print(f"[X] Sin handshake tras {(time.monotonic()-t_open)*1000:.0f} ms. Últimos eventos: {trace[-12:]}")
            finally:
                os.close(fd)
            while os.path.exists(dev_path):
                time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nDetenido.")


if __name__ == "__main__":
    main()
