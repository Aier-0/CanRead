# Performance and potential bottlenecks

**English** | [Português (Brasil)](BOTTLENECKS.pt-BR.md)

> [!IMPORTANT]
> This is a theoretical study. Calculations neither demonstrate frame loss nor guarantee practical performance. Experimental validation is required.

## CAN bus load

Classical J1939 uses 29-bit identifiers and typically operates at 250 or 500 kbit/s. The 1 Mbit/s rate is considered here for general Classical CAN use, not as a typical J1939 rate.

A 20–50% load is used as a reference scenario, not a verified vehicle average. Load can reach 100% in bursts or continuously when enough messages are pending. Arbitration favors higher-priority messages; others may be delayed. Diagnostics, programming, excessive traffic and retransmissions can increase load.

## Calculation model

- Extended frame with 8 payload bytes: approximately 135 bus bits, including overhead, interframe spacing and estimated bit stuffing.
- SLCAN: 27 bytes per frame (type, 8 ID characters, DLC, 16 data characters and CR); 31 bytes with a four-character timestamp.
- UART 8N1: 10 bits per byte; 921600 baud provides a theoretical 92,160 B/s.
- Frames/s = bitrate × load / 135; payload = frames/s × 8; SLCAN output = frames/s × 27 or 31.

Actual frame lengths vary. Short frames, 11-bit IDs, errors and bit stuffing may change the results. The physical 250 kbit/s rate corresponds to 31,250 B/s of bus bits, not payload.

## Estimated traffic at 250 kbit/s

| Load | Frames/s | Payload (B/s) | SLCAN (B/s) | With timestamp (B/s) |
|---:|---:|---:|---:|---:|
| 10% | 185 | 1,481 | 5,000 | 5,741 |
| 20% | 370 | 2,963 | 10,000 | 11,481 |
| 25% | 463 | 3,704 | 12,500 | 14,352 |
| 30% | 556 | 4,444 | 15,000 | 17,222 |
| 40% | 741 | 5,926 | 20,000 | 22,963 |
| 50% | 926 | 7,407 | 25,000 | 28,704 |
| 70% | 1,296 | 10,370 | 35,000 | 40,185 |
| 83% | 1,537 | 12,296 | 41,500 | 47,648 |
| 100% | 1,852 | 14,815 | 50,000 | 57,407 |

## Serial capacity

| Baud | Capacity (B/s) | Frames/s without timestamp | With timestamp |
|---:|---:|---:|---:|
| 115200 | 11,520 | 426 | 371 |
| 230400 | 23,040 | 853 | 743 |
| 460800 | 46,080 | 1706 | 1486 |
| 921600 | 92,160 | 3413 | 2972 |
| 1500000 | 150,000 | 5555 | 4838 |
| 2000000 | 200,000 | 7407 | 6451 |
| 2500000 | 250,000 | 9259 | 8064 |
| 3000000 | 300,000 | 11111 | 9677 |

## Estimated limits at 921600 baud

| CAN | SLCAN at 100% (B/s) | With timestamp (B/s) | Maximum load without/with timestamp |
|---|---:|---:|---:|
| 250 kbit/s | 50,000 | 57,407 | 100.0% / 100.0% |
| 500 kbit/s | 100,000 | 114,815 | 92.2% / 80.3% |
| 1000 kbit/s | 200,000 | 229,630 | 46.1% / 40.1% |

## Potential bottlenecks

- UART and USB-serial bridge: sustained throughput, high baud rate compatibility and buffering.
- TWAI: RX queue, interrupts, processing and frame loss during bursts.
- Firmware: ASCII conversion, timestamps, blocking serial writes and additional tasks (e.g. OLED display).
- Host: serial reading, decoding, recording and Wireshark visualization. Display drops do not necessarily imply recording losses.

## Possible improvements

- Retain 921600 baud for 250 kbit/s networks; test higher rates after identifying the USB-serial bridge.
- Preserve SLCAN for compatibility and investigate an optional binary mode. A hypothetical 16-byte frame format would reduce demand by about 48% compared with timestamped SLCAN; at 1 Mbit/s and 100% load it would require approximately 118,519 B/s, before additional overhead.
- Evaluate queues, batched writes and independent tasks. Buffers absorb bursts but cannot solve sustained saturation.

## Experimental validation

Compare frames sent by a reference source with recorded frames at different bitrates, DLCs, loads and timestamp settings. Monitor TWAI losses, queues, serial throughput and host-side losses. Also test with additional tasks enabled, if implemented.

**Conclusion:** 921600 baud provides theoretical headroom for 250 kbit/s J1939 under this model. At 500 kbit/s and 1 Mbit/s, SLCAN may limit capture. None of these limits has been experimentally demonstrated in this study.
