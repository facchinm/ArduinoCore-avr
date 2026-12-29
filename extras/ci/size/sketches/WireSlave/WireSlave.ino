#include <Wire.h>
volatile uint8_t last;
void onRx(int n) { while (Wire.available()) last = Wire.read(); (void)n; }
void onReq() { Wire.write((uint8_t)last); }
void setup() { Wire.begin(0x42); Wire.onReceive(onRx); Wire.onRequest(onReq); }
void loop() {}
