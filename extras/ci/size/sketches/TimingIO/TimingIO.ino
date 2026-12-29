// Exercises tone, pulseIn, shiftOut/shiftIn, micros, random, map.
void setup() {
  pinMode(4, OUTPUT); pinMode(5, OUTPUT); pinMode(6, INPUT);
  randomSeed(analogRead(A1));
}
void loop() {
  tone(8, 440, 100);
  unsigned long w = pulseIn(6, HIGH, 10000);
  unsigned long w2 = pulseInLong(6, LOW, 10000);
  shiftOut(4, 5, MSBFIRST, (uint8_t)w);
  uint8_t in = shiftIn(6, 5, LSBFIRST);
  long r = random(10, 20);
  delayMicroseconds(map(r + in + w2, 0, 1000, 0, 100));
  if (micros() & 1) noTone(8);
}
