#!/usr/bin/env python3
"""
Flash the tokenless Muse firmware onto a FoloToy AI Passport (ESP32-C3)
from Windows, then send your SDK token to the device over USB serial.

Usage (PowerShell, in the folder containing both this file and the .bin):
    py -m pip install --upgrade esptool pyserial
    py flash-ai-passport.py

Your SDK token is typed locally (hidden), sent only to the Passport over
USB, and never saved to disk or printed.
"""
import getpass
import hashlib
import subprocess
import sys
import time
from pathlib import Path

BIN_NAME = "muse-gadget-ai-passport-merged.bin"
EXPECTED_SHA256 = "373dd8df65323d1da25a69e124529f9f32c35e2c9da01456418cfafb3def20e3"
EXPECTED_SIZE = 3805184


def fail(msg):
    print("\n" + msg)
    sys.exit(1)


def find_firmware():
    here = Path(__file__).resolve().parent
    for folder in (here, Path.cwd()):
        candidate = folder / BIN_NAME
        if candidate.is_file():
            return candidate
    fail(
        f"Could not find {BIN_NAME}.\n"
        "Put this script in the same folder as the firmware file I sent you, "
        "then run it again."
    )


def verify_firmware(path):
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if len(data) != EXPECTED_SIZE or digest != EXPECTED_SHA256:
        fail(
            "The firmware file does not match the build I sent you "
            f"(size {len(data)}, sha256 {digest}).\n"
            "Re-download the .bin and try again - do not flash this copy."
        )
    print(f"Firmware verified: {path.name} ({len(data) / 1e6:.1f} MB, sha256 matches).")


def pick_port():
    try:
        from serial.tools import list_ports
    except ImportError:
        fail("pyserial is missing. Run:  py -m pip install --upgrade esptool pyserial")
    ports = list(list_ports.comports())
    if not ports:
        fail(
            "No serial ports found. Connect the Passport with a USB-C *data* cable, "
            "power it on, and run this again."
        )
    print("\nSerial ports found:")
    for i, p in enumerate(ports, 1):
        print(f"  {i}. {p.device}  {p.description or ''}".rstrip())
    if len(ports) == 1:
        choice = input(f"Use {ports[0].device}? [Y/n] ").strip().lower()
        if choice in ("", "y", "yes"):
            return ports[0].device
        fail("Stopped - nothing was flashed.")
    while True:
        raw = input(f"Which number is the Passport? [1-{len(ports)}] ").strip()
        if raw.isdigit() and 1 <= int(raw) <= len(ports):
            return ports[int(raw) - 1].device
        print("Please enter one of the numbers above.")


def run_esptool(args):
    cmd = [sys.executable, "-m", "esptool"] + args
    print("\n> " + " ".join(cmd))
    result = subprocess.run(cmd)
    if result.returncode != 0:
        fail(
            "esptool reported an error (see above). Nothing further was done.\n"
            "Common fixes: use a data cable, close any serial monitor, "
            "hold the boot/OK button while plugging in, then re-run this script."
        )


def send_token(port):
    print(
        "\nThe Passport should now restart into the Muse UI.\n"
        "Next, your SDK token (from gadgets.muse.ai > Account > SDK tokens) "
        "goes to the device over USB. It is typed hidden and not saved."
    )
    token = getpass.getpass("Paste SDK token (or press Enter to skip): ").strip()
    if not token:
        print(
            "Skipped. You can add it later in a serial terminal at 115200 baud:\n"
            "  >sdk_token=<your token>"
        )
        return
    import serial  # pyserial, already checked in pick_port

    print("Waiting for the Passport to boot...")
    deadline = time.time() + 30
    last_err = None
    while time.time() < deadline:
        try:
            with serial.Serial(port, 115200, timeout=1) as ser:
                time.sleep(3)  # let boot logs pass
                ser.reset_input_buffer()
                ser.write(f">sdk_token={token}\r\n".encode())
                end = time.time() + 15
                buf = b""
                while time.time() < end:
                    chunk = ser.read(256)
                    if chunk:
                        buf += chunk
                        if b"@sdk_token ok" in buf:
                            print("Token accepted (@sdk_token ok). The Passport will restart.")
                            return
                fail(
                    "No '@sdk_token ok' reply within 15 seconds. The firmware is "
                    "flashed; add the token manually in a serial terminal at "
                    "115200 baud:  >sdk_token=<your token>"
                )
        except serial.SerialException as exc:  # port may vanish during reboot
            last_err = exc
            time.sleep(2)
    fail(f"Could not reopen {port} to send the token ({last_err}). "
         "Add it manually in a serial terminal at 115200 baud.")


def main():
    print("FoloToy AI Passport - Muse firmware flasher")
    firmware = find_firmware()
    verify_firmware(firmware)
    port = pick_port()

    print(
        f"\nAbout to ERASE the Passport on {port} and flash Muse firmware.\n"
        "This wipes the stock FoloToy firmware."
    )
    confirm = input("Type ERASE to continue: ").strip()
    if confirm != "ERASE":
        fail("Stopped - nothing was flashed.")

    run_esptool(["--chip", "esp32c3", "-p", port, "-b", "460800", "erase-flash"])
    run_esptool([
        "--chip", "esp32c3", "-p", port, "-b", "460800",
        "--before", "default-reset", "--after", "hard-reset",
        "write-flash", "--flash-mode", "dio", "--flash-freq", "80m",
        "--flash-size", "8MB", "0x0", str(firmware),
    ])
    print("\nFlash complete - look for 'Hash of data verified' above.")
    send_token(port)
    print(
        "\nLast step, in the Muse app: Settings > Devices > + > "
        "pick MuseGadget-XXXXXX, confirm with OK on the Passport, "
        "and choose your 2.4 GHz Wi-Fi. Then hold OK to talk."
    )


if __name__ == "__main__":
    main()
