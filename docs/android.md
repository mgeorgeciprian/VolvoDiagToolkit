# Android app (experimental)

`android/` wraps the toolkit as an Android app so the dashboard runs on a phone
with a Bluetooth ELM327-type adapter (for example a vLinker MS). **Not yet
verified on a car or on a device** - the Python side is covered by the test
suite, the Android side has only been type-checked.

How it works:

- the unchanged `volvo_diag` package runs in-process through
  [Chaquopy](https://chaquo.com/chaquopy/);
- the phone layout (`/app`: home, gauges, live data, fault codes, car info) is
  served on `127.0.0.1:8080` and shown in a WebView; the desktop dashboard stays at `/`;
- Python on Android cannot open a classic-Bluetooth serial port, so the app runs
  a small SPP <-> TCP bridge and the ELM transport opens
  `socket://127.0.0.1:35000` (the same URL form also reaches a WiFi ELM327 from
  the desktop: `--port socket://192.168.0.10:35000`);
- the YAML definitions ship as APK assets.

## Build

Push to GitHub and run the **android-apk** workflow (Actions tab); the debug APK
is the `volvo-diag-debug-apk` artifact. Locally: JDK 17, Android SDK 34,
Python 3.11 and Gradle 8.9, then `cd android && gradle assembleDebug`.

## Use

1. Pair the adapter in Android's Bluetooth settings.
2. Plug it into the car, ignition on (position II), engine off.
3. Open the app, pick the adapter, **Connect to car**. **Demo** shows the
   dashboard on synthetic data with no car.

The app is read-only (clearing codes is not enabled in it).

## Experimental: the 125k cabin bus on MS-CAN adapters

DIM, ICM and the other cabin modules answer only on the 125k low-speed bus. On
P1 cars that bus is also present on OBD pins 3/11, which is where adapters with
a second transceiver (vLinker MS, OBDLink MX) have their "MS-CAN" channel. The
checkbox (CLI: `--elm-ms-can`) offers that bus and selects it with the STN
protocol command `STP54` (29-bit, 125k) instead of `ATSP7`. A plain ELM327
answers `?` and the switch fails cleanly, falling back to the 500k bus.

This is untested on a car: the pin assignment and the adapter's command set are
both assumptions to confirm with `probe` and a first identity read.

## Sensor check

**Car > Sensor check** runs the CLI's `verify` sweep from the phone: every
defined parameter of the current bus is read once and classed as answered, not
fitted, silent or unreadable. The result is kept on the phone (silent and
not-fitted sensors are then skipped by the dashboard pages, answering
unverified ones are tagged) and saved as `volvo-sensors-<bus>-<date>.csv` in
Downloads/VolvoDiag. That CSV is the input for promoting `candidate`
definitions: see [adding-vehicle.md](adding-vehicle.md).
