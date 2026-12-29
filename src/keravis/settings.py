from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Locations of the files the program reads and writes."""

    model_config = SettingsConfigDict(env_prefix="KERAVIS_")

    root: Path = Field(default_factory=Path.cwd)

    @property
    def game_data(self) -> Path:
        return self.root / "game_data"

    @property
    def logs(self) -> Path:
        return self.root / "logs"

    @property
    def history(self) -> Path:
        return self.logs / "history"

    @property
    def saved_networks(self) -> Path:
        return self.root / "saved_networks"
