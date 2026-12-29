import json

import numpy as np
import pytest
import tensorflow as tf
from typer.testing import CliRunner

from keravis import train as training
from keravis.checkpoints import CheckpointStore
from keravis.cli import app


@pytest.fixture
def run(tmp_path, monkeypatch):
    monkeypatch.setenv("KERAVIS_ROOT", str(tmp_path))

    def invoke(*arguments):
        return CliRunner().invoke(app, arguments, catch_exceptions=False)

    return invoke


def test_play(run):
    assert run("play", "--steps", "20").exit_code == 0


def test_train_saves_checkpoint_history_and_summaries(run, tmp_path, monkeypatch):
    # Learn soon, and let the first round end at once.
    monkeypatch.setattr(training, "OBSERVE", 960)
    crashes = iter([True])
    monkeypatch.setattr(
        "keravis.fever.Curve.check_collision",
        lambda curve: curve.timestep == 5 and next(crashes, False),
    )

    transitions = []
    learn = training.Learner.learn

    def record_and_learn(learner, minibatch):
        transitions.extend(minibatch)
        return learn(learner, minibatch)

    monkeypatch.setattr(training.Learner, "learn", record_and_learn)

    result = run("train", "--steps", "1000")

    assert result.exit_code == 0
    assert "No previous network weights found" in result.output
    assert "TIMESTEP 1000 | STATE explore" in result.output
    assert (tmp_path / "saved_networks/tf2/curve-fever-dqn-1000.index").exists()

    # One update for each of the steps 961 to 999.
    learner = training.Learner()
    CheckpointStore(
        tmp_path / "saved_networks", learner.network, learner.optimizer
    ).restore()
    assert learner.optimizer.iterations == 39

    # The next state is the new frame followed by the three latest old ones.
    for state, _, _, after in transitions:
        np.testing.assert_array_equal(after[:, :, 1:], state[:, :, :3])
    assert any(
        (after[:, :, 0] != state[:, :, 0]).any() for state, *_, after in transitions
    )

    (history,) = (tmp_path / "logs/history").glob("network-*.json")
    steps = json.loads(history.read_text())
    assert [step["timestep"] for step in steps] == [0, 1, 2, 3]
    assert np.shape(steps[0]["layer_31"]) == (1, 20, 20)
    assert len(steps[0]["action"]) == 3

    (events,) = (tmp_path / "logs").glob("events.out.tfevents.*")
    tags = {
        value.tag
        for event in tf.compat.v1.train.summary_iterator(str(events))
        for value in event.summary.value
    }
    assert {"conv1/kernel/mean", "fc2/bias/histogram", "input", "output"} <= tags

    assert "Successfully loaded" in run("train", "--steps", "1").output


def test_a_second_run_keeps_the_checkpoints_of_the_first(run, tmp_path, monkeypatch):
    monkeypatch.setattr(training, "OBSERVE", 998)
    checkpoints = tmp_path / "saved_networks/tf2"
    run("train", "--steps", "1000")
    first = (checkpoints / "curve-fever-dqn-1000.index").read_bytes()

    run("train", "--steps", "1000")

    assert (checkpoints / "curve-fever-dqn-1000.index").read_bytes() == first
    assert (checkpoints / "curve-fever-dqn-2000.index").exists()


def test_scatter_without_rounds(run, tmp_path):
    assert run("scatter").exit_code == 0
    assert json.loads((tmp_path / "data.json").read_text()) == {"data": []}


def test_scatter(run, tmp_path):
    games = tmp_path / "game_data"
    games.mkdir()
    (games / ".keep").touch()
    for number, (points, duration) in enumerate([(4, 2.5), (7, 2.0)]):
        (games / f"game_{number}.json").write_text(
            json.dumps(
                {"round": number, "history": [{}] * points, "timestamp": duration}
            )
        )

    assert run("scatter").exit_code == 0
    assert json.loads((tmp_path / "data.json").read_text()) == {
        "data": [
            {"score": 4, "timestamp": 0.5, "round": 0},
            {"score": 7, "timestamp": 0.0, "round": 1},
        ]
    }
