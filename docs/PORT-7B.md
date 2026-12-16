# Port plan: Waveshare ESP32-S3-Touch-LCD-7B

Status: board on the bench since 2026-12-16. Factory firmware backed up and verified. Facts below are now confirmed from the board, the schematic net names and the ESPHome driver.

## Confirmed on the bench (2026-12-16)

- Chip: ESP32-S3 (QFN56) rev v0.2, 16 MB quad flash (manufacturer 0x46, device 0x4018), 8 MB embedded octal PSRAM, MAC 28:84:85:af:bf:24.
- Factory firmware: Waveshare demo, ESP-IDF v5.4-dev, one 8 MB `factory` app (nvs 0x9000, phy_init 0xF000, factory 0x10000). Backup: `oh-wallpanel-backup/7b-factory-16MB.bin`, sha256 75b82508868ea36c818f31d0884d4a06e9383c61cfe4bd91eaa0d128891b0ae0, verified against the chip. Restore: `esptool write-flash 0 7b-factory-16MB.bin`.
- **Console/flashing over the "UART" USB-C (CH343, 1a86:55d3) only works with the board's UART selector switch on `UART1`.** On `UART2` the port is silent (no ROM output, no auto-reset). With `UART1` the auto-download circuit works (esptool connects without buttons). Reading flash at 921600 baud gave corrupt data; 460800 works.
- I/O expander at 0x24 is a **CH32V003 MCU with Waveshare firmware** (schematic nets EXIO0-7, EXIO-PWM, EXIO-ADC, EXIO-RESET, SWDIO). Not a CH422G: `wp_board`'s CH422G code does not apply. Protocol (ESPHome `waveshare_io_ch32v003`, Waveshare `io_extension.c`), all single-byte register writes:
  - `0x02` direction mask (1 = output); init writes `0xFF`.
  - `0x03` output byte (whole mask written every time; Waveshare keeps a shadow `Last_io_value`, init `0xFF`).
  - `0x04` input byte (read 1).
  - `0x05` backlight PWM 0-255. **Inverted** on the 7B; safe range 1..247 (Waveshare caps at 97 %). Gated by EXIO2 (DISP).
  - `0x06` ADC, 16-bit little endian, 10-bit value; volts = raw × 9.9 / 1023 (battery).
  - `0x07` RTC interrupt flags (ESPHome only).
  - Pins: EXIO1 TP_RST, EXIO2 DISP (backlight enable), EXIO3 LCD_RST, EXIO4 SD_CS, EXIO5 USB_SEL (0 = USB, 1 = CAN: keep 0), EXIO6 LCD_VDD_EN.
- Display timing (working ESPHome configs): 1024×600 RGB565, PCLK 30 MHz (50 MHz crashes the panel), **PCLK inverted**, HSYNC pulse 162 / back porch 152 / front porch 48, VSYNC pulse 45 / back porch 13 / front porch 3. DE 5, HSYNC 46, VSYNC 3, PCLK 7. R3-R7 = 1, 2, 42, 41, 40; G2-G7 = 39, 0, 45, 48, 47, 21; B3-B7 = 14, 38, 18, 17, 10. PSRAM octal 80 MHz (120 MHz reported to crash).
- Touch: GT911 on I2C SDA 8 / SCL 9, INT GPIO4, reset via EXIO1, address 0x5D. GPIO6 drives a buzzer (ledc).

## Board facts (from the Waveshare wiki, before the bench)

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
