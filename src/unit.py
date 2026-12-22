import bpy

# Metres per display unit, with Blender's labels for fixed length settings.
_LENGTHS = {
    'KILOMETERS': (1000, 'km'), 'METERS': (1, 'm'),
    'CENTIMETERS': (0.01, 'cm'), 'MILLIMETERS': (0.001, 'mm'),
    'MICROMETERS': (1e-6, 'µm'), 'MILES': (1609.344, 'mi'),
    'FEET': (0.3048, 'ft'), 'INCHES': (0.0254, 'in'), 'THOU': (0.0000254, 'thou'),
}


def input_distance(text, units):
    if not text:
        return None
    if text in {'-', '.', '-.'}:
        raise ValueError("Enter a distance")
    value = float(text)
    if units.system == 'NONE':
        return value
    default = 'FEET' if units.system == 'IMPERIAL' else 'METERS'
    factor, _ = _LENGTHS.get(units.length_unit, _LENGTHS[default])
    return value * factor / units.scale_length


def unit_to_text(value):
    units = bpy.context.scene.unit_settings
    if units.system == 'NONE':
        return f"{value:.3f}"
    metres = value * units.scale_length
    if units.length_unit in _LENGTHS:
        factor, suffix = _LENGTHS[units.length_unit]
        return f"{metres / factor:.6g} {suffix}"
    return bpy.utils.units.to_string(units.system, 'LENGTH', metres, precision=3)
