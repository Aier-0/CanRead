
#include <Arduino.h>
#include "driver/twai.h"

// ========================================
// CanRead - Classical CAN Analyzer
// ESP32 + SN65HVD230
// SOMENTE LEITURA
// ========================================

// ========================================
// CONFIGURACAO SERIAL
// ========================================

#ifndef CANREAD_BAUD
#define CANREAD_BAUD 921600
#endif
const int serialBaud = CANREAD_BAUD;

// ========================================
// CONFIGURACAO DOS PINOS
// ========================================

#define CAN_TX GPIO_NUM_21
#define CAN_RX GPIO_NUM_22

// ========================================
// VARIAVEIS DE CONTROLE
// ========================================

bool driverInstalled = false;
bool channelOpen = false;
bool timestampsEnable = false;

// Velocidade padrao: 250 kbit/s
uint8_t speedCode = 5;

// ========================================
// CONTADORES DE DIAGNOSTICO
// ========================================

// Quadros retirados da fila TWAI
uint32_t receivedFrames = 0;

// Quadros descartados por falta de
// espaco na serial
uint32_t serialDropped = 0;

// Escritas seriais incompletas
uint32_t serialWriteErrors = 0;

// Perdas registradas pelo driver TWAI
uint32_t canMissed = 0;

// Eventos de overrun do controlador
uint32_t canOverrun = 0;

// Mensagens aguardando na fila RX
uint32_t canPending = 0;

// Maior ocupacao observada
uint32_t canMaxPending = 0;

// Controle de tempo do monitoramento
uint32_t lastStatusCheck = 0;

// ========================================
// BUFFER DE COMANDOS SLCAN
// ========================================

char commandBuffer[40];

uint8_t commandLength = 0;

bool commandOverflow = false;

/// ========================================
// DECLARACOES ANTECIPADAS
// ========================================

void updateCANStatus();
void sendDiagnostics();

// ========================================
// FUNCAO DE CONFIRMACAO SLCAN
// ========================================

void sendACK() {

    Serial.write('\r');

}

// ========================================
// FUNCAO DE ERRO SLCAN
// ========================================

void sendNACK() {

    Serial.write('\a');

}

// ========================================
// CONFIGURACAO DA VELOCIDADE CAN
// ========================================

twai_timing_config_t getTiming(uint8_t code) {

    switch (code) {

        case 4:
            return TWAI_TIMING_CONFIG_125KBITS();

        case 5:
            return TWAI_TIMING_CONFIG_250KBITS();

        case 6:
            return TWAI_TIMING_CONFIG_500KBITS();

        case 8:
            return TWAI_TIMING_CONFIG_1MBITS();

        default:
            return TWAI_TIMING_CONFIG_250KBITS();

    }
}

void updateCANStatus() {

    if (!driverInstalled) {
        return;
    }

    twai_status_info_t status;

    esp_err_t result =
        twai_get_status_info(&status);

    if (result != ESP_OK) {
        return;
    }

    canMissed = status.rx_missed_count;
    canOverrun = status.rx_overrun_count;
    canPending = status.msgs_to_rx;

    if (canPending > canMaxPending) {
        canMaxPending = canPending;
    }
}


// ========================================
// FUNCAO DE ABERTURA CAN
// ========================================

bool openCAN() {

    // Evitar instalar o driver novamente
    if (channelOpen || driverInstalled) {
        return false;
    }

    // Configuracao geral
    twai_general_config_t general =
        TWAI_GENERAL_CONFIG_DEFAULT(
            CAN_TX,
            CAN_RX,
            TWAI_MODE_LISTEN_ONLY
        );

    // Tamanho da fila de recepcao
    general.rx_queue_len = 256;

    // Nenhuma fila de transmissao
    general.tx_queue_len = 0;

    // Configuracao de velocidade
    twai_timing_config_t timing =
        getTiming(speedCode);

    // Aceitar todos os identificadores CAN
    twai_filter_config_t filter =
        TWAI_FILTER_CONFIG_ACCEPT_ALL();

    // Instalar o driver TWAI
    esp_err_t result = twai_driver_install(
        &general,
        &timing,
        &filter
    );

    // Verificar falha na instalacao
    if (result != ESP_OK) {
        return false;
    }

    // Driver instalado com sucesso
    driverInstalled = true;

    // Iniciar controlador CAN
    result = twai_start();

    // Verificar falha na inicializacao
    if (result != ESP_OK) {

        // Tentar desinstalar o driver
        esp_err_t cleanupResult =
            twai_driver_uninstall();

        // Atualizar o estado somente se
        // a desinstalacao funcionou
        if (cleanupResult == ESP_OK) {
            driverInstalled = false;
        }

        return false;
    }

    // Canal iniciado com sucesso
    channelOpen = true;

    // Reiniciar contadores da sessao
    receivedFrames = 0;
    serialDropped = 0;
    serialWriteErrors = 0;

    canMissed = 0;
    canOverrun = 0;
    canPending = 0;
    canMaxPending = 0;

    lastStatusCheck = millis();

    return true;
}

