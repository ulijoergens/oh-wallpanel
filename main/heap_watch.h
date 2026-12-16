// Internal RAM diagnostics: logs new lows below 8 KB, failed allocations, and what the
// previous boot recorded before a watchdog reset (see heap_watch.c).
#pragma once

void heap_watch_start(void);
