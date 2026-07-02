import json
import os
from pathlib import Path
from typing import Optional, Union

from ..models import SystemConfiguration


class ConfigLoader:
    DEFAULT_PATH = Path(__file__).resolve().parents[2] / "system_config.json"

    @classmethod
    def load(cls, file_path: Union[str, Path]) -> SystemConfiguration:
        path = Path(file_path)
        with path.open("r", encoding="utf-8") as config_file:
            data = json.load(config_file)
        return SystemConfiguration.model_validate(data)

    @classmethod
    def load_default(cls, file_path: Optional[Union[str, Path]] = None) -> SystemConfiguration:
        return cls.load(file_path or cls.DEFAULT_PATH)

    @classmethod
    def save(
        cls,
        config: SystemConfiguration,
        file_path: Optional[Union[str, Path]] = None,
    ) -> Path:
        path = Path(file_path or cls.DEFAULT_PATH)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = path.with_suffix(f"{path.suffix}.tmp")
        temporary_path.write_text(
            config.model_dump_json(indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary_path, path)
        return path
