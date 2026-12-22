BLENDER ?= /Applications/Blender.app/Contents/MacOS/Blender
PYTHON ?= .venv/bin/python

.PHONY: build test test-unit test-blender

build:
	"$(BLENDER)" --command extension build --source-dir src

test: test-unit test-blender

test-unit:
	PYTHONPATH=src "$(PYTHON)" -m unittest discover -s tests/unit

test-blender:
	"$(BLENDER)" --background --factory-startup --python-exit-code 1 --python tests/blender/smoke.py

.PHONY: test-viewport
test-viewport:
	"$(PYTHON)" tests/blender/run_viewport.py "$(BLENDER)"
