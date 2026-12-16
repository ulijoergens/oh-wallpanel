// Waveshare ESP32-S3-Touch-LCD-7B: 1024x600 RGB panel, GT911 touch, and a CH32V003
// microcontroller at I2C 0x24 as I/O expander (Waveshare firmware, see docs/PORT-7B.md).
// The RGB data pins are the same as on the 4.3" board; the expander is not a CH422G.
#include "sdkconfig.h"
#if CONFIG_WP_BOARD_WAVESHARE_7B

#include "bsp/board.h"
#include "bsp/lvgl_port.h"
#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_panel_rgb.h"
#include "esp_lcd_touch_gt911.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define I2C_SCL_IO          9
#define I2C_SDA_IO          8
#define I2C_PORT            0
#define I2C_FREQ_HZ         400000
#define I2C_TIMEOUT_MS      100

#define GT911_INT_IO        4   // low during the touch reset selects I2C address 0x5D

// 30 MHz like Waveshare's and ESPHome's configurations (50 MHz crashes the panel).
#define LCD_PIXEL_CLOCK_HZ  (CONFIG_WP_7B_PCLK_MHZ * 1000 * 1000)

static const char *TAG = "board7b";

static i2c_master_bus_handle_t s_bus;
static i2c_master_dev_handle_t s_exp;   // CH32V003 expander, 0x24

/*
 * Expander registers (single-byte writes: register, value):
 *   0x02 direction (1 = output), 0x03 outputs, 0x04 inputs, 0x05 backlight PWM, 0x06 ADC.
 * Output bits: EXIO1 TP_RST, EXIO2 DISP (backlight enable), EXIO3 LCD_RST, EXIO4 SD_CS,
 * EXIO5 USB_SEL (high = GPIO19/20 to CAN, the native USB port disappears: always low),
 * EXIO6 LCD_VDD_EN. EXIO0 and EXIO7 are not documented, but the panel stays dark unless
 * they are outputs driven high, as Waveshare's own init does (direction 0xFF, outputs
 * 0xFF; found on the bench 2026-12-16).
 */
#define EXP_REG_DIR     0x02
#define EXP_REG_OUT     0x03
#define EXP_REG_PWM     0x05
#define EXIO_TP_RST     (1u << 1)
#define EXIO_DISP       (1u << 2)
#define EXIO_LCD_RST    (1u << 3)
#define EXIO_SD_CS      (1u << 4)
#define EXIO_USB_SEL    (1u << 5)
#define EXIO_LCD_VDD    (1u << 6)
#define EXIO_0         (1u << 0)
#define EXIO_7         (1u << 7)
#define EXIO_OUTPUTS    0xFF

// PWM duty is inverted on this board (higher = darker); 1..247 is the safe range
// (Waveshare caps at 97 %, ESPHome's safe_pwm_levels).
#define PWM_BRIGHTEST   1
#define PWM_DARKEST     247

static uint8_t s_out = EXIO_0 | EXIO_TP_RST | EXIO_LCD_RST | EXIO_SD_CS | EXIO_LCD_VDD | EXIO_7;

// The CH32V003 acknowledges a write that follows another one too closely, but drops it:
// "PWM, then DISP on" back to back left the backlight off (bench, 2026-12-16). Keep a gap.
#define EXP_GAP_US      20000
static int64_t s_last_write;

static esp_err_t exp_reg(uint8_t reg, uint8_t val)
{
    int64_t wait = s_last_write + EXP_GAP_US - esp_timer_get_time();
    if (wait > 0) vTaskDelay(pdMS_TO_TICKS((wait + 999) / 1000));
    uint8_t buf[2] = {reg, val};
    esp_err_t ret = i2c_master_transmit(s_exp, buf, sizeof(buf), I2C_TIMEOUT_MS);
    s_last_write = esp_timer_get_time();
    return ret;
}

static esp_err_t exp_out(uint8_t val)
{
    val &= (uint8_t)~EXIO_USB_SEL;
    esp_err_t ret = exp_reg(EXP_REG_OUT, val);
    if (ret == ESP_OK) s_out = val;
    return ret;
}

// brightness 0..255 (0 = off) to the inverted PWM register value
static uint8_t pwm_for(int brightness)
{
    int v = PWM_DARKEST - brightness * (PWM_DARKEST - PWM_BRIGHTEST) / 255;
    return (uint8_t)(v < PWM_BRIGHTEST ? PWM_BRIGHTEST : v > PWM_DARKEST ? PWM_DARKEST : v);
}

static esp_err_t i2c_init(void)
{
    if (s_bus) return ESP_OK;
    i2c_master_bus_config_t bus = {
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .i2c_port = I2C_PORT,
        .sda_io_num = I2C_SDA_IO,
        .scl_io_num = I2C_SCL_IO,
        .flags.enable_internal_pullup = true,
    };
    esp_err_t ret = i2c_new_master_bus(&bus, &s_bus);
    if (ret != ESP_OK) return ret;
    i2c_device_config_t dev = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7,
        .device_address = 0x24,
        .scl_speed_hz = I2C_FREQ_HZ,
    };
    return i2c_master_bus_add_device(s_bus, &dev, &s_exp);
}

