# Desempenho e possíveis gargalos

[English](BOTTLENECKS.md) | **Português (Brasil)**

> [!IMPORTANT]
> Este estudo é teórico. Os cálculos não comprovam perdas de quadros nem garantem desempenho na prática. As hipóteses precisam de validação experimental.

## Ocupação da rede CAN

J1939 clássico utiliza identificadores de 29 bits e normalmente opera a 250 ou 500 kbit/s. A taxa de 1 Mbit/s é considerada aqui para o uso geral de CAN clássico, não como taxa típica de J1939.

Uma ocupação de 20–50% é usada como cenário de referência, não como média comprovada de veículos. A rede pode atingir 100% em rajadas ou continuamente quando há mensagens suficientes aguardando transmissão. A arbitragem prioriza mensagens de maior prioridade; as demais podem sofrer atrasos. Diagnóstico, programação, tráfego excessivo e retransmissões podem elevar a ocupação.

## Modelo de cálculo

- Quadro estendido com 8 bytes úteis: aproximadamente 135 bits na rede, incluindo overhead, intervalo entre quadros e uma estimativa de bit stuffing.
- SLCAN: 27 bytes por quadro (tipo, 8 caracteres de ID, DLC, 16 caracteres de dados e CR); 31 bytes com timestamp de 4 caracteres.
- UART 8N1: 10 bits por byte; 921600 baud equivale a 92.160 B/s teóricos.
- Quadros/s = bitrate × ocupação / 135; dados úteis = quadros/s × 8; saída SLCAN = quadros/s × 27 ou 31.

O tamanho real dos quadros varia. Quadros curtos, IDs de 11 bits, erros e bit stuffing podem alterar os resultados. A taxa física de 250 kbit/s equivale a 31.250 B/s de bits na rede, não de dados úteis.

## Tráfego estimado a 250 kbit/s

| Ocupação | Quadros/s | Dados úteis (B/s) | SLCAN (B/s) | Com timestamp (B/s) |
|---:|---:|---:|---:|---:|
| 10% | 185 | 1.481 | 5.000 | 5.741 |
| 20% | 370 | 2.963 | 10.000 | 11.481 |
| 25% | 463 | 3.704 | 12.500 | 14.352 |
| 30% | 556 | 4.444 | 15.000 | 17.222 |
| 40% | 741 | 5.926 | 20.000 | 22.963 |
| 50% | 926 | 7.407 | 25.000 | 28.704 |
| 70% | 1.296 | 10.370 | 35.000 | 40.185 |
| 83% | 1.537 | 12.296 | 41.500 | 47.648 |
| 100% | 1.852 | 14.815 | 50.000 | 57.407 |

## Capacidade serial

| Baud | Capacidade (B/s) | Quadros/s sem timestamp | Com timestamp |
|---:|---:|---:|---:|
| 115200 | 11.520 | 426 | 371 |
| 230400 | 23.040 | 853 | 743 |
| 460800 | 46.080 | 1706 | 1486 |
| 921600 | 92.160 | 3413 | 2972 |
| 1500000 | 150.000 | 5555 | 4838 |
| 2000000 | 200.000 | 7407 | 6451 |
| 2500000 | 250.000 | 9259 | 8064 |
| 3000000 | 300.000 | 11111 | 9677 |

## Limites estimados a 921600 baud

| CAN | SLCAN a 100% (B/s) | Com timestamp (B/s) | Ocupação máxima sem/com timestamp |
|---|---:|---:|---:|
| 250 kbit/s | 50.000 | 57.407 | 100.0% / 100.0% |
| 500 kbit/s | 100.000 | 114.815 | 92.2% / 80.3% |
| 1000 kbit/s | 200.000 | 229.630 | 46.1% / 40.1% |

## Possíveis gargalos

- UART e conversor USB-serial: capacidade sustentada, compatibilidade com baud elevado e buffers.
- TWAI: fila RX, interrupções, processamento e perda de quadros durante rajadas.
- Firmware: conversão ASCII, timestamps, bloqueios na escrita serial e tarefas adicionais (por exemplo, display OLED).
- Computador: leitura serial, decodificação, gravação e visualização no Wireshark. Perdas de visualização não implicam necessariamente perdas na gravação.

## Possíveis melhorias

- Manter 921600 baud para redes de 250 kbit/s; testar taxas maiores após identificar o conversor USB-serial.
- Preservar SLCAN para compatibilidade e estudar um modo binário opcional. Um formato hipotético de 16 bytes por quadro reduziria a demanda em cerca de 48% frente a SLCAN com timestamp; a 1 Mbit/s e 100% de ocupação, seriam cerca de 118.519 B/s, antes de overhead adicional.
- Avaliar filas, escrita em blocos e tarefas independentes. Buffers absorvem rajadas, mas não resolvem saturação sustentada.

## Validação prática

Comparar quadros enviados por uma fonte de referência com quadros gravados, em diferentes bitrates, DLCs, ocupações e configurações de timestamp. Monitorar perdas TWAI, filas, vazão serial e perdas no computador. Testar também com tarefas adicionais habilitadas, se implementadas.

**Conclusão:** 921600 baud apresenta margem teórica para J1939 a 250 kbit/s no modelo adotado. A 500 kbit/s e 1 Mbit/s, SLCAN pode limitar a captura. Nenhum desses limites foi comprovado experimentalmente neste estudo.