// ========================================
// FUNCAO DE FECHAMENTO CAN
// ========================================

bool closeCAN() {

    // Verificar se o driver ja esta desinstalado
    if (!driverInstalled) {

        channelOpen = false;

        return true;
    }

    // Captura Estatisticas
    updateCANStatus();

    // Parar controlador se estiver iniciado
    if (channelOpen) {

        esp_err_t result = twai_stop();

        if (result != ESP_OK) {
            return false;
        }

        channelOpen = false;
    }

    // Desinstalar driver TWAI
    esp_err_t result = twai_driver_uninstall();

    if (result != ESP_OK) {
        return false;
    }

    // Atualizar variaveis de controle
    driverInstalled = false;
    channelOpen = false;

    return true;
}

// Interpretação de Comandos
void processCommand() {

    // Comando O - Abrir CAN
    if (commandLength == 1 &&
        commandBuffer[0] == 'O') {
        
        if (openCAN()) {
            sendACK();
        } else {
            sendNACK();
        }
    }

    // Comando C - Fechar CAN
    else if (commandLength == 1 &&
             commandBuffer[0] == 'C') {

        if (closeCAN()) {
            sendACK();
        } else {
            sendNACK();
        }
    }

    // Comando S - Velocidade CAN   
    else if (commandLength == 2 &&
             commandBuffer[0] == 'S') {

        // Nao permitir Alteração com Driver Instalado
        if (channelOpen || driverInstalled) {
    
            sendNACK();
            return;
    
        }

        // Converter em Numerico
        uint8_t requestSpeed = commandBuffer[1] - '0';
    
        // Validar Velocidades
        if (requestSpeed == 4 || requestSpeed == 5 || requestSpeed == 6 || requestSpeed == 8) {
            
            // Att Velocidade
            speedCode = requestSpeed;
        
            sendACK();
        
        } else {
        
            // Velocidade Invalida
            sendNACK();
        
        }
    }

    // Comando Z - Timestamps
    else if (commandLength == 2 && commandBuffer[0] == 'Z') {
    
        // Z0 - Desativa Timestamps
        if (commandBuffer[1] == '0'){
        
            timestampsEnable = false;
            sendACK();
        
        }
        // Z1 - Ativa Timestamps
        else if (commandBuffer[1] == '1') {
        
            timestampsEnable = true;
            sendACK();
        
        }

        else {
        
            sendNACK();
        
        }
    }

    // D - Consultar Diagnosticos
    else if (commandLength == 1 && commandBuffer[0] == 'D'){
        sendDiagnostics();
    }
    
    else {
    
        sendNACK();
    
    }
}

// ========================================
// RECEPCAO DE COMANDOS PELA USB
// ========================================

void readSerialCommands() {

    // Enquanto houver bytes disponiveis
    while (Serial.available() > 0) {

        // Ler um caractere recebido
        char received = (char)Serial.read();

        // Verificar final do comando SLCAN
        if (received == '\r') {
            
            // Rejeita buffoverflow
            if (commandOverflow) {
            
                sendNACK();
            
            } else {

                // Finaliza String
                commandBuffer[commandLength] = '\0';

                // Interpreta Comando
                processCommand();

            }
    
        // Reiniciar Buffer
        commandLength = 0;
        commandOverflow = false;
   
        } else {
    
            // Armazena somente se nao tem Overflow
            if (!commandOverflow) {
        
                if (commandLength < sizeof(commandBuffer) - 1) {
            
                    commandBuffer[commandLength] = received;
                    commandLength++;
            
                } else {
            
                    commandOverflow = true;
            
                }
        
            }
        }
    
    }
}

