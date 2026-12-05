<div align="center">

# CanRead

### Monitoramento de redes CAN e análise de protocolos

[English](README.md) | **Português (Brasil)**

![Platform](https://img.shields.io/badge/Platform-ESP32-E7352C?style=for-the-badge&logo=espressif&logoColor=white)
![Protocol](https://img.shields.io/badge/Protocol-CAN%20%7C%20J1939-2563EB?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Wireshark](https://img.shields.io/badge/Wireshark-1679A7?style=for-the-badge&logo=wireshark&logoColor=white)
![License](https://img.shields.io/badge/License-GPLv3-blue?style=for-the-badge)

**Capture. Decodifique. Analise. Compreenda.**

[Visão geral](#visão-geral) · [Funcionalidades](#funcionalidades) · [Arquitetura](#arquitetura) · [Primeiros passos](#primeiros-passos) · [Licença](#licença)

</div>

---

## Visão geral

CanRead é uma plataforma de hardware e software embarcado desenvolvida para monitoramento passivo, aquisição e análise de comunicações em redes CAN compatíveis.

Baseado no controlador TWAI do ESP32 e no protocolo SLCAN (Lawicel), o projeto oferece uma interface de baixo custo entre redes CAN e ferramentas de análise como o Wireshark.

A plataforma permite inspecionar quadros CAN, identificadores, conteúdo dos dados e temporização das mensagens em tempo real, com suporte à análise SAE J1939 em ferramentas compatíveis.

## Funcionalidades

| Funcionalidade | Descrição |
|---|---|
| Aquisição CAN | Monitoramento passivo de tráfego Classical CAN |
| SAE J1939 | Análise de identificadores de 29 bits, PGNs, endereços de origem e dados das mensagens |
| Interface SLCAN | Comunicação serial pelo protocolo Lawicel |
| Monitoramento ao vivo | Inspeção do tráfego em tempo real pelo Wireshark |
| Gravação PCAPNG | Armazenamento de capturas para análise e comparação offline |
| Multiplataforma | Fluxos de trabalho para Linux e Windows |
| Diagnóstico do barramento | Monitoramento de erros de recepção, erros de barramento, estouro de filas e perda de quadros |
| Mensagens proprietárias | Investigação de PGNs específicos de fabricantes e comportamento dos dados |
| Correlação diagnóstica | Comparação do tráfego capturado com medições de ferramentas externas de diagnóstico |

## Arquitetura

```mermaid
flowchart LR
    A[Barramento CAN] --> B[SN65HVD230]
    B --> C[ESP32 / TWAI]
    C -->|USB Serial / SLCAN| D[Bridge Python]
    D --> E[Wireshark]
    D --> F[Captura PCAPNG]
```

O firmware opera em modo **listen-only**, sem transmitir mensagens CAN nem confirmar a recepção de quadros (ACK). A bridge no computador gerencia a comunicação serial, o processamento das capturas e os relatórios de diagnóstico.

## Hardware

| Componente | Especificação |
|---|---|
| Microcontrolador | ESP32 DevKit V1 |
| Transceptor CAN | SN65HVD230, 3,3 V |
| CAN TX | GPIO 21 |
| CAN RX | GPIO 22 |
| Taxa CAN padrão | 250 kbit/s |
| Taxa serial padrão | 921600 baud |
| Interface com o computador | USB serial |

O hardware atual é um protótipo de desenvolvimento. Isolamento, proteção contra transientes e condicionamento da alimentação adequados ao ambiente automotivo devem ser considerados antes de uma instalação permanente. Nunca conecte a tensão da bateria diretamente ao ESP32.

## Tecnologias utilizadas

- **Firmware:** C++ / Arduino / ESP32 TWAI
- **Ambiente de compilação:** PlatformIO
- **Bridge:** Python / pySerial
- **Integração Linux:** SocketCAN / can-utils / SLCAN
- **Integração Windows:** captura PCAPNG / named pipes / pywin32
- **Análise de tráfego:** Wireshark / TShark

## Primeiros passos

### Firmware

Com o PlatformIO instalado, conecte o ESP32 e execute no diretório do projeto:

~~~bash
pio run -e esp32dev
pio run -e esp32dev -t upload
~~~

### Linux

Instale Python, pySerial, can-utils e Wireshark pelo gerenciador de pacotes da sua distribuição.

~~~bash
python -m pip install -r requirements.txt
~~~

Inicie a bridge:

~~~bash
python tools/can_bridge.py
~~~

Em outro terminal, utilize o caminho PTY informado pela bridge:

~~~bash
sudo slcand -o -c -s5 -S 921600 /dev/pts/N
sudo ip link set can0 up
~~~

Substitua `/dev/pts/N` pelo caminho real. Selecione `can0` no Wireshark.

### Windows

Instale Python, Wireshark e o driver USB serial adequado à sua placa ESP32.

Instale as dependências:

~~~powershell
py -m pip install -r requirements.txt
~~~

Inicie a captura em tempo real com o Wireshark:

~~~powershell
py .\tools\can_bridge_windows.py --live
~~~

Selecione a porta COM correspondente quando solicitado.

Para capturar sem a interface ao vivo:

~~~powershell
py .\tools\can_bridge_windows.py
~~~

### Opções de captura no Windows

O modo `--live` abre o Wireshark e grava simultaneamente em `capturas/`. Sem essa opção, apenas o arquivo PCAPNG é gravado. Exemplo com velocidade CAN de 500 kbit/s:

~~~powershell
py .\tools\can_bridge_windows.py --live --bitrate 500
~~~

Velocidades disponíveis no script: 125, 250, 500 e 1000 kbit/s. Use `--help` para consultar as demais opções.

### Compatibilidade serial (115200 baud)

Grave o firmware alternativo:

~~~bash
pio run -e esp32dev_compat -t upload
~~~

No Windows:

~~~powershell
py .\tools\can_bridge_windows.py --live --baud 115200
~~~

No Linux:

~~~bash
python tools/can_bridge.py --baud 115200
~~~

Em outro terminal, substitua `N` pelo número PTY informado:

~~~bash
sudo slcand -o -c -s5 -S 115200 /dev/pts/N
sudo ip link set can0 up
~~~

## Análise J1939

O analisador permite investigar tráfego J1939 padronizado e proprietário, incluindo:

- Números de grupos de parâmetros (PGNs) e endereços de origem.
- Parâmetros operacionais padronizados, como rotação do motor (SPN 190).
- Mensagens do protocolo de transporte (TP.CM e TP.DT).
- Comportamento de mensagens periódicas e alterações nos dados.
- Comunicação entre unidades de controle eletrônico durante transições de estados operacionais.

Exemplo de filtro de exibição do Wireshark para mensagens com endereço de origem `0x3D`:

~~~text
(can.id & 0xFF) == 0x3D
~~~

As definições de dados proprietários exigem validação independente. Mensagens capturadas não devem ser consideradas mapeamentos de parâmetros confirmados sem evidências que os sustentem.

## Estado do projeto

![Status](https://img.shields.io/badge/Status-Active%20Development-blue)

O projeto está em desenvolvimento ativo. Os trabalhos atuais incluem melhorias na confiabilidade das capturas, relatórios de diagnóstico, análise de protocolos e documentação. A compatibilidade com redes e taxas de transmissão específicas exige validação. O hardware atual não suporta CAN FD.

**Validação da v0.1.0:** compilação, gravação e inicialização no Linux e no Windows confirmadas. Captura CAN real com o firmware revisado e validação de desempenho ainda pendentes. Timestamps do computador são aproximados; timestamps do firmware representam a serialização (ciclo de 60 segundos). Perdas na visualização ao vivo são independentes da gravação em disco. Consulte [hardware](docs/hardware.md) e [validação](docs/validation.md).

Veja também [Desempenho e possíveis gargalos](docs/performance/BOTTLENECKS.pt-BR.md).

## Contribuições

Relatos de erros, discussões técnicas, resultados de testes reproduzíveis e melhorias na documentação são bem-vindos por meio de GitHub Issues e Pull Requests.

Remova identificadores de veículos e outras informações sensíveis antes de compartilhar arquivos de captura.

## Licença

Este projeto é disponibilizado sob a **GNU General Public License v3.0 (GPLv3)**.

Consulte [LICENSE](LICENSE) para os termos completos. Dependências de terceiros permanecem sujeitas às suas respectivas licenças.

## Aviso de responsabilidade

Este é um projeto independente de engenharia e pesquisa em diagnóstico. Não possui vínculo, endosso ou patrocínio de fabricantes de veículos ou componentes.

O projeto é fornecido sem garantias. Utilize proteção elétrica adequada e procedimentos seguros de diagnóstico. Não se trata de um dispositivo certificado de diagnóstico automotivo ou de segurança crítica.

---

<div align="center">

**CanRead** · Sistemas embarcados · Redes CAN · Análise de protocolos

</div>
