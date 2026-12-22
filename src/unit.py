import bpy


def unit_to_text(value):
    context = bpy.context
    units = context.scene.unit_settings
    if units.system == 'NONE':
        return f"{value:.3f}"
    else:
        return bpy.utils.units.to_string(
            units.system, 'LENGTH', value * units.scale_length, precision=3
        )
