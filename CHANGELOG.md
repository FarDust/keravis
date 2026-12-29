# Changelog

Versions follow [Semantic Versioning](https://semver.org).

## 2.0.0 - 2026-12-29

### Changed

- The project runs on Python 3.12 and 3.13, TensorFlow 2.22, OpenCV 5.1 and pygame 2.6.
- `pyproject.toml` and `uv.lock` replace `Pipfile`, `Pipfile.lock`, `new_pipfile` and
  `requirements.txt`.
- The scripts are now the commands `keravis train`, `play`, `serve` and `scatter`.
- New checkpoints go to `saved_networks/tf2`. The TensorFlow 1 checkpoints still load.
  Their numbers continue from the loaded checkpoint, so a new run no longer replaces earlier ones.
- The web page files moved to `src/keravis/web`.
- TensorBoard statistics are named after the layer, for example `conv1/kernel/mean`.

### Added

- `--steps` for `train` and `play`, and `KERAVIS_ROOT` for the data folder.
- Tests, including one that compares the new network with the saved TensorFlow 1 graph.

### Fixed

- The random player no longer stops on its first step.
- `scatter` no longer stops on `game_data/.keep`.
- Training no longer adds nodes to the TensorFlow graph on every step.
