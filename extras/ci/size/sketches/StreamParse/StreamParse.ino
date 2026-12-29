// Exercises Stream: timed reads and parsing.
void setup() { Serial.begin(115200); Serial.setTimeout(100); }
void loop() {
  if (Serial.available()) {
    long n = Serial.parseInt();
    float f = Serial.parseFloat();
    char buf[16];
    size_t len = Serial.readBytesUntil('\n', buf, sizeof(buf));
    bool found = Serial.find((char*)"ok");
    String s = Serial.readStringUntil('\n');
    Serial.print(n); Serial.print(' '); Serial.print(f);
    Serial.print(' '); Serial.print(len); Serial.print(' ');
    Serial.print(found); Serial.println(s);
  }
}
