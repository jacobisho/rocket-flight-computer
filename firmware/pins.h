/* Pin map for the rocket flight computer board (ESP32-S3-WROOM-1, no octal PSRAM needed).
 * tools/check_pins.py compares every PIN_ define here with the netlist of the final board.
 * Not used on purpose: 0, 3, 45, 46 (strapping), 19 and 20 (USB),
 * 26 to 32 (module flash), 35 to 37 (octal PSRAM on some module versions).
 */
#ifndef PINS_H
#define PINS_H

/* SPI bus A: the three sensors. Use SPI mode 3, 5 MHz or less when talking to the ADXL375. */
#define PIN_SENS_SCK     47
#define PIN_SENS_MOSI    39
#define PIN_SENS_MISO    40
#define PIN_IMU_CS       41   /* ICM-42688-P, active low */
#define PIN_BARO_CS      42   /* BMP390, active low */
#define PIN_HIGHG_CS      2   /* ADXL375, active low */
#define PIN_IMU_INT       1   /* ICM-42688-P INT1 */

/* SPI bus B: log flash and radio. SPI mode 0. */
#define PIN_MEM_SCK      12
#define PIN_MEM_MOSI     11
#define PIN_MEM_MISO     13
#define PIN_FLASH_CS     10   /* W25Q128, active low */
#define PIN_LORA_CS      14   /* RFM95W, active low */
#define PIN_LORA_RST      9   /* RFM95W reset, active low */
#define PIN_LORA_DIO0    48   /* RFM95W TX done / RX done */

/* External u-blox GPS. Names are from the ESP32 side. */
#define PIN_GPS_TX       17   /* ESP32 out, GPS RX in */
#define PIN_GPS_RX       18   /* ESP32 in, GPS TX out */
#define PIN_GPS_PPS      16

/* Parachute deployment. HIGH turns the MOSFET on and fires the channel if the arming switch is closed. */
#define PIN_FIRE_DROGUE  21
#define PIN_FIRE_MAIN    38

/* Longest time to hold a FIRE pin high. An igniter can short after it burns, and then about 27 A flows
 * from a full battery. 100 ms keeps the copper and MOSFET cool. An e-match needs only a few ms. */
#define PYRO_PULSE_MAX_MS 100

/* Analog inputs, all on ADC1 so they work with the radio on. */
#define PIN_VBAT_SENSE    4
#define PIN_ARM_SENSE     5   /* battery voltage after the arming switch, 0 V when safe */
#define PIN_CONT_DROGUE   6   /* near battery voltage if the igniter is connected and armed, 0 V if open */
#define PIN_CONT_MAIN     7

/* User feedback */
#define PIN_BUZZER       15   /* PWM, about 4 kHz */
#define PIN_LED           8   /* HIGH = on */

/* All four analog inputs use the same 100k over 33k divider: V_real = V_pin * ratio. */
#define ADC_DIVIDER_TOP_OHMS     100000
#define ADC_DIVIDER_BOTTOM_OHMS   33000
#define ADC_DIVIDER_RATIO        (133.0f / 33.0f)

#endif
