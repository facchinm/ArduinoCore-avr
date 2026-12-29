// Exercises Print: all integer overloads, bases, floats, F() strings.
// Values are volatile so the compiler cannot constant fold the printing.
volatile double pi = 3.14159;
volatile float neg = -2.5f;

void setup() {
  Serial.begin(115200);
  Serial.print(F("flash string "));
  Serial.println((char)'c');
  Serial.println((unsigned char)200, HEX);
  Serial.println((int)-12345);
  Serial.println((unsigned int)54321u, OCT);
  Serial.println((long)-123456789L);
  Serial.println((unsigned long)3000000000UL, BIN);
  Serial.println(pi, 4);
  Serial.println(neg);
  Serial.write((const uint8_t*)"raw\n", 4);
  Serial.flush();
}
void loop() {}
