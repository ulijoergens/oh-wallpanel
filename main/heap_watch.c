// Internal RAM diagnostics. The dining-room panel's internal heap minimum reached 16 bytes
// (0.6.0 and 0.7.0) and it restarted after silent watchdog resets; nothing in the log said
// what used the memory. This module logs (into the persisted panel log):
//   - every new low of the internal heap below HEAP_LOW_BYTES (checked once a second),
//   - failed allocations: size, capabilities and the task that asked,
//   - after a reset, what the previous boot recorded last (kept in RTC memory, which
//     survives watchdog resets but not power loss).
#include "heap_watch.h"

#include <string.h>
#include "esp_attr.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "heap";

#define HEAP_LOW_BYTES  8192
#define RTC_MAGIC       0x48454150u   // "HEAP"

typedef struct {
    uint32_t magic;
    uint32_t failures;          // failed allocations since boot
    uint32_t fail_size;         // the last one
    uint32_t fail_caps;
    uint32_t fail_ms;
    char fail_task[16];
    uint32_t min_internal;      // lowest internal free seen by the watcher
    uint32_t min_ms;
} heap_rtc_t;

static RTC_NOINIT_ATTR heap_rtc_t s_rtc;

// Runs in the allocating task (or an ISR): no logging, no allocation.
static void on_alloc_failed(size_t size, uint32_t caps, const char *function_name)
{
    (void)function_name;
    s_rtc.failures++;
    s_rtc.fail_size = size;
    s_rtc.fail_caps = caps;
    s_rtc.fail_ms = (uint32_t)(esp_timer_get_time() / 1000);
    const char *t = xPortInIsrContext() ? "(isr)" : pcTaskGetName(NULL);
    strncpy(s_rtc.fail_task, t ? t : "?", sizeof(s_rtc.fail_task) - 1);
    s_rtc.fail_task[sizeof(s_rtc.fail_task) - 1] = '\0';
}

static void watch_task(void *arg)
{
    uint32_t logged_min = HEAP_LOW_BYTES, logged_failures = 0;
    for (;;) {
        vTaskDelay(pdMS_TO_TICKS(1000));
        uint32_t min = heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL);
        if (min < s_rtc.min_internal) {
            s_rtc.min_internal = min;
            s_rtc.min_ms = (uint32_t)(esp_timer_get_time() / 1000);
        }
        if (min < logged_min) {
            logged_min = min;
            ESP_LOGW(TAG, "internal RAM low: minimum %lu bytes (free now %u, largest block %u)",
                     (unsigned long)min, (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
                     (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL));
        }
        uint32_t failures = s_rtc.failures;
        if (failures != logged_failures) {
            ESP_LOGW(TAG, "%lu failed allocation(s); last: %lu bytes, caps 0x%lx, task %s",
                     (unsigned long)(failures - logged_failures), (unsigned long)s_rtc.fail_size,
                     (unsigned long)s_rtc.fail_caps, s_rtc.fail_task);
            logged_failures = failures;
        }
    }
}

void heap_watch_start(void)
{
    if (s_rtc.magic == RTC_MAGIC && (s_rtc.failures || s_rtc.min_internal < HEAP_LOW_BYTES)) {
        ESP_LOGW(TAG, "previous boot: internal RAM minimum %lu bytes at %lus; %lu failed allocation(s)%s",
                 (unsigned long)s_rtc.min_internal, (unsigned long)(s_rtc.min_ms / 1000),
                 (unsigned long)s_rtc.failures, s_rtc.failures ? ", last:" : "");
        if (s_rtc.failures) {
            ESP_LOGW(TAG, "previous boot: last failed allocation %lu bytes, caps 0x%lx, task %s at %lus",
                     (unsigned long)s_rtc.fail_size, (unsigned long)s_rtc.fail_caps, s_rtc.fail_task,
                     (unsigned long)(s_rtc.fail_ms / 1000));
        }
    }
    memset(&s_rtc, 0, sizeof(s_rtc));
    s_rtc.magic = RTC_MAGIC;
    s_rtc.min_internal = UINT32_MAX;
    heap_caps_register_failed_alloc_callback(on_alloc_failed);
    xTaskCreate(watch_task, "heap_watch", 2560, NULL, 1, NULL);
}
