package com.borag.keychain;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.util.Arrays;

/**
 * Pure Java USB HID 1.11 Boot Keyboard scancode injector over /dev/hidg*.
 * Supports ES-LATAM, ES-ES, and US layouts with real modifier sequencing and dead-key handling.
 */
public final class HidKeyboard {

    public static final int LAYOUT_LATAM = 0;
    public static final int LAYOUT_ES    = 1;
    public static final int LAYOUT_US    = 2;

    public static final byte MOD_NONE   = 0x00;
    public static final byte MOD_LCTRL  = 0x01;
    public static final byte MOD_LSHIFT = 0x02;
    public static final byte MOD_LALT   = 0x04;
    public static final byte MOD_RALT   = 0x40; // AltGr

    public static final byte KEY_ENTER     = 0x28;
    public static final byte KEY_ESC       = 0x29;
    public static final byte KEY_BACKSPACE = 0x2A;
    public static final byte KEY_TAB       = 0x2B;
    public static final byte KEY_SPACE     = 0x2C;

    private static final class KeyStroke {
        byte mod;
        byte code;
        boolean dead;
    }

    public static File findHidDevice() {
        File f0 = new File("/dev/hidg0");
        if (f0.exists()) return f0;
        File f1 = new File("/dev/hidg1");
        if (f1.exists()) return f1;
        File dev = new File("/dev");
        File[] list = dev.listFiles();
        if (list != null) {
            for (File f : list) {
                if (f.getName().startsWith("hidg")) return f;
            }
        }
        return null;
    }

    public static boolean isHidReady() {
        File f = findHidDevice();
        return f != null && f.exists();
    }

    private static File openWritableHid() throws IOException {
        File dev = findHidDevice();
        if (dev == null) {
            throw new IOException("No se encontró /dev/hidg*. Activá 'HID Solo' o 'ADB + HID' en la pestaña USB.");
        }
        if (!dev.canWrite()) {
            RootShell.run("chmod 0666 /dev/hidg*");
        }
        if (!dev.canWrite()) {
            throw new IOException("Sin permiso de escritura en " + dev.getAbsolutePath() + " (¿otorgaste root en Magisk?)");
        }
        return dev;
    }

