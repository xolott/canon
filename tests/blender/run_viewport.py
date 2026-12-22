"""Run the interactive check with a deadline, including timer callback errors."""
import os
import subprocess
import tempfile
import sys
from pathlib import Path


def run(directory):
    return subprocess.run(
        [sys.argv[1], '--factory-startup', '--enable-event-simulate',
         '--python-exit-code', '1', '--python', str(Path(__file__).with_name('viewport.py'))],
        env={**os.environ, 'TMPDIR': directory, 'TMP': directory, 'TEMP': directory},
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30,
    )


try:
    with tempfile.TemporaryDirectory() as directory:
        result = run(directory)
except subprocess.TimeoutExpired as exc:
    print((exc.stdout or b'').decode(errors='replace'))
    sys.exit('Blender viewport checks exceeded 30 seconds')
print(result.stdout)
result.check_returncode()
if 'Traceback (most recent call last)' in result.stdout:
    sys.exit('Blender reported a Python exception')
if 'Canon viewport checks passed' not in result.stdout:
    sys.exit('Blender exited before completing viewport checks')
