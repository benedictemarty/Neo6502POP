"""Tests d'intégrité du projet Neo6502POP."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "upstream" / "Prince-of-Persia-Apple-II"
UPSTREAM_COMMIT = "25243550b6e1d035d7b51b5d7e5114a83ebcb5c0"
WARNING = (
    "⚠️ Avertissement : ce programme est un programme généré par Claude Code "
    "sous la supervision d'un être humain : il a été utilisé pour améliorer, "
    "développer, rendre compatible ou traduire ce logiciel."
)


def git(*args):
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout


def test_version_semver():
    assert re.fullmatch(r"\d+\.\d+\.\d+", (ROOT / "VERSION").read_text().strip())


def test_readme_contains_exact_warning():
    assert WARNING in (ROOT / "README.md").read_text(encoding="utf-8")


def test_readme_mentions_current_version():
    version = (ROOT / "VERSION").read_text().strip()
    assert f"`{version}`" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_local_only_docs_are_ignored():
    for name in ("CHANGELOG.md", "ROADMAP.md", "changelog.md", "roadmap.md"):
        # check-ignore renvoie 0 si le fichier est ignoré
        r = subprocess.run(["git", "check-ignore", "-q", name], cwd=ROOT)
        assert r.returncode == 0, f"{name} doit être ignoré par git"


def test_local_only_docs_are_not_tracked():
    tracked = git("ls-files").lower().splitlines()
    assert "changelog.md" not in tracked
    assert "roadmap.md" not in tracked


def test_no_ai_mention_outside_readme():
    """Seul le README peut mentionner Claude / Anthropic."""
    pattern = re.compile(r"claude|anthropic", re.IGNORECASE)
    offenders = []
    for rel in git("ls-files").splitlines():
        path = ROOT / rel
        if rel in ("README.md", "tests/test_project.py") or not path.is_file():
            continue
        try:
            if pattern.search(path.read_text(encoding="utf-8")):
                offenders.append(rel)
        except UnicodeDecodeError:
            pass
    assert not offenders, offenders


def test_upstream_submodule_pinned():
    head = subprocess.run(
        ["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    assert head == UPSTREAM_COMMIT


def test_upstream_layout():
    for d in ("01 POP Source/Source", "01 POP Source/Levels",
              "01 POP Source/Images", "02 POP Disk Routines", "04 Support"):
        assert (UPSTREAM / d).is_dir(), d


def test_upstream_levels_size():
    levels = sorted((UPSTREAM / "01 POP Source/Levels").glob("LEVEL*"))
    assert len(levels) == 15  # LEVEL0 .. LEVEL14
    for lvl in levels:
        assert lvl.stat().st_size == 2304, lvl.name


def test_upstream_main_sources_present():
    src = UPSTREAM / "01 POP Source/Source"
    for name in ("MASTER.S", "TOPCTRL.S", "HIRES.S", "GRAFIX.S", "CTRL.S",
                 "MOVER.S", "FRAMEADV.S", "SEQTABLE.S", "EQ.S", "GAMEEQ.S"):
        assert (src / name).is_file(), name


def test_agile_docs_present():
    for name in ("VISION.md", "BACKLOG.md", "DEFINITION_OF_DONE.md",
                 "SPRINT-01.md", "SPRINT-02.md", "SPRINT-03.md", "SPRINT-04.md", "SPRINT-05.md", "SPRINT-06.md"):
        assert (ROOT / "docs/agile" / name).is_file(), name


def test_adr_present():
    for name in ("ADR-001-chaine-assemblage.md", "ADR-002-architecture-rendu.md",
                 "ADR-003-modes-opacite.md", "ADR-004-images-sur-cle-usb.md"):
        assert (ROOT / "docs/adr" / name).is_file(), name
