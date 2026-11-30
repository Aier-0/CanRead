# CanRead v0.1.0 — initial public pre-release (draft)

Passive Classical CAN reader with ESP32, SLCAN, Linux SocketCAN and Windows PCAPNG/live Wireshark capture. Supports standard and extended identifiers and RTR serialization. GPLv3.

Limitations: no CAN FD, no galvanic isolation, serial throughput can limit capture, host timestamps are not hardware arrival timestamps. Live viewer may drop frames independently of disk capture. Validate both firmware builds and hardware before publishing. Do not advertise untested bitrates as verified.
