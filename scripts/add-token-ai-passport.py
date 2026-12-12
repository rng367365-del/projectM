#!/usr/bin/env python3
"""
Add your Muse SDK token to an already-flashed FoloToy AI Passport.

This does NOT erase or reflash anything. It only talks to the Passport's
USB serial console:
  1. sends >version until the console answers (so we know it has booted),
  2. checks the token's shape locally (48 chars, starting mgst_),
  3. sends >sdk_token=<token> and shows the device's reply.

Usage (PowerShell):
    py add-token-ai-passport.py

Your token is typed hidden, sent only to the Passport over USB, and is
never saved to disk or printed.
"""
import getpass
import re
import sys
import time

TOKEN_RE = re.compile(r"^mgst_[A-Za-z0-9_-]{42}[AEIMQUYcgkosw048]$")


def pick_port():
    try:
        from serial.tools import list_ports
    except ImportError:
        print("pyserial is missing. Run:  py -m pip install --upgrade pyserial")
        sys.exit(1)
    ports = list(list_ports.comports())
    if not ports:
        print("No serial ports found. Plug the Passport in with the data cable, "
              "power it on, close any serial monitor, and run this again.")
        sys.exit(1)
    print("Serial ports found:")
    for i, p in enumerate(ports, 1):
        print(f"  {i}. {p.device}  {p.description or ''}".rstrip())
    if len(ports) == 1:
        return ports[0].device
    while True:
        raw = input(f"Which number is the Passport? [1-{len(ports)}] ").strip()
        if raw.isdigit() and 1 <= int(raw) <= len(ports):
            return ports[int(raw) - 1].device
        print("Please enter one of the numbers above.")


def read_for(ser, seconds, want):
    """Read for up to `seconds`; return the first line containing any of
    the byte strings in `want`, else None. Prints @-replies as they come."""
    end = time.time() + seconds
    buf = b""
    while time.time() < end:
        chunk = ser.read(256)
        if not chunk:
            continue
        buf += chunk
        for marker in want:
            if marker in buf:
                for line in buf.splitlines():
                    if marker in line:
                        return line.decode(errors="replace").strip()
                return marker.decode()
    return None


def main():
    import serial

    print("AI Passport - add SDK token (no reflashing)")
    port = pick_port()

    ser = serial.Serial()
    ser.port = port
    ser.baudrate = 115200
    ser.timeout = 0.5
    # Keep DTR/RTS low so opening the port does not reset the ESP32-C3
    # or hold it in download mode.
    ser.dtr = False
    ser.rts = False
    try:
        ser.open()
    except serial.SerialException as exc:
        print(f"Could not open {port}: {exc}")
        print("Close miniterm / any serial monitor using the port, then retry.")
        sys.exit(1)

    with ser:
        # Step 1: wait until the console is alive. The first script sent
        # the token ~3s after opening the port, which can be before the
        # console task starts on a cold boot.
        print(f"\nChecking the console on {port} (Passport powered on, "
              "Muse UI on screen)...")
        alive = None
        for attempt in range(1, 13):  # up to ~60 seconds
            ser.reset_input_buffer()
            ser.write(b">version\r\n")
            ser.flush()
            alive = read_for(ser, 5, [b"@version"])
            if alive:
                break
            print(f"  no reply yet (try {attempt}/12) - if the screen is "
                  "blank, power the Passport off and on")
        if not alive:
            print("\nThe console never answered >version. That means the "
                  "firmware UI may not have booted, or another program "
                  "holds the port.")
            print("Check: screen shows the Muse UI, cable is a data cable, "
                  "miniterm is closed. Then run this again and copy me "
                  "the screen text.")
            sys.exit(1)
        print(f"Console is alive: {alive}")

        # Step 2: token, shape-checked locally before sending.
        while True:
            token = getpass.getpass(
                "\nPaste SDK token (hidden, not saved): ").strip()
            if TOKEN_RE.match(token):
                break
            print("That does not look like an SDK token (expected 48 "
                  "characters starting with mgst_). Re-copy it from "
                  "gadgets.muse.ai > Account > SDK tokens and paste again. "
                  "Nothing was sent.")

        # Step 3: send, retrying if there is no reply at all.
        for attempt in range(1, 4):
            ser.reset_input_buffer()
            ser.write(f">sdk_token={token}\r\n".encode())
            ser.flush()
            reply = read_for(
                ser, 10,
                [b"@sdk_token ok", b"@sdk_token error"])
            if reply and "ok" in reply:
                print(f"\n{reply} - token accepted. The Passport will restart.")
                print("Next, in the Muse app: Settings > Devices > + > "
                      "pick MuseGadget-XXXXXX, confirm with OK on the "
                      "Passport, and choose your 2.4 GHz Wi-Fi.")
                return
            if reply:
                print(f"\nDevice replied: {reply}")
                print("If it says 'error invalid', the pasted token was "
                      "incomplete - re-copy the whole token and run this "
                      "again. If 'error storage', tell Muse that exact reply.")
                sys.exit(1)
            print(f"No reply (try {attempt}/3), resending...")

        print("\nStill no reply to the token, even though >version worked.")
        print("Power the Passport off and on, wait for the Muse UI, then "
              "run this script once more. If it still fails, copy me this "
              "output (it never contains your token).")
        sys.exit(1)


if __name__ == "__main__":
    main()
