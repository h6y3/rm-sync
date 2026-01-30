from pathlib import Path
from typing import Optional, List
from pydantic import BaseModel, Field, field_validator
import yaml
import os

class StorageConfig(BaseModel):
    root_path: Path = Path("~/RemarkableBackup").expanduser()
    backup_raw: bool = True
    keep_deleted: bool = False

class ConversionConfig(BaseModel):
    enabled: bool = True
    format: str = "pdf"
    template_opacity: float = 0.5
    
    @field_validator("format")
    def validate_format(cls, v: str) -> str:
        if v.lower() not in ("pdf", "svg"):
            raise ValueError("Conversion format must be 'pdf' or 'svg'")
        return v.lower()

class SyncConfig(BaseModel):
    interval: int = 3600
    workers: int = 4

class DependenciesConfig(BaseModel):
    rmapi_path: str = "auto"
    inkscape_path: str = "auto"

class Settings(BaseModel):
    storage: StorageConfig = Field(default_factory=StorageConfig)
    conversion: ConversionConfig = Field(default_factory=ConversionConfig)
    sync: SyncConfig = Field(default_factory=SyncConfig)
    dependencies: DependenciesConfig = Field(default_factory=DependenciesConfig)

    @classmethod
    def load(cls, config_path: Optional[Path] = None) -> "Settings":
        """Load settings from a YAML file."""
        if config_path is None:
            config_path = Path("~/.config/rm-sync/config.yaml").expanduser()
        
        if not config_path.exists():
            return cls()

        try:
            with open(config_path, "r") as f:
                data = yaml.safe_load(f) or {}
                # Handle nested updates properly if needed, but Pydantic handles dict deeply
                return cls.model_validate(data)
        except Exception as e:
            # Fallback or log? For now, return default with warning if CLI handles it
            print(f"Warning: Failed to load config from {config_path}: {e}")
            return cls()

    def save(self, config_path: Optional[Path] = None) -> None:
        """Save current settings to a YAML file."""
        if config_path is None:
            config_path = Path("~/.config/rm-sync/config.yaml").expanduser()
            
        config_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(config_path, "w") as f:
            yaml.dump(self.model_dump(), f)
