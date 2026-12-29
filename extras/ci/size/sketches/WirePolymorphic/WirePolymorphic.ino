// Uses Wire through the ArduinoCore-api abstract interface.
#include <Wire.h>

HardwareI2C &i2c = Wire;

void setup() { i2c.begin(); i2c.setClock(400000); }
void loop() {
  i2c.beginTransmission(0x42);
  i2c.write(0x01);
  i2c.endTransmission(false);
  if (i2c.requestFrom(0x42, (size_t)2) == 2) { i2c.read(); i2c.read(); }
  delay(10);
}
