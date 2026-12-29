import json
import random
import sys
import time
from collections import deque
from itertools import count

import keras
import numpy as np
import pygame
import tensorflow as tf
from rich.console import Console

from keravis.checkpoints import CheckpointStore
from keravis.conv_net import ACTIONS, create_network
from keravis.game import Game
from keravis.settings import Settings

INITIAL_ESPSILON = 1.0
FINAL_ESPSILON = 0.5
OBSERVE = 500.0
EXPLORE = 500.0
REPLAY_MEMORY = 50000
BATCH_SIZE = 32
LR = 1e-6
GAMMA = 0.99

console = Console(soft_wrap=True)


def get_current_state(timestep):
    if timestep <= OBSERVE:
        return "observe"
    elif timestep > OBSERVE and timestep <= OBSERVE + EXPLORE:
        return "explore"
    else:
        return "train"


class Learner:
    """The Q-network with its optimizer."""

    def __init__(self):
        self.network = create_network()
        # TensorFlow 1 used this epsilon; the Keras default is 1e-7.
        self.optimizer = keras.optimizers.Adam(LR, epsilon=1e-8, name="adam")
        self.optimizer.build(self.network.trainable_variables)

    @tf.function(input_signature=[tf.TensorSpec([None, 80, 80, 4], tf.float32)])
    def predict(self, s):
        return self.network(s)

    @tf.function(
        input_signature=[
            tf.TensorSpec([None, 80, 80, 4], tf.float32),
            tf.TensorSpec([None, ACTIONS], tf.float32),
            tf.TensorSpec([None], tf.float32),
        ]
    )
    def train_step(self, s, a, y):
        with tf.GradientTape() as tape:
            readout = self.network(s, training=True)["output"]
            readout_action = tf.reduce_sum(readout * a, axis=1)
            cost = tf.reduce_mean(tf.square(y - readout_action))
        weights = self.network.trainable_variables
        self.optimizer.apply_gradients(zip(tape.gradient(cost, weights), weights))
        return cost

    def learn(self, minibatch):
        """Update the network from (state, action, reward, next state) tuples."""
        s_j, a, r, s_j1 = (np.array(x, np.float32) for x in zip(*minibatch))
        readout_j1 = self.predict(s_j1)["output"].numpy()
        return self.train_step(s_j, a, r + GAMMA * readout_j1.max(axis=1))


def write_summaries(learner, states, step):
    """Write the TensorBoard statistics of the weights and activations."""
    for weight in learner.network.trainable_variables:
        value = weight.numpy()
        with tf.name_scope(weight.path):
            tf.summary.scalar("mean", value.mean(), step)
            tf.summary.scalar("stddev", value.std(), step)
            tf.summary.scalar("max", value.max(), step)
            tf.summary.scalar("min", value.min(), step)
            tf.summary.histogram("histogram", value, step)
    tf.summary.histogram("input", states, step)
    for name, value in learner.predict(states).items():
        tf.summary.histogram(name, value, step)


def train(settings=None, steps=None):
    """Play and learn, forever or for the given number of steps."""
    settings = settings or Settings()
    settings.history.mkdir(parents=True, exist_ok=True)

    learner = Learner()
    game = Game(640, 480, settings.game_data)

    D = deque(maxlen=REPLAY_MEMORY)

    do_nothing = np.zeros(ACTIONS)
    do_nothing[0] = 1
    x_t, _ = game.step(do_nothing)
    s_t = np.stack((x_t, x_t, x_t, x_t), axis=2)

    store = CheckpointStore(settings.saved_networks, learner.network, learner.optimizer)
    restored = store.restore()
    if restored:
        console.print("Successfully loaded: ", restored)
    else:
        console.print("No previous network weights found")

    file_writer = tf.summary.create_file_writer(str(settings.logs))
    with file_writer.as_default(step=0):
        tf.summary.graph(learner.train_step.get_concrete_function().graph)

    epsilon = INITIAL_ESPSILON
    game_network = []
    for t in count() if steps is None else range(steps):
        for event in pygame.event.get():
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                sys.exit()

        activations = learner.predict(s_t[np.newaxis].astype(np.float32))
        readout_t = activations["output"].numpy()[0]
        result_conv_1 = activations["conv1"].numpy()

        a_t = np.zeros(ACTIONS)
        random_index = random.random()
        if random_index <= epsilon:
            console.print("This is a random action")
            action_index = random.randrange(ACTIONS)
        else:
            action_index = int(np.argmax(readout_t))
        a_t[action_index] = 1

        if epsilon > FINAL_ESPSILON and t > OBSERVE:
            epsilon -= (INITIAL_ESPSILON - FINAL_ESPSILON) / EXPLORE

        x_t1, r_t = game.step(a_t)
        record = time.time()
        if r_t == -1:
            path = settings.history / f"network-{int(record * 1e7)}.json"
            path.write_text(json.dumps(game_network))
            game_network = []

        x_t1 = np.reshape(x_t1, (80, 80, 1))
        s_t1 = np.append(x_t1, s_t[:, :, :3], axis=2)

        D.append((s_t, a_t, r_t, s_t1))

        if t > OBSERVE:
            minibatch = random.sample(D, BATCH_SIZE)
            learner.learn(minibatch)

        game_network.append(
            {
                "layer_0": result_conv_1[:, :, :, 0].tolist(),
                "layer_7": result_conv_1[:, :, :, 7].tolist(),
                "layer_15": result_conv_1[:, :, :, 15].tolist(),
                "layer_31": result_conv_1[:, :, :, 31].tolist(),
                "action": (
                    a_t.tolist() if random_index <= epsilon else readout_t.tolist()
                ),
                "score": int(game.latest_score),
                "q_max": float(np.max(readout_t)),
                "epsilon": float(epsilon),
                "timestep": int(t),
                "state": get_current_state(t),
                "reward": float(r_t),
                "timestampE7": int(record * 1e7),
            }
        )
        s_t = s_t1
        t += 1

        # save progress every 1000 iterations
        if t % 1000 == 0:
            store.save(t)
            with file_writer.as_default():
                states = np.array([d[0] for d in minibatch], np.float32)
                write_summaries(learner, states, t // 1000)
            file_writer.flush()

        if t % 10 == 0:
            console.print(
                "TIMESTEP {} | STATE {} | EPSILON {} | ACTION {} | REWARD {} | Q_MAX {}".format(
                    t,
                    get_current_state(t),
                    epsilon,
                    action_index,
                    r_t,
                    np.max(readout_t),
                )
            )
    file_writer.close()
