import keras

ACTIONS = 3


def _weights():
    return {
        "kernel_initializer": keras.initializers.TruncatedNormal(stddev=0.01),
        "bias_initializer": keras.initializers.Constant(0.01),
    }


def _conv2d(filters, size, stride, name):
    return keras.layers.Conv2D(
        filters,
        size,
        strides=stride,
        padding="same",
        activation="relu",
        data_format="channels_last",
        name=name,
        **_weights(),
    )


def create_network():
    """Build the Q-network.

    It takes a batch of four stacked 80x80 frames and returns every activation
    by name. "output" holds one Q value per action.
    """
    s = keras.Input((80, 80, 4), name="input")

    h_conv1 = _conv2d(32, 8, 4, "conv1")(s)
    h_pool1 = keras.layers.MaxPooling2D(
        2, strides=2, padding="same", data_format="channels_last", name="pool1"
    )(h_conv1)
    h_conv2 = _conv2d(64, 4, 2, "conv2")(h_pool1)
    h_conv3 = _conv2d(64, 3, 1, "conv3")(h_conv2)
    h_conv3_flat = keras.layers.Reshape((1600,), name="flat")(h_conv3)
    h_fc1 = keras.layers.Dense(512, activation="relu", name="fc1", **_weights())(
        h_conv3_flat
    )
    readout = keras.layers.Dense(ACTIONS, name="fc2", **_weights())(h_fc1)

    return keras.Model(
        s,
        {
            "conv1": h_conv1,
            "pool1": h_pool1,
            "conv2": h_conv2,
            "conv3": h_conv3,
            "output": readout,
        },
        name="curve_fever_dqn",
    )
