#include <Wire.h>
void setup() { Wire.begin(); Wire.setClock(400000); Serial.begin(9600); }
void loop() {
  Wire.beginTransmission(0x42);
  Wire.write((uint8_t)0x01);
  Wire.write("abc");
  uint8_t err = Wire.endTransmission();
  Wire.requestFrom(0x42, 4);
  while (Wire.available()) Serial.write(Wire.read());
  Serial.println(err);
  delay(100);
}
