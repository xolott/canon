BLENDER = /Applications/Blender.app/Contents/MacOS/Blender

.PHONY: build

build:
	$(BLENDER) --command extension build --source-dir src