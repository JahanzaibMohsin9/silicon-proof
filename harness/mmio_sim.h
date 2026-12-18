#ifndef SILICONPROOF_MMIO_SIM_H
#define SILICONPROOF_MMIO_SIM_H

#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef struct {
    const char *periph;
    const char *reg;
    uint32_t addr;
    uint32_t old_val;
    uint32_t new_val;
    const char *op;
    const char *note;
    int violation;
} sp_mmio_event_t;

#define SP_MAX_EVENTS 256

typedef struct {
    sp_mmio_event_t events[SP_MAX_EVENTS];
    int count;
    int violations;
} sp_mmio_log_t;

static sp_mmio_log_t g_sp_log = {0};

static inline void sp_log_event(
    const char *periph,
    const char *reg,
    uint32_t addr,
    uint32_t old_val,
    uint32_t new_val,
    const char *op,
    const char *note,
    int violation
) {
    if (g_sp_log.count < SP_MAX_EVENTS) {
        sp_mmio_event_t *e = &g_sp_log.events[g_sp_log.count++];
        e->periph = periph;
        e->reg = reg;
        e->addr = addr;
        e->old_val = old_val;
        e->new_val = new_val;
        e->op = op;
        e->note = note;
        e->violation = violation;
    }
    if (violation) {
        g_sp_log.violations++;
    }
}

static inline void sp_print_json(const char *case_id, const char *variant) {
    printf("{\"case_id\":\"%s\",\"variant\":\"%s\",\"violations\":%d,\"events\":[",
           case_id, variant, g_sp_log.violations);
    for (int i = 0; i < g_sp_log.count; i++) {
        sp_mmio_event_t *e = &g_sp_log.events[i];
        printf("%s{\"periph\":\"%s\",\"reg\":\"%s\",\"addr\":\"0x%08X\","
               "\"old\":\"0x%08X\",\"new\":\"0x%08X\",\"op\":\"%s\","
               "\"note\":\"%s\",\"violation\":%s}",
               i > 0 ? "," : "",
               e->periph, e->reg, e->addr, e->old_val, e->new_val,
               e->op, e->note, e->violation ? "true" : "false");
    }
    printf("]}\n");
}

#endif
