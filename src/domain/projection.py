from math import dist
from .measurement import valid_edit_length


def projected_end(a, b, mode):
    """Project B onto the world axis through A, preserving the signed offset."""
    if mode == 'DIRECT':
        return tuple(b)
    index = ('X', 'Y', 'Z').index(mode)
    end = tuple(b[i] if i == index else a[i] for i in range(3))
    if not valid_edit_length(dist(a, end)):
        raise ValueError("Projection collapses this measurement")
    return end