    private static void sleepMs(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException ignored) {
            Thread.currentThread().interrupt();
        }
    }

    private static void sendReport(FileOutputStream fos, byte[] report) throws IOException {
        fos.write(report);
        fos.flush();
    }

    private static void sendKey(FileOutputStream fos, byte mod, byte code, long delayMs) throws IOException {
        if (delayMs < 5) delayMs = 5;
        if (delayMs > 200) delayMs = 200;
        long modD = Math.max(5L, delayMs / 2L);

        byte[] modOnly = new byte[] { mod, 0, 0, 0, 0, 0, 0, 0 };
        byte[] down    = new byte[] { mod, 0, code, 0, 0, 0, 0, 0 };
        byte[] up      = new byte[] { 0, 0, 0, 0, 0, 0, 0, 0 };

        if (mod != 0) {
            sendReport(fos, modOnly);
            sleepMs(modD);
            sendReport(fos, down);
            sleepMs(delayMs);
            sendReport(fos, modOnly);
            sleepMs(modD);
            sendReport(fos, up);
            sleepMs(delayMs);
        } else {
            long hold = (code == KEY_ENTER && delayMs < 60) ? 60 : delayMs;
            sendReport(fos, down);
            sleepMs(hold);
            sendReport(fos, up);
            sleepMs(delayMs);
        }
    }

    public static void sendSpecialKey(byte mod, byte code, long delayMs) throws IOException {
        File dev = openWritableHid();
        try (FileOutputStream fos = new FileOutputStream(dev)) {
            sendKey(fos, mod, code, delayMs);
        }
    }

    /**
     * Types a char[] buffer over USB HID and wipes the buffer immediately in finally{}.
     * Returns number of characters typed.
     */
    public static int typeCharsAndWipe(char[] buf, int layout, long delayMs, boolean appendEnter) throws IOException {
        int typed = 0;
        try {
            File dev = openWritableHid();
            KeyStroke ks = new KeyStroke();
            try (FileOutputStream fos = new FileOutputStream(dev)) {
                for (int i = 0; i < buf.length; i++) {
                    int cp = buf[i];
                    if (lookupKey(layout, cp, ks)) {
                        if (cp == '\n' && i > 0) sleepMs(200);
                        sendKey(fos, ks.mod, ks.code, delayMs);
                        if (ks.dead) {
                            sendKey(fos, MOD_NONE, KEY_SPACE, delayMs);
                        }
                        typed++;
                    }
                }
                if (appendEnter) {
                    if (typed > 0) sleepMs(150);
                    sendKey(fos, MOD_NONE, KEY_ENTER, delayMs);
                }
            }
            return typed;
        } finally {
            Arrays.fill(buf, '\0');
        }
    }

    private static boolean lookupKey(int layout, int cp, KeyStroke k) {
        k.mod = 0;
        k.code = 0;
        k.dead = false;

        if (cp >= 'a' && cp <= 'z') { k.code = (byte) (0x04 + (cp - 'a')); return true; }
        if (cp >= 'A' && cp <= 'Z') { k.mod = MOD_LSHIFT; k.code = (byte) (0x04 + (cp - 'A')); return true; }
        if (cp >= '1' && cp <= '9') { k.code = (byte) (0x1e + (cp - '1')); return true; }
        if (cp == '0')  { k.code = 0x27; return true; }
        if (cp == ' ')  { k.code = KEY_SPACE; return true; }
        if (cp == '\t') { k.code = KEY_TAB; return true; }
        if (cp == '\n') { k.code = KEY_ENTER; return true; }
        if (cp == '\r') { return false; }

        if (layout == LAYOUT_US) {
            switch (cp) {
                case '!': k.mod = MOD_LSHIFT; k.code = 0x1e; return true;
                case '@': k.mod = MOD_LSHIFT; k.code = 0x1f; return true;
                case '#': k.mod = MOD_LSHIFT; k.code = 0x20; return true;
                case '$': k.mod = MOD_LSHIFT; k.code = 0x21; return true;
                case '%': k.mod = MOD_LSHIFT; k.code = 0x22; return true;
                case '^': k.mod = MOD_LSHIFT; k.code = 0x23; return true;
                case '&': k.mod = MOD_LSHIFT; k.code = 0x24; return true;
                case '*': k.mod = MOD_LSHIFT; k.code = 0x25; return true;
                case '(': k.mod = MOD_LSHIFT; k.code = 0x26; return true;
                case ')': k.mod = MOD_LSHIFT; k.code = 0x27; return true;
                case '-': k.code = 0x2d; return true;
                case '_': k.mod = MOD_LSHIFT; k.code = 0x2d; return true;
                case '=': k.code = 0x2e; return true;
                case '+': k.mod = MOD_LSHIFT; k.code = 0x2e; return true;
                case '[': k.code = 0x2f; return true;
                case '{': k.mod = MOD_LSHIFT; k.code = 0x2f; return true;
                case ']': k.code = 0x30; return true;
                case '}': k.mod = MOD_LSHIFT; k.code = 0x30; return true;
                case '\\': k.code = 0x31; return true;
                case '|': k.mod = MOD_LSHIFT; k.code = 0x31; return true;
                case ';': k.code = 0x33; return true;
                case ':': k.mod = MOD_LSHIFT; k.code = 0x33; return true;
                case '\'': k.code = 0x34; return true;
                case '"': k.mod = MOD_LSHIFT; k.code = 0x34; return true;
                case '`': k.code = 0x35; return true;
                case '~': k.mod = MOD_LSHIFT; k.code = 0x35; return true;
                case ',': k.code = 0x36; return true;
                case '<': k.mod = MOD_LSHIFT; k.code = 0x36; return true;
                case '.': k.code = 0x37; return true;
                case '>': k.mod = MOD_LSHIFT; k.code = 0x37; return true;
                case '/': k.code = 0x38; return true;
                case '?': k.mod = MOD_LSHIFT; k.code = 0x38; return true;
                default: return false;
            }
        }

        // Common symbols for ES-LATAM and ES-ES
        switch (cp) {
            case '!': k.mod = MOD_LSHIFT; k.code = 0x1e; return true;
            case '"': k.mod = MOD_LSHIFT; k.code = 0x1f; return true;
            case '$': k.mod = MOD_LSHIFT; k.code = 0x21; return true;
            case '%': k.mod = MOD_LSHIFT; k.code = 0x22; return true;
            case '&': k.mod = MOD_LSHIFT; k.code = 0x23; return true;
            case '/': k.mod = MOD_LSHIFT; k.code = 0x24; return true;
            case '(': k.mod = MOD_LSHIFT; k.code = 0x25; return true;
            case ')': k.mod = MOD_LSHIFT; k.code = 0x26; return true;
            case '=': k.mod = MOD_LSHIFT; k.code = 0x27; return true;
            case '\'': k.code = 0x2d; return true;
            case '?': k.mod = MOD_LSHIFT; k.code = 0x2d; return true;
            case '+': k.code = 0x30; return true;
            case '*': k.mod = MOD_LSHIFT; k.code = 0x30; return true;
            case ',': k.code = 0x36; return true;
            case ';': k.mod = MOD_LSHIFT; k.code = 0x36; return true;
            case '.': k.code = 0x37; return true;
            case ':': k.mod = MOD_LSHIFT; k.code = 0x37; return true;
            case '-': k.code = 0x38; return true;
            case '_': k.mod = MOD_LSHIFT; k.code = 0x38; return true;
            case '<': k.code = 0x64; return true;
            case '>': k.mod = MOD_LSHIFT; k.code = 0x64; return true;
            case 0x00F1: k.code = 0x33; return true; // ñ
            case 0x00D1: k.mod = MOD_LSHIFT; k.code = 0x33; return true; // Ñ
        }

        if (layout == LAYOUT_LATAM) {
            switch (cp) {
                case '|': k.code = 0x35; return true;
                case '@': k.mod = MOD_RALT; k.code = 0x14; return true;
                case '#': k.mod = MOD_LSHIFT; k.code = 0x20; return true;
                case '~': k.mod = MOD_RALT; k.code = 0x30; return true;
                case '\\': k.mod = MOD_RALT; k.code = 0x2d; return true;
                case 0x00BF: k.code = 0x2e; return true; // ¿
                case 0x00A1: k.mod = MOD_LSHIFT; k.code = 0x2e; return true; // ¡
                case '{': k.code = 0x34; return true;
                case '[': k.mod = MOD_LSHIFT; k.code = 0x34; return true;
                case '^': k.mod = MOD_RALT; k.code = 0x34; k.dead = true; return true;
                case '}': k.code = 0x31; return true;
                case ']': k.mod = MOD_LSHIFT; k.code = 0x31; return true;
                case '`': k.mod = MOD_RALT; k.code = 0x31; k.dead = true; return true;
                case 0x00B0: k.mod = MOD_LSHIFT; k.code = 0x35; return true; // °
            }
        } else if (layout == LAYOUT_ES) {
            switch (cp) {
                case '|': k.mod = MOD_RALT; k.code = 0x1e; return true;
                case '@': k.mod = MOD_RALT; k.code = 0x1f; return true;
                case '#': k.mod = MOD_RALT; k.code = 0x20; return true;
                case '~': k.mod = MOD_RALT; k.code = 0x21; return true;
                case '\\': k.mod = MOD_RALT; k.code = 0x35; return true;
                case 0x00A1: k.code = 0x2e; return true; // ¡
                case 0x00BF: k.mod = MOD_LSHIFT; k.code = 0x2e; return true; // ¿
                case '`': k.code = 0x2f; k.dead = true; return true;
                case '^': k.mod = MOD_LSHIFT; k.code = 0x2f; k.dead = true; return true;
                case '[': k.mod = MOD_RALT; k.code = 0x2f; return true;
                case ']': k.mod = MOD_RALT; k.code = 0x30; return true;
                case '{': k.mod = MOD_RALT; k.code = 0x34; return true;
                case '}': k.mod = MOD_RALT; k.code = 0x31; return true;
                case 0x00E7: k.code = 0x31; return true; // ç
                case 0x00C7: k.mod = MOD_LSHIFT; k.code = 0x31; return true; // Ç
            }
        }
        return false;
    }
}
