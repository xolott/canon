from math import isfinite


def valid_edit_length(distance):
    """Minimum world-space length for creating or moving a measurement."""
    return isfinite(distance) and distance >= 1e-6
