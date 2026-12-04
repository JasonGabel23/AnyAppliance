"""Sensor measurements shared by model training and live Pi inference."""

import math

FEATURES = (
    'vibration_rms_m_s2',
    'sound_rms',
)


def reading_features(readings):
    # Stage classification uses signals caused directly by appliance activity.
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
