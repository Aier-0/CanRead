
#include <Arduino.h>
#include "driver/twai.h"

#define CAN_TX GPIO_NUM_21
#define CAN_RX GPIO_NUM_22

void setup() {
    Serial.begin(115200);
    delay(1500);

    Serial.println("\n=== TESTE CAN ESP32 ===");

    twai_general_config_t general =
        TWAI_GENERAL_CONFIG_DEFAULT(
            CAN_TX,
            CAN_RX,
            TWAI_MODE_NO_ACK
        );

    general.rx_queue_len = 20;
    general.tx_queue_len = 5;

    twai_timing_config_t timing =
        TWAI_TIMING_CONFIG_250KBITS();

    twai_filter_config_t filter =
        TWAI_FILTER_CONFIG_ACCEPT_ALL();

    esp_err_t result =
        twai_driver_install(&general, &timing, &filter);

    if (result != ESP_OK) {
        Serial.printf("Erro instalando TWAI: %d\n", result);
        return;
    }

    result = twai_start();

    if (result != ESP_OK) {
        Serial.printf("Erro iniciando TWAI: %d\n", result);
        return;
    }

    Serial.println("TWAI iniciado!");
}

void loop() {
    twai_message_t msg = {};

    msg.identifier = 0x123;
    msg.extd = 0;
    msg.rtr = 0;
    msg.self = 1;
    msg.data_length_code = 8;

    for (int i = 0; i < 8; i++) {
        msg.data[i] = i + 1;
    }

    esp_err_t tx = twai_transmit(
        &msg,
        pdMS_TO_TICKS(1000)
    );

    if (tx == ESP_OK) {
        Serial.println("TX: quadro enviado ao TWAI");
    } else {
        Serial.printf("TX ERRO: %d\n", tx);
    }

    twai_message_t received = {};

    esp_err_t rx = twai_receive(
        &received,
        pdMS_TO_TICKS(1000)
    );

    if (rx == ESP_OK) {
        Serial.printf(
            "RX OK! ID=0x%03lX DLC=%d DATA=",
            (unsigned long)received.identifier,
            received.data_length_code
        );

        for (int i = 0; i < received.data_length_code; i++) {
            Serial.printf("%02X ", received.data[i]);
        }

        Serial.println();
    } else {
        Serial.printf("RX ERRO: %d\n", rx);
    }

    twai_status_info_t status;

    if (twai_get_status_info(&status) == ESP_OK) {
        Serial.printf(
            "STATE=%d TXERR=%lu RXERR=%lu BUSERR=%lu\n\n",
            (int)status.state,
            (unsigned long)status.tx_error_counter,
            (unsigned long)status.rx_error_counter,
            (unsigned long)status.bus_error_count
        );
    }

    delay(2000);
}
