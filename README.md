# Canon · Blender proportion guides

## Check an existing model

Choose **Proportion Guides** in Object Mode. Press **A** and click twice. Use Blender's magnet
and **Snapping → Affect → Move** to enable snapping for both clicks, handle drags, and **G**.
Choose **Vertex**, **Edge**, **Face**, or **Volume** in Blender's snapping popover.
Canon lists unsupported targets at the top of the viewport and ignores them. Any supported
targets selected alongside them remain active. Hold **Ctrl** to temporarily invert snapping.
With no target, placement uses the cursor's depth for the first point and the first point's
depth for the second. Samples stay fixed when the mesh changes.

Enable **Continuous Creation** to keep placing rulers. Esc cancels the unfinished ruler.

Click a line to select both ends or click a handle to select one. Shift-click toggles items.
Right-click for **Divide**, direct or world-axis distance, and **Flip Direction** on the last
selected ruler. The arrow shows direction and the dashed gap leads to the actual endpoint.

Drag a handle in the view plane or press **G** to move the selection. Use **X**, **Y**, or **Z**
for an axis, or Shift with that key for a plane. Type a signed distance in the scene's length
unit. Adaptive units use metres or feet. Confirm with Enter or left click, or cancel with Esc or
right click. **X** outside a move deletes the selected rulers.

## Tests

Run `make test` for Python and headless Blender tests. Run `make test-viewport` for the interactive workflow in a
disposable Blender window.
