# Port plan: Waveshare ESP32-S3-Touch-LCD-7B

Status: board ordered (2026-12-13), not yet on the bench. This note is the starting point for the port.

## Board facts (from the Waveshare wiki, to be checked against the schematic)

- ESP32-S3-WROOM-1-N16R8: 16 MB flash, 8 MB octal PSRAM.
- 7" IPS, **1024×600**, 16-bit RGB parallel (wiki pin table):
  - G3 GPIO0, R3 GPIO1, R4 GPIO2, VSYNC GPIO3, DE GPIO5, PCLK GPIO7
  - B7 GPIO10, B3 GPIO14, B6 GPIO17, B5 GPIO18, G7 GPIO21, B4 GPIO38
  - G2 GPIO39, R7 GPIO40, R6 GPIO41, R5 GPIO42, G4 GPIO45, HSYNC GPIO46
  - G6 GPIO47, G5 GPIO48
- Touch: GT911, I2C SDA GPIO8 / SCL GPIO9, IRQ GPIO4, reset via expander EXIO1. Address probably 0x5D.
- I/O expander at I2C 0x24, used through Waveshare's `IO_EXTENSION_*` API. The chip is **not named** on the wiki: it may not be the CH422G of the 4.3" board. Check the schematic before reusing `wp_board`'s CH422G code.
  - EXIO1 TP_RST, EXIO2 DISP (backlight enable), EXIO4 SD_CS, EXIO5 USB_SEL/CAN_SEL, EXIO6 LCD_VDD_EN.
  - **EXIO5 must stay low (USB mode)**, as on the 4.3" (REQ-HW-4). High routes GPIO19/20 to CAN and the native USB port disappears.
- Backlight: the wiki says brightness is adjustable. How it is driven is not stated (expander PWM or a boost chip?). If it can be dimmed, add a night dim level.
- Two USB-C ports: native USB (GPIO19/20, flashing) and a USB-UART bridge (probably CH343) for the console.
- Power: 5 V on USB-C, about 350 mA. There is an optional 3.7 V LiPo connector (charger CS8501).

## Work

1. Back up the factory firmware (16 MB) before the first flash.
2. Add a new `WP_BOARD` (`waveshare7b`) with `boards/waveshare7b.defaults`, `board_*.c` (RGB panel timing from the Waveshare demo, expander, GT911) and a 16 MB partition table. Keep the 4.3" settings that made the RGB panel stable: code in flash, QIO, 32 KB icache, 64 B cache lines, bounce buffers, small LVGL buffers (see FSD REQ-HW-*).
3. Layout for 1024×600 in `main/ui_layout.h`: probably 5×2 tiles (about 196×200) or 4×2 larger tiles. Check `span=2` select tiles (wallbox modes) and the compact layout.
4. Backlight dimming, if the hardware allows it.
5. Verify the touch mapping over the whole screen (`touchtest`), the screens (`GET /api/screen?tab=n`) and OTA.
6. Copy the settings of the current panel (NVS image) and swap it in.
7. New wall case (`hardware/`), after measuring the board.
