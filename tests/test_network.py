"""The TensorFlow 1 graph saved in the repository is the reference here."""

import shutil

import cv2
import numpy as np
import pytest
import tensorflow as tf

from keravis.checkpoints import CheckpointStore, import_tf1_checkpoint
from keravis.train import Learner

tf1 = tf.compat.v1


@pytest.fixture
def checkpoint(repository):
    return repository / "saved_networks" / "curve-fever-dqn-1000"


@pytest.fixture
def batch():
    rng = np.random.default_rng(3)
    s = (rng.random((8, 80, 80, 4)) < 0.1).astype(np.float32) * 255
    a = np.eye(3, dtype=np.float32)[rng.integers(0, 3, 8)]
    y = rng.normal(size=8).astype(np.float32)
    return s, a, y


def test_loads_the_saved_model_and_processes_one_image(repository, tmp_path):
    # Copy only the TensorFlow 1 files, so a local training run cannot interfere.
    for file in (repository / "saved_networks").glob("c*"):
        shutil.copy(file, tmp_path)
    learner = Learner()
    store = CheckpointStore(tmp_path, learner.network, learner.optimizer)
    assert store.restore().endswith("curve-fever-dqn-2000")
    assert store.save(1000).endswith("curve-fever-dqn-3000")

    image = cv2.imread(
        str(repository / "src/keravis/web/img/curve-image.jpg"), cv2.IMREAD_GRAYSCALE
    )
    _, frame = cv2.threshold(cv2.resize(image, (80, 80)), 1, 255, cv2.THRESH_BINARY)
    state = np.stack([frame] * 4, axis=2)[np.newaxis].astype(np.float32)
    activations = learner.predict(state)

    assert activations["conv1"].shape == (1, 20, 20, 32)
    assert activations["output"].shape == (1, 3)
    assert np.isfinite(activations["output"]).all()


def test_matches_the_tensorflow_1_graph(checkpoint, batch):
    s, a, y = batch
    weights = {}
    with tf.Graph().as_default() as graph, tf1.Session(graph=graph) as session:
        tf1.train.import_meta_graph(f"{checkpoint}.meta").restore(
            session, str(checkpoint)
        )
        feed = {"input:0": s, "Placeholder:0": a, "Placeholder_1:0": y}
        conv1, output, cost = session.run(["conv1:0", "add_4:0", "Mean:0"], feed)
        for _ in range(3):
            session.run("Adam", feed)
        for variable in tf1.trainable_variables():
            weights[variable.op.name] = session.run(variable)

    learner = Learner()
    import_tf1_checkpoint(checkpoint, learner.network, learner.optimizer)
    assert learner.optimizer.iterations == 499  # one update per step after step 500
    before = {w.path: w.numpy() for w in learner.network.trainable_variables}
    activations = learner.predict(s)
    np.testing.assert_allclose(activations["conv1"], conv1, rtol=1e-4, atol=1e-4)
    np.testing.assert_allclose(activations["output"], output, rtol=1e-4, atol=1e-4)

    assert float(learner.train_step(s, a, y)) == pytest.approx(cost, rel=1e-4)
    for _ in range(2):
        learner.train_step(s, a, y)
    for weight in learner.network.trainable_variables:
        expected = weights[weight.path.replace("/", "_")]
        assert not np.array_equal(weight.numpy(), before[weight.path])
        # Three updates move the weights by up to 1e-5.
        np.testing.assert_allclose(weight.numpy(), expected, rtol=0, atol=2e-8)


def test_new_checkpoint_keeps_the_training_state(tmp_path, batch):
    learner = Learner()
    learner.train_step(*batch)
    CheckpointStore(tmp_path, learner.network, learner.optimizer).save(1000)

    other = Learner()
    path = CheckpointStore(tmp_path, other.network, other.optimizer).restore()

    assert path.endswith("curve-fever-dqn-1000")
    assert other.optimizer.iterations == 1
    for mine, theirs in zip(
        learner.network.weights + learner.optimizer.variables,
        other.network.weights + other.optimizer.variables,
        strict=True,
    ):
        np.testing.assert_array_equal(mine, theirs)


def test_no_checkpoint(tmp_path):
    learner = Learner()
    store = CheckpointStore(tmp_path, learner.network, learner.optimizer)
    assert store.restore() is None


def test_learn_uses_the_best_next_q_value(monkeypatch):
    learner = Learner()
    seen = {}
    monkeypatch.setattr(
        learner, "train_step", lambda s, a, y: seen.update(s=s, a=a, y=y)
    )
    state = np.zeros((80, 80, 4), np.uint8)
    after = np.full((80, 80, 4), 255, np.uint8)
    learner.learn([(state, np.eye(3)[1], -1, after)] * 2)

    best = learner.predict(after[np.newaxis].astype(np.float32))["output"].numpy().max()
    np.testing.assert_allclose(seen["y"], [-1 + 0.99 * best] * 2, rtol=1e-5)
    np.testing.assert_array_equal(seen["a"], [[0, 1, 0]] * 2)
    assert seen["s"].shape == (2, 80, 80, 4)
