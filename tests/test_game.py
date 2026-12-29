import hashlib
import json
import random

import numpy as np
import pygame
import pytest

from keravis.fever import Curve
from keravis.game import Game

# Recorded from the code before the port, with OpenCV 3.4.18 and NumPy 1.26.
ORIGINAL_FRAMES = "0cba54fd56eea87ba0ca92da3048efa090bd3ba04532f33437e945e891f3845d"


def test_frames_match_the_original_code(tmp_path):
    random.seed(7)
    player = random.Random(11)
    game = Game(640, 480, tmp_path)
    digest = hashlib.sha256()
    crashes = []
    for step in range(1500):
        action = [0, 0, 0]
        action[player.randrange(3)] = 1
        frame, reward = game.step(action)
        digest.update(frame.tobytes())
        if reward:
            crashes.append((step, reward, game.latest_score))

    assert frame.shape == (80, 80)
    assert set(np.unique(frame)) == {0, 255}
    assert digest.hexdigest() == ORIGINAL_FRAMES
    assert crashes == [(1391, -1, 1331)]

    (record,) = tmp_path.glob("game_0_*.json")
    document = json.loads(record.read_text())
    assert document["round"] == 0
    assert document["best_score"] == len(document["history"]) == 1331


@pytest.mark.parametrize(
    "action, angle", [((1, 0, 0), 8), ((0, 1, 0), -8), ((0, 0, 1), 0)]
)
def test_actions_turn_the_curve(action, angle):
    curve = Curve(pygame.math.Vector2(50, 50))
    curve.update(action)
    assert curve.angle == angle
    assert curve.position.distance_to((50, 50)) == pytest.approx(1.5)


def test_curve_leaves_on_one_side_and_returns_on_the_other(tmp_path):
    game = Game(640, 480, tmp_path)
    game.curve.position = pygame.math.Vector2(641, 481)
    game.handle_off_screen()
    assert game.curve.position == (0, 0)
    game.curve.position = pygame.math.Vector2(-1, -1)
    game.handle_off_screen()
    assert game.curve.position == (640, 480)