//=========================================
// CONVERSÃO DE DIGITO PARA HEXADECIMAL
//=========================================

char hexDigit(uint8_t value) {

    if (value < 10) {
    
        return '0' + value;
    
    } else {
    
        return 'A' + (value - 10);
    
    }

}

// ========================================
// ADICIONAR BYTE AO BUFFER
// ========================================

void appendHexByte(
    char *buffer,
    size_t &position,
    uint8_t value
) {

    buffer[position++] =
        hexDigit(value >> 4);

    buffer[position++] =
        hexDigit(value & 0x0F);
}

// ========================================
// ADICIONAR IDENTIFICADOR AO BUFFER
// ========================================

void appendHexID(
    char *buffer,
    size_t &position,
    uint32_t identifier
) {

    appendHexByte(
        buffer,
        position,
        (identifier >> 24) & 0xFF
    );

    appendHexByte(
        buffer,
        position,
        (identifier >> 16) & 0xFF
    );

    appendHexByte(
        buffer,
        position,
        (identifier >> 8) & 0xFF
    );

    appendHexByte(
        buffer,
        position,
        identifier & 0xFF
    );
}

// ========================================
// CONSTRUIR QUADRO SLCAN
// ========================================

size_t buildSLCANFrame(
    const twai_message_t &message,
    char *buffer,
    size_t capacity
) {


    // Validar DLC
    if (message.data_length_code > 8) {
        return 0;
    }

    // Tamanho necessario:
    // 11 bits = 6 + dados
    // 29 bits = 11 + dados
    size_t required =
        (message.extd ? 11 : 6)
        + (message.rtr ? 0 : message.data_length_code * 2);

    // Adicionar espaco para timestamp
    if (timestampsEnable) {
        required += 4;
    }

    // Verificar capacidade do buffer
    if (capacity < required) {
        return 0;
    }

    size_t position = 0;

    // ========================================
    // IDENTIFICADOR CAN
    // ========================================

    if (message.extd) {

        // CAN estendido - 29 bits
        buffer[position++] = message.rtr ? 'R' : 'T';

        appendHexID(
            buffer,
            position,
            message.identifier
        );

    } else {

        // CAN padrao - 11 bits
        buffer[position++] = message.rtr ? 'r' : 't';

        buffer[position++] =
            hexDigit(
                (message.identifier >> 8) & 0x0F
            );

        appendHexByte(
            buffer,
            position,
            message.identifier & 0xFF
        );
    }

    // ========================================
    // DLC
    // ========================================

    buffer[position++] =
        hexDigit(message.data_length_code);

    // ========================================
    // DADOS CAN
    // ========================================

    for (uint8_t i = 0;
         !message.rtr && i < message.data_length_code;
         i++) {

        appendHexByte(
            buffer,
            position,
            message.data[i]
        );
    }

    // ========================================
    // TIMESTAMP OPCIONAL
    // ========================================

    if (timestampsEnable) {

        uint16_t timestamp =
            (uint16_t)(millis() % 60000UL);

        appendHexByte(
            buffer,
            position,
            timestamp >> 8
        );

        appendHexByte(
            buffer,
            position,
            timestamp & 0xFF
        );
    }

    // Final do quadro SLCAN
    buffer[position++] = '\r';

    return position;
}


// ========================================
// ENVIAR QUADRO SLCAN
// ========================================

void sendSLCANFrame(
    const twai_message_t &message
) {

    char frameBuffer[40];

    // Construir mensagem
    size_t length = buildSLCANFrame(
        message,
        frameBuffer,
        sizeof(frameBuffer)
    );

    if (length == 0) {
        serialDropped++;
        return;
    }

    // Verificar espaco serial
    int available =
        Serial.availableForWrite();

    if (available < (int)length) {

        serialDropped++;
        return;
    }

    // Enviar quadro completo
    size_t written = Serial.write(
        (const uint8_t *)frameBuffer,
        length
    );

    // Detectar escrita incompleta
    if (written != length) {
        serialWriteErrors++;
    }
}

