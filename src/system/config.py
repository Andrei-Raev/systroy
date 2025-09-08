__all__ = ["settings"]

from pathlib import Path
from typing import Optional

from pydantic import BaseModel, model_validator
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
    PydanticBaseSettingsSource,
    PyprojectTomlConfigSettingsSource,
    JsonConfigSettingsSource,
)

PROJECT_DIR = Path(__file__).parent.parent.parent


class Contact(BaseModel):
    name: str
    email: str


class AppData(BaseSettings):
    name: str
    version: str
    description: str
    authors: list[Contact]

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (
            PyprojectTomlConfigSettingsSource(
                settings_cls, PROJECT_DIR / "pyproject.toml"
            ),
            init_settings,
            env_settings,
            dotenv_settings,
            file_secret_settings,
        )

    model_config = SettingsConfigDict(
        pyproject_toml_table_header=("project",),
        extra="ignore",
    )


class PathsSettings(BaseSettings):
    project_dir: Path = PROJECT_DIR
    log_dir: Path = PROJECT_DIR / "logs"
    data_dir: Path = PROJECT_DIR / "data"
    static_dir: Path = PROJECT_DIR / "static"

    @model_validator(mode="after")
    def validate_paths(self) -> "PathsSettings":
        if not self.log_dir.exists():
            self.log_dir.mkdir(parents=True, exist_ok=True)

        if not self.data_dir.exists():
            self.data_dir.mkdir(parents=True, exist_ok=True)
        
        if not self.static_dir.exists():
            self.static_dir.mkdir(parents=True, exist_ok=True)
            
        return self


class Settings(BaseSettings):
    debug: bool = False
    project: AppData = AppData()  # type: ignore[call-arg]
    paths: PathsSettings = PathsSettings()  # type: ignore[call-arg]

    model_config = SettingsConfigDict(
        env_file=PROJECT_DIR / ".env",
        env_file_encoding="utf-8",
        env_prefix="APP_",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()  # type: ignore


if __name__ == "__main__":
    from pprint import pprint

    pprint(settings.model_dump())
