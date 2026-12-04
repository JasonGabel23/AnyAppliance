"""Sensor measurements shared by model training and live Pi inference."""

import math

FEATURES = (
    'vibration_rms_m_s2',
    'sound_rms',
    'surface_temperature_c',
    'ambient_temperature_c',
    'humidity_pct',
    'pressure_hpa',
)


def reading_features(readings):
    # Current is excluded because its sensor is not working; door is display-only.
    values = {}
    try:
        for name in FEATURES:
            value = float(readings[name])
            if not math.isfinite(value):
                return None
            values[name] = value
    except (KeyError, TypeError, ValueError):
        return None
    return values
