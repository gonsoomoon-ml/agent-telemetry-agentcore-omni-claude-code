/* Synthetic sample code, invented for this demo. */
/*
 * common/log.c - Minimal logger used by every layer.
 * Messages below the current level are skipped.
 */
#include <stdarg.h>
#include <stdio.h>

static int g_level = 2;

void log_set_level(int level)
{
    g_level = level;
}

void log_write(int level, const char *fmt, ...)
{
    if (level < g_level) {
        return;
    }
    va_list args;
    va_start(args, fmt);
    vfprintf(stderr, fmt, args);
    va_end(args);
    fputc('\n', stderr);
}
