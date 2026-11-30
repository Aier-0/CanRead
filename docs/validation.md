# Release validation (pending)

- [ ] CI builds both firmware environments.
- [ ] Flash ESP32 and test 921600 and compatibility 115200 baud.
- [ ] Verify Linux SocketCAN and Windows disk/live capture, including closing Wireshark mid-capture.
- [ ] Compare standard, extended and RTR frames with a reference transmitter and active ACK node.
- [ ] Test 125/250/500/1000 kbit/s, low and high load, 60-minute capture.
- [ ] Compare counts and inspect MISSED, OVERRUN, SERIALDROP, WRITEERR and live drops.
- [ ] Verify timestamps, USB disconnect, shutdown and passive operation with reference equipment.
- [ ] Verify dependency licenses and clean installation on both platforms.
