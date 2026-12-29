// Exercises String: construction, concatenation, search, conversion.
void setup() {
  Serial.begin(115200);
  String a = "Hello";
  String b(42);
  String c(3.5f, 2);
  String d = a + ", " + b + " " + c;
  d.toUpperCase();
  d.replace("L", "l");
  int i = d.indexOf(',');
  String e = d.substring(0, i);
  e.trim();
  Serial.println(d);
  Serial.println(e.length());
  Serial.println(String("123").toInt() + String("1.5").toFloat());
  Serial.println(e.equalsIgnoreCase("hello") ? "eq" : "ne");
  d.reserve(64);
  d += millis();
  Serial.println(d.c_str());
}
void loop() {}
