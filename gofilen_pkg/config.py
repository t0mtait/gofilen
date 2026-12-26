"""Configuration management for gofilen."""

import argparse
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Config:
    """Application configuration."""
    dir: str      # Filen mount directory
    model: str    # Ollama model name
    ollama_url: str  # Ollama API base URL

    @classmethod
    def default(cls) -> "Config":
        """Create config with default values."""
        home = Path.home()
        return cls(
            dir=str(home / "filen"),
            model="llama3.2",
            ollama_url="http://localhost:11434",
        )

    @classmethod
    def from_args(cls) -> "Config":
        """Parse CLI arguments and return config."""
        parser = argparse.ArgumentParser(
            description="Interactive chat for your Filen cloud drive"
        )
        
        cfg = cls.default()
        parser.add_argument(
            "--dir",
            default=cfg.dir,
            help="Filen mount directory (default: ~/filen)",
        )
        parser.add_argument(
            "--model",
            default=cfg.model,
            help="Ollama model name (default: llama3.2)",
        )
        parser.add_argument(
            "--ollama",
            default=cfg.ollama_url,
            help="Ollama API base URL (default: http://localhost:11434)",
        )
        
        args = parser.parse_args()
        return cls(
            dir=args.dir,
            model=args.model,
            ollama_url=args.ollama,
        )
