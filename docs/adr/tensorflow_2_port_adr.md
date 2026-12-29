# Port to Python 3.12+ and TensorFlow 2

Status: accepted, 2026-12-29

## Context

The project needed Python 3.6, which gets no security fixes, and TensorFlow 1.14, which has no
build for current Python versions. Three files listed the dependencies (`Pipfile`, `new_pipfile`
and `requirements.txt`), each with a different set. The repository holds two TensorFlow 1 checkpoints with their graphs.

## What the old code did

This was read from the code before the port. Where noted, the old files were also run.

- The game is 640x480. Actions 0, 1 and 2 are turn by +8 degrees, turn by -8 degrees and go
  straight. A collision gives reward -1, ends the round and writes it to `game_data`.
- A frame is shrunk to 80x80, turned grey and thresholded to 0 or 255. The network sees the last
  four frames.
- The network has three convolutions (32, 64 and 64 filters), one 2x2 pooling, a hidden layer of
  512 and three Q values. Adam uses a learning rate of 1e-6.
- The first 501 steps only collect experience. After that, each step trains on 32 random
  transitions, and epsilon falls from 1.0 to 0.5.
- The target adds the discounted next Q value even when the round ended.
- Every 1000 steps it saved a checkpoint and TensorBoard statistics. The step count starts at 0
  on every run, so a new run overwrote `curve-fever-dqn-1000`.
- `main.py` stopped on its first step with a `TypeError`, because it passed a number where the
  game expects a list. This was run.
- `scatter_data.py` stopped on the empty file `game_data/.keep`. This was run.
- The training loop added a summary node to the graph on every step and never wrote it, so the
  graph kept growing. `logs/log.csv` was opened but never written.

## Decision

- **One package.** The code is in `src/keravis` with one command, `keravis`. `pyproject.toml` and
  `uv.lock` are the only Python dependency files.
- **Python 3.12 and 3.13.** pygame 2.6.1 has no wheel for 3.14. `.python-version` selects 3.13.
- **OpenCV 5.1.** Its macOS wheels need macOS 15, while TensorFlow 2.22.1 needs macOS 12.
- **NumPy below 2.6.** TensorFlow 2.22.1 accepts 2.6 in its metadata, but importing it then fails
  with an `AttributeError`. Remove the cap when a TensorFlow release fixes this.
- **Keras layers and a `tf.function` training step** replace the graph and the session. Adam keeps
  the TensorFlow 1 epsilon of 1e-8, because the Keras default is 1e-7.
- **Old checkpoints still load.** `import_tf1_checkpoint` copies the weights and the Adam state.
- **New checkpoints go to `saved_networks/tf2`.** The newest five are kept. The two TensorFlow 1
  checkpoints are never overwritten or deleted. The step count still starts at 0 on every run, but
  the checkpoint number adds the number of the loaded checkpoint. A run that starts from the
  TensorFlow 1 checkpoint 2000 saves 3000 first.
- **`opencv-python-headless` replaces `opencv-contrib-python`.** Only `resize`, `cvtColor` and
  `threshold` are used. The headless package is smaller and needs no display libraries.
- **The image route draws without pyplot.** Its shared figure kept every earlier image, and its macOS
  window backend cannot be used from server threads.
- **The web page is part of the package**, in `src/keravis/web`. `KERAVIS_ROOT` moves only the data:
  `game_data`, `logs`, `saved_networks` and `data.json`.
- The learning rules, including the target at the end of a round, are unchanged.

## Alternatives

- `tf.compat.v1` with sessions would be a smaller change, but it keeps the project on an API that
  TensorFlow no longer develops.
- PyTorch would mean rewriting the training code instead of porting it.
- pygame-ce supports Python 3.14. It is a different package and nothing here needs 3.14 yet.

## Libraries added

| Library | Provider | GitHub stars | Licence | Why |
| --- | --- | --- | --- | --- |
| pydantic-settings | Pydantic | 1.5k | MIT | Data folder setting |
| Typer | FastAPI authors | 20k | MIT | Commands |
| Rich | Textualize | 58k | MIT | Terminal output |
| TensorBoard | TensorFlow | 7.2k | Apache-2.0 | `tf.summary` needs it, and TensorFlow no longer installs it |

Keras was already part of TensorFlow and is now listed because the code imports it.

## Consequences

- `python train.py`, `python main.py`, `python server.py` and `python scatter_data.py` are replaced
  by `keravis train`, `play`, `serve` and `scatter`.
- TensorBoard names changed, for example from `summaries/mean` to `conv1/kernel/mean`.
- TensorFlow 1 cannot read the new checkpoints.

## Verification

- `tests/test_network.py` runs the saved TensorFlow 1 graph and the new network on the same batch.
  Activations, Q values and loss agree, and so do all weights after three training steps.
- `tests/test_game.py` compares 1500 frames with a hash recorded from the old code on OpenCV
  3.4.18. OpenCV 5.1 gives the same frames.
