import json
import random
from itertools import count
from typing import Annotated

import numpy as np
import typer
from pygame.math import Vector2 as Vec2
from rich.console import Console

from keravis.settings import Settings

app = typer.Typer(
    no_args_is_help=True, help="Deep Q-learning on a small Curve Fever game."
)
console = Console(soft_wrap=True)

Steps = Annotated[int | None, typer.Option(min=1, help="Stop after this many steps.")]


@app.command()
def play(steps: Steps = None):
    """Let a player that moves at random play the game."""
    from keravis.fever import Curve
    from keravis.game import Game

    game = Game(640, 480, Settings().game_data)
    game.curve = Curve(Vec2(100, 100))
    for _ in count() if steps is None else range(steps):
        game.step(np.eye(3)[random.randrange(3)])


@app.command()
def train(steps: Steps = None):
    """Train the network while it plays."""
    from keravis.train import train as run

    run(Settings(), steps)


@app.command()
def scatter():
    """Write data.json from the recorded games."""
    from keravis.scatter_data import collect_scores

    settings = Settings()
    scores = collect_scores(settings.game_data)
    path = settings.root / "data.json"
    path.write_text(json.dumps(scores))
    console.print(f"Wrote {len(scores['data'])} rounds to {path}")


@app.command()
def serve(port: int = 5000, debug: bool = True):
    """Serve the visualization page."""
    from keravis.server import create_app

    create_app(Settings()).run(port=port, debug=debug)
