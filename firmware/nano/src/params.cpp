// =====================================================
// params.cpp
// EEPROM-Persistenz + Name-basierter Zugriff
// =====================================================
#include "params.h"
#include "config.h"
#include <EEPROM.h>

Params      params;
ParamsExtra paramsExtra;
ParamsDrum  paramsDrum;

enum ParamType : uint8_t { PT_U8, PT_U16 };

struct ParamDesc {
    const char* name;
    ParamType   type;
    void*       ptr;
    uint16_t    minVal;
    uint16_t    maxVal;
};

// Eine Tabelle, eine Wahrheit. Reihenfolge muss nicht mit Struct übereinstimmen.
static const ParamDesc PARAM_TABLE[] = {
    { "drum_steps_per_pos",    PT_U16, &params.drum_steps_per_pos,              1,   10000 },
    { "drum_speed_pct",        PT_U8,  &paramsDrum.drum_speed_pct,             25,  150   },
    { "home_drum_offset",      PT_U16, &paramsExtra.home_drum_offset,          0,   200   },
    { "home_drum_timeout_ms",  PT_U16, &params.home_drum_timeout_ms,            100, 60000 },
    { "servo_home",            PT_U8,  &params.servo_home,                      0,   180   },
    { "servo_load",            PT_U8,  &params.servo_load,                      0,   180   },
    { "knock_on_ms",           PT_U16, &params.knock_on_ms,                     1,   1000  },
    { "knock_off_ms",          PT_U16, &params.knock_off_ms,                    1,   2000  },
    { "knock_cycles",          PT_U8,  &params.knock_cycles,                    1,   50    },
    { "hopper_on_ms",          PT_U16, &params.hopper_on_ms,                    100, 60000 },
    { "hopper_off_ms",         PT_U16, &params.hopper_off_ms,                   100, 60000 },
    { "press_rev_ms",          PT_U16, &params.press_rev_ms,                    50,  10000 },
    { "press_fwd_timeout_ms",  PT_U16, &params.press_fwd_timeout_ms,            100, 15000 },
    { "press_pwm",             PT_U8,  &params.press_pwm,                       60,  255   },
    { "pusher_fwd_timeout_ms", PT_U16, &params.pusher_fwd_timeout_ms,           100, 10000 },
    { "pusher_rev_timeout_ms", PT_U16, &params.pusher_rev_timeout_ms,           100, 10000 },
    { "pusher_pwm",            PT_U8,  &params.pusher_pwm,                      60,  255   },
    { "eject_fwd_ms",          PT_U16, &params.eject_fwd_ms,                    50,  5000  },
    { "sol1_dwell_ms",         PT_U16, &params.sol1_dwell_ms,                   1,   1000  },
    { "sol2_dwell_ms",         PT_U16, &params.sol2_dwell_ms,                   1,   1000  },
    { "step_delay_ms",         PT_U16, &params.step_delay_ms,                   0,   10000 },
};
static const uint8_t PARAM_COUNT = sizeof(PARAM_TABLE) / sizeof(ParamDesc);

// crc ist in allen Blöcken das letzte Byte und zählt selbst nicht mit.
template <typename T> static uint8_t computeCrc(const T& block) {
    const uint8_t* p = (const uint8_t*)&block;
    uint8_t c = 0;
    for (size_t i = 0; i < sizeof(T) - 1; i++) c ^= p[i];
    return c;
}

void paramsLoadDefaults() {
    params.magic                  = PARAMS_MAGIC;
    params.version                = PARAMS_VERSION;
    params.drum_steps_per_pos     = STEPPER_STEPS_PER_REV / DRUM_POCKETS;
    params.home_drum_timeout_ms   = 5000;
    params.servo_home             = 5;
    params.servo_load             = 85;
    params.knock_on_ms            = 80;
    params.knock_off_ms           = 120;
    params.knock_cycles           = 8;
    params.hopper_on_ms           = 20000;
    params.hopper_off_ms          = 10000;
    params.press_rev_ms           = 800;
    params.press_fwd_timeout_ms   = 4000;
    params.press_pwm              = 200;
    params.pusher_fwd_timeout_ms  = 4000;
    params.pusher_rev_timeout_ms  = 4000;
    params.pusher_pwm             = 220;
    params.eject_fwd_ms           = 400;
    params.sol1_dwell_ms          = 80;
    params.sol2_dwell_ms          = 80;
    params.step_delay_ms          = 500;
    params.crc                    = 0;   // wird in paramsSave() gesetzt
}

void paramsSave() {
    params.magic   = PARAMS_MAGIC;
    params.version = PARAMS_VERSION;
    params.crc     = computeCrc(params);
    EEPROM.put(0, params);

    paramsExtra.magic = PARAMS_EXTRA_MAGIC;
    paramsExtra.crc   = computeCrc(paramsExtra);
    EEPROM.put(PARAMS_EXTRA_ADDR, paramsExtra);

    paramsDrum.magic = PARAMS_DRUM_MAGIC;
    paramsDrum.crc   = computeCrc(paramsDrum);
    EEPROM.put(PARAMS_DRUM_ADDR, paramsDrum);
}

void paramsBegin() {
    // Fehlt ein Zusatzblock (erster Start mit dieser Firmware), bleiben die übrigen Werte.
    EEPROM.get(PARAMS_EXTRA_ADDR, paramsExtra);
    if (paramsExtra.magic != PARAMS_EXTRA_MAGIC || paramsExtra.crc != computeCrc(paramsExtra)) {
        paramsExtra.home_drum_offset = 0;
    }
    EEPROM.get(PARAMS_DRUM_ADDR, paramsDrum);
    if (paramsDrum.magic != PARAMS_DRUM_MAGIC || paramsDrum.crc != computeCrc(paramsDrum)) {
        paramsDrum.drum_speed_pct = 100;
    }

    EEPROM.get(0, params);
    if (params.magic   != PARAMS_MAGIC ||
        params.version != PARAMS_VERSION ||
        params.crc     != computeCrc(params)) {
        paramsLoadDefaults();
        paramsSave();
    }
}

static const ParamDesc* findParam(const String& key) {
    for (uint8_t i = 0; i < PARAM_COUNT; i++) {
        if (key == PARAM_TABLE[i].name) return &PARAM_TABLE[i];
    }
    return nullptr;
}

bool paramsSetByName(const String& key, long value, const char*& errOut) {
    const ParamDesc* d = findParam(key);
    if (!d) { errOut = "unknown"; return false; }
    if (value < (long)d->minVal || value > (long)d->maxVal) {
        errOut = "range";
        return false;
    }
    if (d->type == PT_U8) *(uint8_t*)d->ptr  = (uint8_t)value;
    else                  *(uint16_t*)d->ptr = (uint16_t)value;
    paramsSave();
    return true;
}

static long readParam(const ParamDesc& d) {
    return d.type == PT_U8 ? *(const uint8_t*)d.ptr : *(const uint16_t*)d.ptr;
}

bool paramsGetByName(const String& key, long& valueOut) {
    const ParamDesc* d = findParam(key);
    if (!d) return false;
    valueOut = readParam(*d);
    return true;
}

void paramsPrintAll() {
    Serial.print(F("ok params"));
    for (uint8_t i = 0; i < PARAM_COUNT; i++) {
        Serial.print(' ');
        Serial.print(PARAM_TABLE[i].name);
        Serial.print('=');
        Serial.print(readParam(PARAM_TABLE[i]));
    }
    Serial.println();
}
