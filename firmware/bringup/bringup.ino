// First power-up sketch for the flight computer board.
// Reads the ID register of every SPI part, the battery voltage, and the arming and igniter sense lines.
// It never drives a FIRE pin high. Both are held low before anything else runs.
// Use it with nothing connected to J2, J3 and J4.

#include <SPI.h>
#include "pins.h"

SPIClass sens(FSPI);
SPIClass mem(HSPI);

const SPISettings SENSOR_BUS(1000000, MSBFIRST, SPI_MODE3);
const SPISettings MEMORY_BUS(1000000, MSBFIRST, SPI_MODE0);

const int CHIP_SELECTS[] = {PIN_IMU_CS, PIN_BARO_CS, PIN_HIGHG_CS, PIN_FLASH_CS, PIN_LORA_CS};

uint8_t readReg(SPIClass &bus, const SPISettings &cfg, int cs, uint8_t cmd, int dummyBytes) {
  bus.beginTransaction(cfg);
  digitalWrite(cs, LOW);
  bus.transfer(cmd);
  for (int i = 0; i < dummyBytes; i++) bus.transfer(0);
  uint8_t v = bus.transfer(0);
  digitalWrite(cs, HIGH);
  bus.endTransaction();
  return v;
}

uint32_t flashId() {
  mem.beginTransaction(MEMORY_BUS);
  digitalWrite(PIN_FLASH_CS, LOW);
  mem.transfer(0x9F);
  uint32_t id = 0;
  for (int i = 0; i < 3; i++) id = (id << 8) | mem.transfer(0);
  digitalWrite(PIN_FLASH_CS, HIGH);
  mem.endTransaction();
  return id;
}

float dividerVolts(int pin) {
  uint32_t mv = 0;
  for (int i = 0; i < 16; i++) mv += analogReadMilliVolts(pin);
  return mv / 16.0f / 1000.0f * ADC_DIVIDER_RATIO;
}

void report(const char *name, uint32_t got, uint32_t want) {
  Serial.printf("%-12s read 0x%06lX, expected 0x%06lX  %s\n", name, (unsigned long)got, (unsigned long)want,
                got == want ? "OK" : "WRONG");
}

void setup() {
  digitalWrite(PIN_FIRE_DROGUE, LOW);
  digitalWrite(PIN_FIRE_MAIN, LOW);
  pinMode(PIN_FIRE_DROGUE, OUTPUT);
  pinMode(PIN_FIRE_MAIN, OUTPUT);

  for (int cs : CHIP_SELECTS) {
    digitalWrite(cs, HIGH);
    pinMode(cs, OUTPUT);
  }
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_BUZZER, LOW);

  pinMode(PIN_LORA_RST, OUTPUT);
  digitalWrite(PIN_LORA_RST, LOW);
  delay(10);
  digitalWrite(PIN_LORA_RST, HIGH);
  delay(10);

  sens.begin(PIN_SENS_SCK, PIN_SENS_MISO, PIN_SENS_MOSI);
  mem.begin(PIN_MEM_SCK, PIN_MEM_MISO, PIN_MEM_MOSI);
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);

  Serial.begin(115200);
  delay(1500);
  tone(PIN_BUZZER, 4000, 100);
}

void loop() {
  digitalWrite(PIN_LED, HIGH);
  Serial.println();
  // The BMP390 starts in I2C mode and switches to SPI on its first chip select edge, so read it twice.
  readReg(sens, SENSOR_BUS, PIN_BARO_CS, 0x80, 1);
  report("ICM-42688-P", readReg(sens, SENSOR_BUS, PIN_IMU_CS, 0x80 | 0x75, 0), 0x47);
  report("BMP390", readReg(sens, SENSOR_BUS, PIN_BARO_CS, 0x80 | 0x00, 1), 0x60);
  report("ADXL375", readReg(sens, SENSOR_BUS, PIN_HIGHG_CS, 0x80 | 0x00, 0), 0xE5);
  report("W25Q128", flashId(), 0xEF4018);
  report("RFM95W", readReg(mem, MEMORY_BUS, PIN_LORA_CS, 0x42, 0), 0x12);

  Serial.printf("battery        %.2f V\n", dividerVolts(PIN_VBAT_SENSE));
  Serial.printf("after arming   %.2f V  (%s)\n", dividerVolts(PIN_ARM_SENSE),
                dividerVolts(PIN_ARM_SENSE) > 3.0f ? "ARMED" : "safe");
  Serial.printf("drogue sense   %.2f V\n", dividerVolts(PIN_CONT_DROGUE));
  Serial.printf("main sense     %.2f V\n", dividerVolts(PIN_CONT_MAIN));
  digitalWrite(PIN_LED, LOW);
  delay(2000);
}
