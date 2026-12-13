# oh-wallpanel: Functional Specification (draft v0.1)

The owner's decisions are listed below. The defaults this draft proposed were all confirmed by the owner on 2026-11-21.
- Hardware: Waveshare ESP32-S3-Touch-LCD-4.3; since 2026-11-22 also the Wireless-Tag WT32-SC01 Plus (section 2.1) and the round ESP32-2424S012 as a single dimmer (section 2.2).
- Firmware: ESP-IDF + LVGL.
- openHAB link: REST + SSE, with no MQTT.
- Purpose: a wall controller.
- Screens are defined by openHAB tags. Items with the first tag form the home screen. Each further tag adds a screen.
- Controls: lights (switch and dimmer), scenes and "all off", climate, appliances, and a status line.

## 1. Scope

The panel is ESP-IDF firmware for the Waveshare ESP32-S3-Touch-LCD-4.3:
- ESP32-S3 (rev v0.2) with 8 MB flash and 8 MB octal PSRAM (measured on the owner's board; Waveshare also sells a 16 MB variant);
- 4.3" 800×480 RGB565 LCD;
- GT911 capacitive touch;
- CH422G I/O expander.

It:
- connects to openHAB over Wi-Fi;
- builds its screens from openHAB item tags;
- shows live item states;
- sends commands when tiles are touched.

All panel content is configured in openHAB, through tags and optional item metadata. Nothing about items is configured on the panel itself.

Out of scope for v1: cameras/video, charts, audio, more than one openHAB server.

## 2. Hardware

| Function | Connection |
|---|---|
| RGB LCD | HSYNC 46, VSYNC 3, DE 5, PCLK 7, D0–D15 = 14, 38, 18, 17, 10, 39, 0, 45, 48, 47, 21, 1, 2, 42, 41, 40 |
| I2C (touch + expander) | SDA 8, SCL 9 |
| GT911 touch | I2C, address 0x5D (or 0x14) |
| CH422G expander | EXIO1 touch reset, EXIO2 backlight on/off, EXIO3 LCD reset, EXIO4 SD card CS, EXIO5 USB_SEL |

- **REQ-HW-1:** the board support is `components/wp_board`, vendored from `bobscott45/waveshare_esp32_s3_touch_lcd_4_3` 1.0.7 (IDF 6.x, LVGL 9.6). The framebuffer lives in PSRAM, with bounce-buffer mode to avoid display drift.
- **REQ-HW-4:** CH422G EXIO5 (USB_SEL) is always kept low. When it is high, GPIO19/20 are routed to the CAN transceiver and the native USB port disappears; the CH422G keeps that state across an ESP reset. The upstream BSP set it during touch reset, which is why it is vendored. All CH422G writes go through one shadow register.
- **REQ-HW-2:** the backlight can only be switched on and off, because the CH422G has no PWM. Dimming would need a hardware modification and is out of scope for v1.
- **REQ-HW-5:** switching the backlight in one step dips the board's 3.3 V below the brownout level (2.44 V) on weak USB power, which resets the panel. The backlight is therefore faded on and off with a 1 ms software PWM on the CH422G over `bl_ramp_ms` (setting, default 200 ms, 0 = switch hard for a strong 5 V supply). Tested 2026-11-22 on a notebook dock: 20 switches without reset at 200 ms, brownout after 5 switches at 0.
- **REQ-HW-3:** all I2C transfers stay within the controller FIFO. This is the lesson from the sensor-actor project, where longer transfers corrupted the ESP-IDF 6.1 i2c_master driver state.

### 2.1 Second board: WT32-SC01 Plus

The Wireless-Tag WT32-SC01 Plus is an ESP32-S3 (16 MB flash, 2 MB quad PSRAM) with a 3.5" 320×480 ST7796 LCD, an FT6336 touch controller and native USB. The panel runs it in landscape at 480×320.

Verified on 2026-11-22 (MAC 3c:84:27:29:36:20, "SC01Panel"): display orientation and colours, touch mapping over the whole screen, tiles, screen swipes, backlight timeout and wake, OTA update. The factory firmware is backed up as `sc01plus-factory-16MB.bin`.

| Function | Connection |
|---|---|
| ST7796 LCD, 8-bit i80 | D0–D7 = 9, 46, 3, 8, 18, 17, 16, 15; WR 47; DC 0 (also BOOT); RST 4; TE 48 (unused); CS tied low |
| Backlight | GPIO 45, LEDC PWM at 20 kHz |
| FT6336 touch | I2C SDA 6, SCL 5, address 0x38; INT 7 (unused, polled); reset shared with the LCD (GPIO 4) |

- **REQ-HW-6:** the board is chosen at build time: Kconfig `WP_BOARD` and `boards/<board>.defaults`, selected with `idf.py -D WP_BOARD=waveshare43|wt32sc01plus|esp32-2424s012` (default waveshare43). Chip settings live in `boards/esp32s3.defaults` and `boards/esp32c3.defaults`. Everything above `bsp/board.h` (`board_display_init`, `board_backlight`, `board_framebuffer`) is board independent. The UI derives its geometry from the resolution (`main/ui_layout.h`): 4×2 tiles on 800×480 and 3×2 tiles with smaller fonts on 480×320.
- **REQ-HW-7:** the ST7796 keeps its own frame memory, so there is no PSRAM frame buffer. LVGL renders 40-line stripes into two internal DMA buffers, which the i80 DMA sends straight to the panel (bytes swapped by the LCD peripheral). The backlight fades with the LEDC fade unit over `bl_ramp_ms`. The console command `fbdump` renders the active screen with `lv_snapshot` instead of reading a frame buffer.

### 2.2 Third board: ESP32-2424S012 (round dimmer)

The ESP32-2424S012 is an ESP32-C3 (single core, 400 KB SRAM, **no PSRAM**, 4 MB flash) with a round 1.28" 240×240 GC9A01 LCD on SPI, a CST816D touch controller and native USB. It does not show tiles; it is a dimmer for one light at a time (REQ-DIM-1).

| Function | Connection |
|---|---|
| GC9A01 LCD, SPI2 at 40 MHz | SCLK 6, MOSI 7, CS 10, DC 2 (strapping pin); no reset line |
| Backlight | GPIO 3, LEDC PWM at 20 kHz |
| CST816D touch | I2C SDA 4, SCL 5, address 0x15; reset GPIO 1; polled, auto-sleep disabled |

Pinout from community configurations. Verified on 2026-11-22 (MAC 68:67:25:a0:cb:14, "RoundDimmer"): display orientation (no mirroring) and colours, touch mapping. **WiFi needs an external 2.4 GHz antenna on the IPEX/u.FL socket**: without one the board heard the repeater next to it at only -74 to -87 dBm and every authentication timed out (reason 2), at any TX power. The factory firmware is backed up as `round2424-factory-4MB.bin`. Console `txpower [quarter-dBm]` shows/sets the WiFi TX power (not saved); Kconfig `WP_WIFI_MAX_TX_POWER_QDBM` limits it per board (0 = no limit).

- **REQ-HW-8:** without PSRAM, the big buffers move to internal RAM (`WP_CAPS_BIG`) and shrink: openHAB responses 16 KB, state stream 8 KB, registry stream 4 KB; each screen's tile array is cut to the tiles loaded. The app is built with `-Os` (`boards/esp32c3.defaults`) and uses `partitions_4mb.csv` (two 1.875 MB OTA slots). LVGL draws 24-line stripes; the bytes are swapped in the flush, because SPI has no swap option. `fbdump` encodes the stripes on their way to the panel (no read-back, no room for a full snapshot).
- **REQ-DIM-1:** the round screen lists every writable Dimmer and Color item (and Dimmer group) on the configured screens, in screen order, and shows one at a time: its brightness in the middle, a ring around the edge to set it (sent when the finger lifts), tapping the middle toggles ON/OFF, swiping left/right goes to the next/previous dimmer, and dots show the position. Pending/error feedback as REQ-TILE-5 (yellow ring while waiting, red flash on no state change). It goes back to the first dimmer after `home_s` without a touch (REQ-SCR-7). There is no status bar; the setup screen shows only the QR code and the AP name.

## 3. Screens from openHAB tags

- **REQ-SCR-1:** the panel configuration holds an ordered list of screens. Each entry is `tag` or `tag=Title`, for example `wp_home=Home, wp_kitchen=Kitchen, wp_outdoor=Outside`. The first entry is the home screen.
- **REQ-SCR-2:** a screen shows every item that has its tag, fetched with `GET /rest/items?tags=<tag>&metadata=wallpanel&fields=…`.
- **REQ-SCR-3:** a screen also shows every rule with the same tag, as scene buttons (`GET /rest/rules?tags=<tag>`).
- **REQ-SCR-4:** tiles are sorted by `wallpanel` metadata `order`, then by label.
- **REQ-SCR-5:** the screen list is reloaded:
  - at boot;
  - when the panel reconnects to openHAB;
  - every 10 minutes;
  - when the item or rule registry changes (SSE `ItemAddedEvent`, `ItemUpdatedEvent`, `ItemRemovedEvent`, and the same for rules). Re-tagging an item or rule in openHAB therefore changes the panel within seconds. Changing only `wallpanel` metadata publishes no event (openHAB 5.2), so it shows up with the 10-minute reload, or at once with the console command `reload`.
- **REQ-SCR-6:** you switch screens with a bottom tab bar showing the screen titles. Swiping left and right also works.
- **REQ-SCR-7:** after 60 s without a touch, the panel returns to the home screen.
- **REQ-SCR-8:** compact layout (setting `compact`, off by default; web UI "Compact layout", console `set compact on|off`, applied without a restart). A screen whose tiles do not fit at the normal size gets the grid that fits them all with the largest tiles (e.g. 9 tiles on 800×480: 5×2 of 150×176). Fonts, padding and buttons shrink with the tile; screens that already fit keep the normal size. Below 72×56 px per tile the page scrolls instead.

### 3.1 Tile types

The tile type is chosen automatically from the item type and its semantic tags. The `wallpanel` metadata value can override it (for example `value="scene"`).

| Item | Default tile | Touch action |
|---|---|---|
| Switch | toggle tile (icon + label, highlighted when ON) | toggle ON/OFF |
| Dimmer | dimmer tile: toggle + brightness slider | tap toggles, slider sends 0–100 |
| Color | as Dimmer, using the brightness part of the HSB state | as Dimmer |
| Rollershutter | up / stop / down buttons + position | UP / STOP / DOWN |
| Number with Setpoint semantics | setpoint stepper (− value +) | ± step (default 0.5); min/max from the state description |
| Number / Number:\<dim\> (Measurement) | value tile (label, value, unit) | none |
| String with 2–4 command options (else state options), writable | select tile: one button per option, the active one highlighted (e.g. the wallbox charging mode) | send the option |
| String / DateTime / Contact | value tile | none |
| Group (Switch base type) | toggle tile acting on the group | toggle ON/OFF |
| Group (Dimmer/Color base type) | dimmer tile acting on all members (e.g. `gPergolaLights`) | as Dimmer |
| Rule with the screen tag | scene button | run the rule (`POST /rest/rules/<uid>/runnow`) |

- **REQ-TILE-1:** values are formatted with the state-description pattern, for `%d`, `%.Nf`, `%s` and the unit. DateTime values are shown as `HH:mm` or `d MMM HH:mm`. In practice the SSE `displayState` already carries openHAB's formatted value and is used as is. Exception: setpoint tiles format the raw state with the precision of their step, because openHAB's default pattern for `Number:Temperature` is `%.0f` (21.5 °C would show as "22 °C").
- **REQ-TILE-2:** read-only items are never given a control. This covers state descriptions with `readOnly: true`.
- **REQ-TILE-3:** the `wallpanel` metadata config can override `label`, `icon` (from a fixed built-in icon set), `order`, `step`, `min` and `max`. Icon names: `light`, `power`, `home`, `bell`, `alarm`, `warning`, `play`, `settings`, `water`, `wifi`, `eye`, `location`, `battery`, `camera`, `audio`, `refresh`, `up`, `down` (LVGL's built-in symbols; a bulb or thermometer would need a custom icon font). The built-in fonts cover ASCII plus `°`, so labels with other accented letters show gaps.
- **REQ-TILE-4:** "All off" button. A screen with two or more switchable light tiles shows an "All off" button. Switchable light tiles are Switch, Dimmer or Color items, or groups of them, with the semantic property `Light` or the tag `Lighting`. A group only counts when it carries the tag itself, so an untagged whole-house group is never switched off from a room screen. The button sends OFF to each of those items.
- **REQ-TILE-6:** the `wallpanel` config `span` makes a tile that many grid columns wide (for example `span=2` for a select tile with four options, shown 2×2). A value tile shows a state option's label (openHAB `stateDescription` options) before the first SSE update.
- **REQ-TILE-5:** a tile shows a "pending" state from the touch until the new state arrives over SSE. If no state arrives within 3 s, the tile goes back to the old state and flashes an error.

### 3.2 Status line

- **REQ-STAT-1:** a top bar of 40 px shows:
  - the clock (SNTP, time zone Europe/Paris);
  - the Wi-Fi and openHAB connection state;
  - up to four status items.
- **REQ-STAT-2:** the status items are the items with the configured status tag (default `wp_status`). Examples: outdoor temperature, solar power, grid power, the camera alert type.
- **REQ-STAT-3:** a status item whose `wallpanel` metadata has `alert=true` is shown in red while it is ON or OPEN. Example: a camera alarm.

## 4. openHAB connection

- **REQ-OH-1:** settings: base URL (for example `http://192.168.1.139:8080`) and API token. The token is created in the openHAB user profile and stored in NVS. It is never shown again after it has been saved.
- **REQ-OH-2:** initial states come from the item list call in REQ-SCR-2.
- **REQ-OH-3:** live updates use the SSE state subscription:
  1. `GET /rest/events/states` returns a connection id;
  2. `POST /rest/events/states/<id>` sends the list of item names shown on any screen;
  3. the panel then receives `{item: {state, displayState, type}}` updates.

  A second stream, `/rest/events?topics=openhab/items/*/added,openhab/items/*/updated,openhab/items/*/removed` plus the same three topics for `openhab/rules/*`, triggers REQ-SCR-5. openHAB sends these as `event: message`; the state stream sends unnamed events, an `event: ready` with the connection id, and `event: alive` every 10 s (used as the stream watchdog: no data for 15 s means reconnect).
- **REQ-OH-4:** commands are sent with `POST /rest/items/<name>` as text/plain.
- **REQ-OH-5:** if a stream drops, the panel reconnects with backoff: 1, 2, 5, then 10 s. While disconnected, the status bar shows "openHAB offline" and tiles are greyed out.

## 5. Display behaviour

- **REQ-DISP-1:** after 120 s without a touch, the screen goes dark (backlight off). Any touch wakes it. The waking touch does not trigger a tile (an invisible layer catches it until the finger lifts). `dark_s` = 0 keeps the screen on. The setup screen (access point with QR code) never goes dark.
- **REQ-DISP-2:** optional night mode: between 23:00 and 06:00 the screen stays dark until touched. The screen goes dark when the night window starts; after a touch at night it goes dark again after `dark_s`, or after 30 s if `dark_s` is 0.

## 6. Setup and maintenance (reused from sensor-actor)

- **REQ-NET-1:** Wi-Fi setup reuses the sensor-actor approach:
  - wifi_mgr reconnect with AP fallback;
  - a captive portal on AP `WallPanel-XXXX`;
  - a small web UI with Home, Settings and Status pages.

  Settings: Wi-Fi, openHAB URL and token, screen list, status tag, timeouts.
- **REQ-NET-2:** a first-boot screen on the LCD shows the AP name and a QR code for joining it.
- **REQ-OTA-1:** OTA by uploading an image in the web UI (`POST /api/ota`), with rollback on a failed self-check.
- **REQ-LOG-1:** persistent error log and crash summary, as in sensor-actor. The panic handler runs from IRAM (`CONFIG_ESP_PANIC_HANDLER_IRAM`): from flash it hung on cache errors, so crashes became silent watchdog resets without a report.
- **REQ-NET-3:** the panel scans all channels and joins the strongest access point with the configured name (mesh networks have several).

## 7. Build and repository

- ESP-IDF v6.1 (`/workspace/esp`), targets esp32s3 and esp32c3 (ESP32-2424S012), LVGL 9 via esp_lvgl_port. The component lock file is per chip: `dependencies.lock` (S3) and `dependencies.lock.esp32c3`.
- Repo: /workspace/oh-wallpanel, on GitHub as `ulijoergens/oh-wallpanel`. CI builds in GitHub Actions with `espressif/idf:v6.1`.
- Partitions (`partitions.csv`): 8 MB flash, with two OTA slots of 3 MB each, NVS (24 KB) and a 64 KB coredump partition. The WT32-SC01 Plus uses the same table; its upper 8 MB stay unused.
- One build directory per board: `idf.py build` (Waveshare, `build/`, `sdkconfig`) and `idf.py -B build-wt32sc01plus -D WP_BOARD=wt32sc01plus build` (`sdkconfig.wt32sc01plus`), `idf.py -B build-esp32-2424s012 -D WP_BOARD=esp32-2424s012 build` (`sdkconfig.esp32-2424s012`). CI builds all three and uploads one artifact per board.

## 8. Milestones

1. **Bring-up:** done 2026-11-21 (colour bars, touch, backlight verified on the board).
   - LCD, touch and backlight work;
   - an LVGL demo screen shows;
   - touch coordinates are correct;
   - no drift.
2. **Wi-Fi and settings:** done 2026-11-22 (verified on the board). Wi-Fi, captive portal and web UI settings (ported from sensor-actor), plus SNTP.
3. **openHAB client:** done 2026-11-22 (tested on the board through the console; unit tests pass).
   - the item list per tag;
   - SSE state subscription;
   - commands.
4. **Tiles and screens:** done 2026-11-22 (verified by touch on board 2; see `main/ui_tiles.c`).
   - tile types;
   - tab bar and status line;
   - "All off";
   - scene buttons.
5. **Polish:** done 2026-11-22 (wake test confirmed by the owner on board 2). Backlight timeout, OTA, error log, CI. OTA update, rollback after a crash before confirmation, and the error log tested on the board 2026-11-22; CI in `.github/workflows/build.yml`.
6. **openHAB side:** tag the first items (`wp_home`, `wp_status`) and create the API token.
