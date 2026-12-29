#include <SPI.h>
void setup() { SPI.begin(); pinMode(10, OUTPUT); }
void loop() {
  uint8_t buf[4] = {1, 2, 3, 4};
  SPI.beginTransaction(SPISettings(4000000, MSBFIRST, SPI_MODE0));
  digitalWrite(10, LOW);
  uint8_t r = SPI.transfer(0x55);
  uint16_t r16 = SPI.transfer16(0xAA55);
  SPI.transfer(buf, sizeof(buf));
  digitalWrite(10, HIGH);
  SPI.endTransaction();
  if (r + r16 + buf[0] == 0) delay(1);
}
