"""Appliance labels used by the dashboard and training scripts."""

PROFILES = {
    'washer': {
        'display_name': 'Washing Machine',
        'labels': ('unlabeled', 'idle', 'fill', 'wash', 'rinse', 'drain', 'spin', 'finished'),
    },
    'dryer': {
        'display_name': 'Dryer',
        'labels': ('unlabeled', 'idle', 'tumble', 'heat', 'cooldown', 'finished'),
    },
}


def profile(appliance_type):
    # Only washer and dryer models are supported by this appliance monitor.
    try:
        return PROFILES[appliance_type]
    except KeyError as error:
        raise ValueError(f'Unsupported appliance: {appliance_type}') from error
