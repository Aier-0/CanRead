
#!/usr/bin/env python3

import argparse
import os
import pty
import select
import serial
import sys
import time
import tty

from serial.tools import list_ports

SERIAL_BAUD = 921600
DEBUG_PREFIX = b"@DBG,"
UPDATE_INTERVAL = 2.0


# ==========================================
# SELECAO DA PORTA SERIAL
# ==========================================

def select_serial_port():
    ports = sorted(
        list(list_ports.comports()),
        key=lambda p: p.device
    )

    if not ports:
        print("Nenhuma porta serial encontrada.")
        sys.exit(1)

    print("\n=== CanRead ===")
    print("\nInterfaces seriais disponíveis:\n")

    for index, port in enumerate(ports, 1):
        print(f"[{index}] {port.device}")
        print(f"    Descricao: {port.description}")
        print(f"    VID:PID: {port.vid}:{port.pid}")
        print()

    while True:
        choice = input("Selecione a porta serial: ").strip()

        if choice.isdigit():
            index = int(choice)

            if 1 <= index <= len(ports):
                return ports[index - 1].device

        print("Selecao invalida.")


# ==========================================
# MONITOR DE DIAGNOSTICO
# ==========================================

def show_diagnostics(frame, port, virtual_port):
    try:
        content = frame.decode("ascii")
        fields = content.split(",")[1:]

        values = {}

        for field in fields:
            if "=" in field:
                key, value = field.split("=", 1)
                values[key] = value

        state_names = {
            "-1": "DRIVER DESLIGADO",
            "0": "STOPPED",
            "1": "RUNNING",
            "2": "BUS-OFF",
            "3": "RECOVERING"
        }

        state = state_names.get(
            values.get("STATE", "-1"),
            "DESCONHECIDO"
        )

        print("\033[2J\033[H", end="")

        print("=" * 48)
        print("       CanRead - CAN DEBUG MONITOR")
        print("=" * 48)

        print(f"\nESP32:        {port}")
        print(f"SLCAN:        {virtual_port}")
        print(f"Atualizacao:  {UPDATE_INTERVAL:.0f} segundos")

        print("\n--- CONTROLADOR TWAI ---")
        print(f"Estado:       {state}")
        print(f"RX Frames:    {values.get('RX', '---')}")
        print(f"TX Errors:    {values.get('TXERR', '---')}")
        print(f"RX Errors:    {values.get('RXERR', '---')}")
        print(f"Bus Errors:   {values.get('BUSERR', '---')}")

        print("\n--- RECEPCAO CAN ---")
        print(f"Missed:       {values.get('MISSED', '---')}")
        print(f"Overrun:      {values.get('OVERRUN', '---')}")
        print(f"Pending:      {values.get('PENDING', '---')}")

        print("\n--- COMUNICACAO USB ---")
        print(f"Serial Drop:  {values.get('SERIALDROP', '---')}")
        print(f"Write Errors: {values.get('WRITEERR', '---')}")

        print("\n" + "=" * 48)
        print("Ctrl+C para encerrar")
        print("=" * 48)

        sys.stdout.flush()

    except (UnicodeDecodeError, ValueError) as error:
        print(f"Erro no diagnostico: {error}")


# ==========================================
# ENCAMINHAMENTO DOS DADOS
# ==========================================

def main():
    parser = argparse.ArgumentParser(description="CanRead Linux bridge")
    parser.add_argument("--port")
    parser.add_argument("--baud", type=int, default=SERIAL_BAUD)
    args = parser.parse_args()
    serial_port = args.port or select_serial_port()

    master, slave = pty.openpty()

    tty.setraw(slave)
    tty.setraw(master)
    os.set_blocking(master, False)

    virtual_port = os.ttyname(slave)

    try:
        esp = serial.Serial(
            port=serial_port,
            baudrate=args.baud,
            timeout=0,
            write_timeout=0,
            rtscts=False,
            dsrdtr=False
        )

    except serial.SerialException as error:
        print(f"Erro ao abrir {serial_port}: {error}")
        os.close(master)
        os.close(slave)
        return

    print("\nPonte serial iniciada.")
    print(f"ESP32: {serial_port}")
    print(f"Porta virtual: {virtual_port}")
    print("\nUse esta porta virtual no slcand.")
    print("Aguardando diagnosticos...\n")

    # Buffers independentes para cada direcao.
    serial_input = bytearray()
    to_slcand = bytearray()
    to_esp32 = bytearray()

    last_debug = time.monotonic()

    try:
        while True:

            readers = [esp.fileno(), master]
            writers = []

            if to_slcand:
                writers.append(master)

            if to_esp32:
                writers.append(esp.fileno())

            readable, writable, _ = select.select(
                readers,
                writers,
                [],
                0.1
            )

            # ESP32 -> PONTE
            if esp.fileno() in readable:
                data = os.read(esp.fileno(), 4096)

                if data:
                    serial_input.extend(data)

                    while b"\r" in serial_input or b"\a" in serial_input:
                        end = min(i for i in (serial_input.find(b"\r"), serial_input.find(b"\a")) if i >= 0)
                        frame, delimiter, remainder = serial_input[:end], serial_input[end:end+1], serial_input[end+1:]

                        serial_input = bytearray(remainder)

                        if frame.startswith(DEBUG_PREFIX):
                            show_diagnostics(
                                frame,
                                serial_port,
                                virtual_port
                            )
                            last_debug = time.monotonic()

                        else:
                            to_slcand.extend(frame + delimiter)

            # SLCAND -> ESP32
            if master in readable:
                try:
                    data = os.read(master, 4096)

                    if data:
                        to_esp32.extend(data)

                except OSError:
                    pass

            # PONTE -> SLCAND
            if master in writable and to_slcand:
                try:
                    written = os.write(master, to_slcand)

                    if written > 0:
                        del to_slcand[:written]

                except BlockingIOError:
                    pass

            # PONTE -> ESP32
            if esp.fileno() in writable and to_esp32:
                try:
                    written = os.write(
                        esp.fileno(),
                        to_esp32
                    )

                    if written > 0:
                        del to_esp32[:written]

                except BlockingIOError:
                    pass

            if max(len(to_slcand), len(to_esp32), len(serial_input)) > 1048576:
                raise RuntimeError("Bridge backlog exceeded 1 MiB; capture interrupted")

            # Aviso se o diagnostico parar.
            if time.monotonic() - last_debug > 6:
                print(
                    "\nAVISO: Sem diagnosticos do ESP32 "
                    "ha mais de 6 segundos.",
                    flush=True
                )
                last_debug = time.monotonic()

    except KeyboardInterrupt:
        print("\nEncerrando monitor CAN...")

    except (OSError, RuntimeError, serial.SerialException) as error:
        print(f"\nErro de comunicacao: {error}")
        raise SystemExit(1)

    finally:
        esp.close()
        os.close(master)
        os.close(slave)


if __name__ == "__main__":
    main()
