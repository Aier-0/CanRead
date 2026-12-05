<div align="center">

# CanRead

### CAN Bus Monitoring & Protocol Analysis

**English** | [Português (Brasil)](README.pt-BR.md)

![Platform](https://img.shields.io/badge/Platform-ESP32-E7352C?style=for-the-badge&logo=espressif&logoColor=white)
![Protocol](https://img.shields.io/badge/Protocol-CAN%20%7C%20J1939-2563EB?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Wireshark](https://img.shields.io/badge/Wireshark-1679A7?style=for-the-badge&logo=wireshark&logoColor=white)
![License](https://img.shields.io/badge/License-GPLv3-blue?style=for-the-badge)

**Capture. Decode. Analyze. Understand.**

[Overview](#overview) · [Features](#features) · [Architecture](#architecture) · [Getting started](#getting-started) · [License](#license)

</div>

---

## Overview

CanRead is an embedded hardware and software platform designed for passive monitoring, acquisition and analysis of CAN bus communications across compatible CAN networks.

Built around the ESP32 TWAI controller and the SLCAN (Lawicel) protocol, the project provides a low-cost interface between CAN networks and desktop analysis tools such as Wireshark.

The platform enables real-time inspection of CAN frames, identifiers, payloads and message timing, with support for SAE J1939 analysis in compatible desktop tools.

## Features

| Feature | Description |
|---|---|
| CAN acquisition | Passive monitoring of Classical CAN traffic |
| SAE J1939 | Analysis of 29-bit identifiers, PGNs, source addresses and message payloads |
| SLCAN interface | Serial communication using the Lawicel protocol |
| Live monitoring | Real-time traffic inspection through Wireshark |
| PCAPNG recording | Capture storage for offline analysis and comparison |
| Cross-platform support | Linux and Windows host workflows |
| Bus diagnostics | Monitoring of receive errors, bus errors, queue overruns and dropped frames |
| Proprietary messages | Investigation of manufacturer-specific PGNs and payload behavior |
| Diagnostic correlation | Comparison of captured traffic with measurements from external diagnostic tools |

## Architecture

```mermaid
flowchart LR
    A[CAN Bus] --> B[SN65HVD230]
    B --> C[ESP32 / TWAI]
    C -->|USB Serial / SLCAN| D[Python Bridge]
    D --> E[Wireshark]
    D --> F[PCAPNG Capture]
```

The firmware operates in **listen-only mode**, without transmitting CAN messages or acknowledging received frames. The host bridge handles serial communication, capture processing and diagnostic reporting.

## Hardware

| Component | Specification |
|---|---|
| Microcontroller | ESP32 DevKit V1 |
| CAN transceiver | SN65HVD230, 3.3 V |
| CAN TX | GPIO 21 |
| CAN RX | GPIO 22 |
| Default CAN bitrate | 250 kbit/s |
| Default serial bitrate | 921600 baud |
| Host interface | USB serial |

The current hardware is a development prototype. Automotive-grade isolation, transient protection and power conditioning should be considered before permanent vehicle installation. Never connect vehicle battery voltage directly to the ESP32.

## Software stack

- **Firmware:** C++ / Arduino / ESP32 TWAI
- **Build environment:** PlatformIO
- **Host bridge:** Python / pySerial
- **Linux integration:** SocketCAN / can-utils / SLCAN
- **Windows integration:** PCAPNG capture / named pipes / pywin32
- **Traffic analysis:** Wireshark / TShark

## Getting started

### Firmware

With PlatformIO installed, connect the ESP32 and run from the project directory:

~~~bash
pio run -e esp32dev
pio run -e esp32dev -t upload
~~~

### Linux

Install Python, pySerial, can-utils and Wireshark using your distribution's package manager.

~~~bash
python -m pip install -r requirements.txt
~~~

Start the bridge:

~~~bash
python tools/can_bridge.py
~~~

Use the PTY path reported by the bridge in a separate terminal:

~~~bash
sudo slcand -o -c -s5 -S 921600 /dev/pts/N
sudo ip link set can0 up
~~~

Replace `/dev/pts/N` with the actual path. Select `can0` in Wireshark.

### Windows

Install Python, Wireshark and the USB serial driver appropriate for your ESP32 board.

Install the dependencies:

~~~powershell
py -m pip install -r requirements.txt
~~~

Start live capture with Wireshark:

~~~powershell
py .\tools\can_bridge_windows.py --live
~~~

Select the appropriate COM port when prompted.

For capture without the live interface:

~~~powershell
py .\tools\can_bridge_windows.py
~~~

### Windows capture options

Live mode (`--live`) opens Wireshark and simultaneously records to `capturas/`. Without this option, only the PCAPNG file is recorded. Example at 500 kbit/s:

~~~powershell
py .\tools\can_bridge_windows.py --live --bitrate 500
~~~

Available CAN bitrates in the script: 125, 250, 500 and 1000 kbit/s. Use `--help` for other options.

### Serial compatibility (115200 baud)

Flash the alternative firmware:

~~~bash
pio run -e esp32dev_compat -t upload
~~~

On Windows:

~~~powershell
py .\tools\can_bridge_windows.py --live --baud 115200
~~~

On Linux:

~~~bash
python tools/can_bridge.py --baud 115200
~~~

In another terminal, replace `N` with the reported PTY number:

~~~bash
sudo slcand -o -c -s5 -S 115200 /dev/pts/N
sudo ip link set can0 up
~~~

## J1939 analysis

The analyzer supports research into standard and proprietary J1939 traffic, including:

- Parameter Group Numbers (PGNs) and source addresses.
- Standard operating parameters, such as engine speed (SPN 190).
- Transport Protocol messages (TP.CM and TP.DT).
- Periodic message behavior and payload changes.
- Electronic control unit communication during operating-state transitions.

Example Wireshark display filter for messages originating from source address `0x3D`:

~~~text
(can.id & 0xFF) == 0x3D
~~~

Manufacturer-specific payload definitions require independent validation. Captured messages should not be treated as confirmed parameter mappings without supporting evidence.

## Project status

![Status](https://img.shields.io/badge/Status-Active%20Development-blue)

The project is under active development. Current work includes improvements to capture reliability, diagnostic reporting, protocol analysis and documentation. Compatibility with individual networks and bitrates requires validation. CAN FD is not supported by the current hardware.

**v0.1.0 validation:** firmware build, upload and initialization on Linux and Windows confirmed. Real CAN capture with the revised firmware and throughput validation remain pending. Host timestamps are approximate; firmware timestamps represent serialization time (60-second cycle). Live display drops are independent of disk recording. See [hardware](docs/hardware.md) and [validation](docs/validation.md).

See also [Performance and potential bottlenecks](docs/performance/BOTTLENECKS.md).

## Contributing

Bug reports, technical discussions, reproducible test results and documentation improvements are welcome through GitHub Issues and Pull Requests.

Please remove vehicle identifiers and other sensitive information before sharing capture files.

## License

This project is made available under the **GNU General Public License v3.0 (GPLv3)**.

See [LICENSE](LICENSE) for the complete terms. Third-party dependencies remain subject to their respective licenses.

## Disclaimer

This is an independent engineering and diagnostic research project. It is not affiliated with, endorsed by or sponsored by any vehicle or component manufacturer.

The project is provided without warranty. Use appropriate electrical protection and safe diagnostic procedures. It is not a certified automotive diagnostic or safety-critical device.

---

<div align="center">

**CanRead** · Embedded Systems · CAN Networks · Protocol Analysis

</div>