// Expander outputs, panel power and the touch reset. GT911_INT low while TP_RST rises
// selects address 0x5D.
static esp_err_t expander_init(void)
{
    esp_err_t ret = exp_reg(EXP_REG_DIR, EXIO_OUTPUTS);
    if (ret == ESP_OK) ret = exp_reg(EXP_REG_PWM, PWM_DARKEST);
    if (ret == ESP_OK) ret = exp_out(s_out & ~(EXIO_TP_RST | EXIO_DISP));
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "I/O expander at 0x24 not answering: %s", esp_err_to_name(ret));
        return ret;
    }
    gpio_config_t io = {.pin_bit_mask = 1ULL << GT911_INT_IO, .mode = GPIO_MODE_OUTPUT};
    ret = gpio_config(&io);
    if (ret != ESP_OK) return ret;
    gpio_set_level(GT911_INT_IO, 0);
    vTaskDelay(pdMS_TO_TICKS(100));
    ret = exp_out(s_out | EXIO_TP_RST);
    vTaskDelay(pdMS_TO_TICKS(200));
    return ret;
}

esp_err_t board_display_init(esp_lcd_panel_handle_t *ret_panel, esp_lcd_touch_handle_t *ret_touch)
{
    // The expander powers the panel (LCD_VDD_EN) and holds its reset: set it up first.
    esp_err_t ret = i2c_init();
    if (ret == ESP_OK) ret = expander_init();

    esp_lcd_panel_handle_t panel = NULL;
    esp_lcd_rgb_panel_config_t cfg = {
        .clk_src = LCD_CLK_SRC_DEFAULT,
        .timings = {
            .pclk_hz = LCD_PIXEL_CLOCK_HZ,
            .h_res = LCD_H_RES,
            .v_res = LCD_V_RES,
            .hsync_pulse_width = 162,
            .hsync_back_porch = 152,
            .hsync_front_porch = 48,
            .vsync_pulse_width = 45,
            .vsync_back_porch = 13,
            .vsync_front_porch = 3,
            .flags.pclk_active_neg = 1,
        },
        .data_width = 16,
        .num_fbs = LVGL_PORT_LCD_RGB_BUFFER_NUMS,
        .bounce_buffer_size_px = RGB_BOUNCE_BUFFER_SIZE,
        .dma_burst_size = 64,
        .hsync_gpio_num = GPIO_NUM_46,
        .vsync_gpio_num = GPIO_NUM_3,
        .de_gpio_num = GPIO_NUM_5,
        .pclk_gpio_num = GPIO_NUM_7,
        .disp_gpio_num = -1,
        .data_gpio_nums = {
            14, 38, 18, 17, 10,         // B3..B7
            39, 0, 45, 48, 47, 21,      // G2..G7
            1, 2, 42, 41, 40,           // R3..R7
        },
        .flags.fb_in_psram = 1,
    };
    ESP_ERROR_CHECK(esp_lcd_new_rgb_panel(&cfg, &panel));
    ESP_ERROR_CHECK(esp_lcd_panel_init(panel));

    esp_lcd_touch_handle_t tp = NULL;
    if (ret == ESP_OK) {
        esp_lcd_panel_io_handle_t tp_io = NULL;
        esp_lcd_panel_io_i2c_config_t io_cfg = ESP_LCD_TOUCH_IO_I2C_GT911_CONFIG();
        io_cfg.scl_speed_hz = I2C_FREQ_HZ;
        esp_err_t err = esp_lcd_new_panel_io_i2c(s_bus, &io_cfg, &tp_io);
        if (err == ESP_OK) {
            const esp_lcd_touch_config_t tp_cfg = {
                .x_max = LCD_H_RES,
                .y_max = LCD_V_RES,
                .rst_gpio_num = -1,
                .int_gpio_num = -1,
            };
            err = esp_lcd_touch_new_i2c_gt911(tp_io, &tp_cfg, &tp);
        }
        if (err != ESP_OK) ESP_LOGE(TAG, "GT911: %s", esp_err_to_name(err));
    }

    if (ret_panel) *ret_panel = panel;
    if (ret_touch) *ret_touch = tp;
    return ESP_OK;
}

// The expander dims the backlight in hardware, so the soft start is a brightness ramp
// (one write per EXP_GAP_US, see exp_reg).
esp_err_t board_backlight(bool on, uint32_t ramp_ms)
{
    if (!s_exp) return ESP_ERR_INVALID_STATE;
    esp_err_t ret = ESP_OK;
    if (on && !(s_out & EXIO_DISP)) {
        ret = exp_reg(EXP_REG_PWM, PWM_DARKEST);
        if (ret == ESP_OK) ret = exp_out(s_out | EXIO_DISP);
    }
    int steps = ramp_ms * 1000 / EXP_GAP_US;
    for (int i = 1; i <= steps && ret == ESP_OK; i++) {
        int b = (on ? i : steps - i) * 255 / steps;
        ret = exp_reg(EXP_REG_PWM, pwm_for(b));
    }
    if (ret == ESP_OK) ret = exp_reg(EXP_REG_PWM, pwm_for(on ? 255 : 0));
    if (ret == ESP_OK && !on) ret = exp_out(s_out & ~EXIO_DISP);
    return ret;
}

esp_err_t board_expander_write(uint8_t reg, uint8_t val)
{
    if (!s_exp) return ESP_ERR_INVALID_STATE;
    if (reg == EXP_REG_OUT) return exp_out(val);   // keeps USB_SEL low and the shadow current
    return exp_reg(reg, val);
}

esp_err_t board_framebuffer(esp_lcd_panel_handle_t panel, void **fb)
{
    return esp_lcd_rgb_panel_get_frame_buffer(panel, 1, fb);
}

#endif // CONFIG_WP_BOARD_WAVESHARE_7B
