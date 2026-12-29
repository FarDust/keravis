"""Saving and loading, as decided in docs/adr/tensorflow_2_port_adr.md."""

import math
from pathlib import Path

import numpy as np
import tensorflow as tf

NAME = "curve-fever-dqn"
MAX_TO_KEEP = 5


def import_tf1_checkpoint(path, network, optimizer):
    """Copy the weights and the Adam state of a TensorFlow 1 checkpoint."""
    reader = tf.train.load_checkpoint(str(path))
    state = {variable.path: variable for variable in optimizer.variables}

    for weight in network.trainable_variables:
        # Keras calls it "conv1/kernel"; the old graph called it "conv1_kernel".
        old_name = weight.path.replace("/", "_")
        slot = f"{optimizer.name}/{old_name}"
        weight.assign(reader.get_tensor(old_name))
        state[f"{slot}_momentum"].assign(reader.get_tensor(f"{old_name}/Adam"))
        state[f"{slot}_velocity"].assign(reader.get_tensor(f"{old_name}/Adam_1"))

    # TensorFlow 1 stored beta_2 ** (updates + 1) instead of the update count.
    beta2_power = max(
        float(reader.get_tensor("beta2_power")), float(np.finfo(np.float32).tiny)
    )
    updates = round(math.log(beta2_power) / math.log(optimizer.beta_2)) - 1
    optimizer.iterations.assign(updates)


class CheckpointStore:
    """Keeps new checkpoints apart from the TensorFlow 1 ones in the repository."""

    def __init__(self, directory, network, optimizer):
        self.directory = Path(directory)
        self.network = network
        self.optimizer = optimizer
        self.earlier_steps = 0
        self.checkpoint = tf.train.Checkpoint(network=network, optimizer=optimizer)
        self.manager = tf.train.CheckpointManager(
            self.checkpoint,
            str(self.directory / "tf2"),
            max_to_keep=MAX_TO_KEEP,
            checkpoint_name=NAME,
        )

    def restore(self):
        """Load the newest checkpoint and return its path, or None without one."""
        latest = self.manager.latest_checkpoint
        if latest:
            self.checkpoint.restore(latest).assert_existing_objects_matched()
        else:
            latest = tf.train.latest_checkpoint(str(self.directory))
            if latest:
                import_tf1_checkpoint(latest, self.network, self.optimizer)
        if latest:
            self.earlier_steps = int(latest.rpartition("-")[2])
        return latest

    def save(self, timestep):
        """Save under a number that continues from the restored checkpoint."""
        return self.manager.save(checkpoint_number=self.earlier_steps + timestep)
