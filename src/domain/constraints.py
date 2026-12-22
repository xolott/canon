from math import hypot, isfinite


def displacement(delta, axis=None, exclude=False, distance=None):
    """Constrain the original cursor delta. Signed axis input follows world axes."""
    if axis is not None:
        index = ('X', 'Y', 'Z').index(axis)
        if distance is not None and not exclude:
            delta = (1, 1, 1)
        delta = tuple(v if (i == index) != exclude else 0 for i, v in enumerate(delta))
    if distance is None:
        return tuple(delta)
    length = hypot(*delta)
    if not length or not isfinite(distance):
        raise ValueError("Choose a direction and a finite distance")
    return tuple(v / length * distance for v in delta)
