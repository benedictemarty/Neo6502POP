import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

# L'émulateur tourne sans fenêtre : elle prenait le focus à chaque test. NEO_SHOW=1 la montre.
# Hérité par les sous-processus ; tools/play.py n'est pas concerné. roomtest_run.run applique le
# même réglage aux essais lancés hors de pytest.
import os

if not os.environ.get("NEO_SHOW"):
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"

