// Uses SPI through the ArduinoCore-api abstract interface, the way many
// third party libraries do (e.g. "SPIClass *theSPI = &SPI").
#include <SPI.h>

struct Device {
  SPIClass *spi;
  explicit Device(SPIClass *s = &SPI) : spi(s) {}
  uint8_t xfer(uint8_t v) {
    spi->beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE1));
    uint8_t r = spi->transfer(v);
    spi->endTransaction();
    return r;
  }
};

Device dev;
HardwareSPI &bus = SPI;

void setup() { bus.begin(); }
void loop() { if (dev.xfer(0x42) == 0) delay(1); }
