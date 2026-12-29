volatile unsigned long count = 0;
void onEdge() { count++; }
void setup() {
  pinMode(2, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(2), onEdge, CHANGE);
}
void loop() {
  noInterrupts();
  unsigned long c = count;
  interrupts();
  if (c > 100) detachInterrupt(digitalPinToInterrupt(2));
}
