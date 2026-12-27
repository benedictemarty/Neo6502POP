"""US-088 : pause et sortie du jeu lancé seul, avec de vraies frappes."""
import pytest

import play
from clavier import needs_keys, type_keys

pytestmark = needs_keys


@pytest.fixture(scope="module")
def game(tmp_path_factory):
    return play.build(tmp_path_factory.mktemp("pause"))


def test_q_quits_during_the_pause(game):
    assert type_keys(game, "Return", "q")[0]


def test_q_does_nothing_without_a_pause(game):
    assert not type_keys(game, "q")[0]


def test_enter_resumes_the_game(game):
    assert not type_keys(game, "Return", "Return", "q")[0]
    assert type_keys(game, "Return", "Return", "Return", "q")[0]
