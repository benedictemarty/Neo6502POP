"""US-088 : pause et sortie du jeu, avec de vraies frappes dans un écran virtuel (Xvfb)."""
import os
import shutil
import subprocess
import time

import pytest

import play
import run_neo

NEO = run_neo.neo_binary()
TOOLS = ("64tass", "xvfb-run", "xdotool")
pytestmark = pytest.mark.skipif(NEO is None or not all(map(shutil.which, TOOLS)),
                                reason="émulateur Trinity, 64tass, xvfb-run ou xdotool absent")


@pytest.fixture(scope="module")
def game(tmp_path_factory):
    out = tmp_path_factory.mktemp("pause")
    return play.build(out)


def quits_after(game, *keys):
    """Frappe KEYS dans le jeu ; vrai si le programme se termine de lui-même."""
    script = ('"$0" "$1" > /dev/null 2>&1 & pid=$!; sleep 6; '
              'win=$(xdotool search --pid $pid | tail -1); xdotool windowfocus $win; sleep 0.5; '
              'for k in $KEYS; do xdotool keydown $k; sleep 0.15; xdotool keyup $k; sleep 0.6; done; '
              'sleep 2; if kill -0 $pid 2>/dev/null; then kill $pid; wait $pid; echo RUNNING; '
              'else echo ENDED; fi')
    env = {k: v for k, v in os.environ.items() if k != "NEO_NO_HOST_INPUT"}
    env.update(SDL_VIDEODRIVER="x11", SDL_AUDIODRIVER="dummy", KEYS=" ".join(keys))
    env.pop("WAYLAND_DISPLAY", None)
    r = subprocess.run(["xvfb-run", "-a", "sh", "-c", script, str(NEO), game.name],
                       cwd=game.parent, env=env, capture_output=True, text=True, timeout=120)
    assert r.stdout.strip() in ("RUNNING", "ENDED"), r.stdout + r.stderr
    return r.stdout.strip() == "ENDED"


def test_q_quits_during_the_pause(game):
    assert quits_after(game, "Return", "q")


def test_q_does_nothing_without_a_pause(game):
    assert not quits_after(game, "q")


def test_enter_resumes_the_game(game):
    assert not quits_after(game, "Return", "Return", "q")
    assert quits_after(game, "Return", "Return", "Return", "q")
