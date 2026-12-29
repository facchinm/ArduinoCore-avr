// Compatibility header: the USB API is now split between ArduinoCore-api
// (api/USBAPI.h) and the core (USBCore.h, CDC.h).
// Kept so that existing libraries doing #include "USBAPI.h" still build.
#pragma once
#include "Arduino.h"
#include "api/USBAPI.h"
#include "USBCore.h"
#include "CDC.h"
