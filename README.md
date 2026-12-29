# Reinforcement-curve-fever
Using reinforcement learning to play curve fever through a DQN with Tensorflow.

## Setup

Install [uv](https://docs.astral.sh/uv/) and run `uv sync`. It installs Python 3.13 and the
versions in `uv.lock`. The TensorFlow package is about 240 MB on macOS and 640 MB on Linux x86_64.
TensorFlow has no current build for Intel Macs.

## Commands

Run them from the repository folder. To use another folder for the data, set `KERAVIS_ROOT`.

| Command | What it does |
| --- | --- |
| `uv run keravis train` | Trains the network while it plays. Escape stops it. |
| `uv run keravis play` | Plays with random moves. Ctrl+C stops it. |
| `uv run keravis scatter` | Writes `data.json` from the rounds in `game_data`. |
| `uv run keravis serve` | Serves the visualization on http://127.0.0.1:5000. |
| `uv run tensorboard --logdir logs` | Shows the training statistics. |

`train` and `play` take `--steps N` to stop after N steps. To run them without a display, set
`SDL_VIDEODRIVER=dummy`.

Training starts from the newest checkpoint in `saved_networks/tf2`, or from the TensorFlow 1
checkpoint in `saved_networks` when there is none.

## Tests

`uv run pytest` needs no camera and no display.

More documentation: [docs/README.md](docs/README.md).
