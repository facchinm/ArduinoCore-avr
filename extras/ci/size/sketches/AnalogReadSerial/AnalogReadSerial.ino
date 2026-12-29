void setup() { Serial.begin(9600); }
void loop() {
  int v = analogRead(A0);
  analogWrite(3, v / 4);
  Serial.println(v);
  delay(1);
}
