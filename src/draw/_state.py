previews = {}
handlers = []
selection = {}
point_overrides = {}


def view_key(context):
    return (
        context.scene.as_pointer(),
        context.region.as_pointer()
    )
