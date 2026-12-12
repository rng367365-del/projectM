# FoloToy AI Passport → Muse Gadget

Turn a **FoloToy AI Passport** (ESP32-C3 wearable) into a **Muse Gadget**: push-to-talk voice input with text replies on its screen, paired to your Muse agent through the Muse app.

This repo documents a working conversion done in December 2026, including the two Windows helper scripts used for flashing and token provisioning, and every gotcha hit along the way.

> ⚠️ **This erases the stock FoloToy firmware.** There is no backup and no way back unless FoloToy provides a stock image. Community devices are not verified by Meta and get full access to your agent — only do this on hardware you own.

## Hardware

| | |
|---|---|
| Device | FoloToy AI Passport (folotoy.cn) |
| SoC | ESP32-C3 (QFN32), single-core 160 MHz |
| Flash | 8 MB embedded (XMC) |
| PSRAM | None |
| Display | 240 × 320 |
| Audio | Microphone + speaker |
| Radio | Wi-Fi + Bluetooth 5 (LE) |
| Buttons | Three: OK, UP, DOWN |
| USB | USB-C, native USB Serial/JTAG (USB 2.0) |

A USB-A to USB-C cable works fine — the Passport's USB is 2.0, so nothing is lost through a Type-A port. The cable must carry **data**, not just charge.

## Software

- [Muse Gadget SDK](https://github.com/facebookincubator/muse-gadget-sdk) — the AI Passport is an **experimental** board profile in the SDK (UI, push-to-talk with text replies, three-button menu: OK = talk / pairing confirm, UP/DOWN = menu).
- The SDK's web flasher does **not** list the AI Passport, so the firmware must be built from source.
- Build used here: SDK commit `7f359a414aafd5cfc8757cab6a6c06edcb840d03`, ESP-IDF v6.0.3, device reports `@version 1.0.0+g7f359a41`.
- The firmware is built **tokenless** (`CONFIG_GADGET_SDK_TOKEN` empty). Your personal SDK token is provisioned over USB serial after flashing, so the binary contains no secrets and can be shared.
- Merged flash image: `muse-gadget-ai-passport-merged.bin`, 3,805,184 bytes, SHA-256 `373dd8df65323d1da25a69e124529f9f32c35e2c9da01456418cfafb3def20e3`, flashed at offset `0x0`.

## What you need

- The AI Passport and a USB **data** cable
- A Windows PC with Python (`py` launcher)
- `py -m pip install --upgrade esptool pyserial`
- A Muse account and the Muse mobile app
- An SDK token from [gadgets.muse.ai](https://gadgets.muse.ai) → Account → SDK tokens
- A 2.4 GHz Wi-Fi network

## Step 1 — Flash the firmware

Put `muse-gadget-ai-passport-merged.bin` and [`scripts/flash-ai-passport.py`](scripts/flash-ai-passport.py) in the same folder, plug in the Passport, power it on, and run:

```powershell
py flash-ai-passport.py
```

The script verifies the firmware's size and SHA-256, finds the COM port, and asks you to type `ERASE` before wiping the stock firmware. It then flashes the merged image at 460800 baud (dio / 80 MHz / 8 MB). Success looks like:

```
Hash of data verified.
Hard resetting via RTS pin...
```

Manual equivalent:

```powershell
py -m esptool --chip esp32c3 --port COM3 erase-flash
py -m esptool --chip esp32c3 --port COM3 --baud 460800 write-flash 0x0 muse-gadget-ai-passport-merged.bin
```

## Step 2 — Add your SDK token

The token goes to the device over the USB serial console at 115200 baud:

```
>sdk_token=<your token>
```

A successful provisioning replies `@sdk_token ok` and the device restarts. Tokens are 48 characters and start with `mgst_`.

**Gotcha:** if you send the token line immediately after opening the serial port, the console may not have booted yet and the line is silently missed — no reply at all. [`scripts/add-token-ai-passport.py`](scripts/add-token-ai-passport.py) handles this: it pings `>version` until the console answers, validates the token's shape locally before sending, and prints the device's exact reply. It does not erase or reflash anything.

```powershell
py add-token-ai-passport.py
```

Your token is typed hidden, sent only to the Passport over USB, and never saved or printed. **Never share your SDK token in chat, issues, or commits.**

Manual equivalent: `py -m serial.tools.miniterm COM3 115200`, wait for boot logs to settle, paste the `>sdk_token=...` line, press Enter, exit with Ctrl+].

## Step 3 — Pair in the Muse app

1. In the Muse app: **Settings → Devices → Developer mode → turn ON "Allow community devices"**.
2. **Turn ON your phone's Location.** On Android, Bluetooth scanning silently finds nothing when Location is off — this is the single most confusing failure in the whole process ("No devices found" with everything else correct). Also allow the Muse app the **Nearby devices** permission.
3. Settings → Devices → **+**, keep the Passport powered on and next to the phone, and pick `MuseGadget-XXXXXX`.
4. Confirm pairing with a press of **OK** on the Passport.
5. Choose your **2.4 GHz** Wi-Fi network.

## Using it

- **Hold OK** and speak; release to send. Replies appear as text on the screen.
- **UP / DOWN** navigate the menu; **OK** selects.

## Limitations

These come from the hardware (ESP32-C3, no PSRAM) and the experimental board profile:

- **Text replies only** — no spoken responses.
- No wake word, no live voice conversation, no images, no home-network tunnel.
- **OTA updates are disabled** in this profile. Updating means reflashing over USB; pairing and Wi-Fi settings live in NVS and survive a reflash *without* erase.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| No COM port appears | Charge-only cable, or Passport off | Use a data cable, power on, check Device Manager → Ports for "USB Serial Device (COMx)"; plug directly into the PC, not a hub |
| Flash fails / hash mismatch | Wrong image or interrupted write | Re-download the `.bin`, verify SHA-256, re-run the script |
| No `@sdk_token ok` reply | Token sent before the console booted | Use `add-token-ai-passport.py`, which waits for the console; or wait for boot logs to settle in miniterm |
| Token rejected by the script | Bad copy/paste | Token must be exactly 48 characters starting with `mgst_`; re-copy from gadgets.muse.ai |
| "No devices found" in the app | "Allow community devices" off, **phone Location off**, or Nearby devices permission denied | Turn all three on, keep the Passport powered and nearby, tap Scan again |
| Pairing fails at Wi-Fi | 5 GHz-only network | Use a 2.4 GHz SSID |

## Repo layout

```
README.md
scripts/
  flash-ai-passport.py      # verify + erase + flash + token prompt
  add-token-ai-passport.py  # token-only provisioning (no reflashing)
```

## Credits

- [Muse Gadget SDK](https://github.com/facebookincubator/muse-gadget-sdk) by Meta — firmware, board profile, and pairing flow.
- FoloToy — the AI Passport hardware.
- Built and documented with Muse, December 2026.

## Disclaimer

Unofficial community project. Not affiliated with or verified by Meta or FoloToy. Flashing third-party firmware voids any warranty and permanently replaces the stock firmware. Proceed at your own risk.