// ========================================
// RECEBER MENSAGENS CAN
// ========================================

void readCAN() {

    if (!channelOpen) {
        return;
    }

    twai_message_t message;
    uint8_t processed = 0;

    // Processar ate 32 quadros por ciclo
    while (processed < 32) {

        esp_err_t result =
            twai_receive(&message, 0);

        if (result != ESP_OK) {
            break;
        }

        receivedFrames++;

        sendSLCANFrame(message);

        processed++;
    }
}

// ========================================
// MONITORAR ESTADO DO TWAI
// ========================================

void monitorCANStatus() {

    if (!driverInstalled) {
        return;
    }

    uint32_t now = millis();

    if (now - lastStatusCheck < 1000) {
        return;
    }

    lastStatusCheck = now;

    updateCANStatus();
}


void sendDiagnostics() {

    // Somente com o canal fechado
    if (channelOpen || driverInstalled) {
        sendNACK();
        return;
    }

    char buffer[180];

    int length = snprintf(
        buffer,
        sizeof(buffer),
        "RX=%lu,MISSED=%lu,OVERRUN=%lu,"
        "PENDING=%lu,MAXPENDING=%lu,"
        "SERIALDROP=%lu,WRITEERR=%lu\r",
        (unsigned long)receivedFrames,
        (unsigned long)canMissed,
        (unsigned long)canOverrun,
        (unsigned long)canPending,
        (unsigned long)canMaxPending,
        (unsigned long)serialDropped,
        (unsigned long)serialWriteErrors
    );

    // Verificar erro de formatacao
    if (length < 0) {
        sendNACK();
        return;
    }

    // Verificar se coube no buffer
    if ((size_t)length >= sizeof(buffer)) {
        sendNACK();
        return;
    }

    // Transmitir resultado
    Serial.write(
        (const uint8_t *)buffer,
        (size_t)length
    );
}


void sendLiveDiagnostics() {

    static uint32_t lastUpdate = 0;

    if (millis() - lastUpdate < 2000) {
        return;
    }

    lastUpdate = millis();

    uint32_t txErr = 0;
    uint32_t rxErr = 0;
    uint32_t busErr = 0;
    int state = -1;

    if (driverInstalled) {

        twai_status_info_t status;

        if (twai_get_status_info(&status) == ESP_OK) {

            txErr = status.tx_error_counter;
            rxErr = status.rx_error_counter;
            busErr = status.bus_error_count;
            state = (int)status.state;

            canMissed = status.rx_missed_count;
            canOverrun = status.rx_overrun_count;
            canPending = status.msgs_to_rx;

            if (canPending > canMaxPending) {
                canMaxPending = canPending;
            }
        }
    }

    char buffer[240];

    int length = snprintf(
        buffer,
        sizeof(buffer),
        "@DBG,STATE=%d,RX=%lu,TXERR=%lu,"
        "RXERR=%lu,BUSERR=%lu,MISSED=%lu,"
        "OVERRUN=%lu,PENDING=%lu,"
        "SERIALDROP=%lu,WRITEERR=%lu\r",
        state,
        (unsigned long)receivedFrames,
        (unsigned long)txErr,
        (unsigned long)rxErr,
        (unsigned long)busErr,
        (unsigned long)canMissed,
        (unsigned long)canOverrun,
        (unsigned long)canPending,
        (unsigned long)serialDropped,
        (unsigned long)serialWriteErrors
    );

    if (length <= 0 || (size_t)length >= sizeof(buffer)) {
        return;
    }

    // Evitar bloquear a recepcao CAN se a serial estiver cheia.
    if (Serial.availableForWrite() >= length) {
        Serial.write((const uint8_t *)buffer, (size_t)length);
    }
}


// ========================================
// SETUP
// ========================================

void setup() {

    Serial.setTxBufferSize(4096);
    Serial.begin(serialBaud);

}

// ========================================
// LOOP PRINCIPAL
// ========================================

void loop() {

    readSerialCommands();

    readCAN();

    monitorCANStatus();

    sendLiveDiagnostics();
}
