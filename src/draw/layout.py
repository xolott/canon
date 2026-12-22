"""Screen-space layout for the distance readout."""
from math import hypot


def label_origin(a, b, size, viewport, gap):
    """Keep the text box clear of the projected ruler, independent of endpoint order."""
    width, height = size
    half_w, half_h = width / 2, height / 2
    x, y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = hypot(dx, dy)
    if length < 1:
        return x - half_w, y - height - gap

    # Start below a horizontal span and slide toward the downhill corner
    # of the label as the span tilts. Clear the entire box, including padding.
    nx, ny = abs(dy) / length, abs(dx) / length
    side = -1 if dx * dy < 0 else 1
    shift = min(half_w, nx * (half_w + half_h))
    clearance = (half_w - shift) * nx + half_h * ny + gap
    offset_x = side * (shift + nx * clearance)
    offset_y = -ny * clearance

    def position(sign):
        return x + sign * offset_x - half_w, y + sign * offset_y - half_h

    def overflow(origin):
        left, bottom = origin
        return (max(0, -left) + max(0, -bottom)
                + max(0, left + width - viewport[0])
                + max(0, bottom + height - viewport[1]))

    return min(position(1), position(-1), key=overflow)
