# Hardware / Hardware

| ESP32 | SN65HVD230 |
|---|---|
| 3V3 | VCC |
| GND | GND |
| GPIO21 | CTX / D |
| GPIO22 | CRX / R |

CANH and CANL connect in parallel to the compatible bus. Verify the module pin labels and common-mode limits. Do not add 120 Ω termination to an already correctly terminated network; check for an onboard resistor. Never connect 24 V to the ESP32. This prototype is not isolated or automotive-qualified. Use appropriate isolation, transient protection and safe bench testing. Listen-only does not provide ACK; a bench transmitter needs another active receiver. Classical CAN only.

CANH e CANL são ligados em paralelo à rede compatível. Confira a pinagem e os limites de modo comum. Não acrescente 120 Ω a uma rede já terminada corretamente; confira o resistor da placa. Nunca aplique 24 V ao ESP32. O protótipo não possui isolamento nem qualificação automotiva. Use proteção adequada e testes de bancada. O modo passivo não fornece ACK; um transmissor em bancada precisa de outro receptor ativo. Apenas CAN clássico.
