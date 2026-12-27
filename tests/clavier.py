"""Vraies frappes dans l'émulateur, sur un écran virtuel (Xvfb) : tests du titre et de la pause."""
import os
import shutil
import subprocess

import pytest

import run_neo

NEO = run_neo.neo_binary()
needs_keys = pytest.mark.skipif(
    NEO is None or not all(map(shutil.which, ("64tass", "xvfb-run", "xdotool"))),
    reason="émulateur Trinity, 64tass, xvfb-run ou xdotool absent")
SCRIPT = """"$0" "$1" > /dev/null 2>&1 & pid=$!
sleep 5
win=$(xdotool search --pid $pid 2>/dev/null | tail -1)
[ -n "$win" ] && xdotool windowfocus $win
sleep 0.5
for k in $KEYS; do
  case $k in
    wait) sleep 3 ;;
    hold:*) xdotool keydown ${k#hold:}; sleep 1.2; xdotool keyup ${k#hold:}; sleep 0.3 ;;
    *) xdotool keydown $k; sleep 0.15; xdotool keyup $k; sleep 0.45 ;;
  esac
done
sleep 2
if kill -0 $pid 2>/dev/null; then kill $pid; wait $pid; echo RUNNING; else echo ENDED; fi
"""


def type_keys(program, *keys):
    """Frappe KEYS dans PROGRAM (« wait » : 3 s ; « hold:x » : x tenue). Renvoie (terminé de
    lui-même, image de la mémoire)."""
    dump = program.parent / "memory.dump"
    dump.unlink(missing_ok=True)
    env = {k: v for k, v in os.environ.items() if k not in ("NEO_NO_HOST_INPUT", "WAYLAND_DISPLAY")}
    env.update(SDL_VIDEODRIVER="x11", SDL_AUDIODRIVER="dummy", KEYS=" ".join(keys))
    r = subprocess.run(["xvfb-run", "-a", "sh", "-c", SCRIPT, str(NEO), program.name],
                       cwd=program.parent, env=env, capture_output=True, text=True, timeout=180)
    end = r.stdout.strip()
    assert end in ("RUNNING", "ENDED"), r.stdout + r.stderr
    return end == "ENDED", dump.read_bytes() if dump.exists() else b""
