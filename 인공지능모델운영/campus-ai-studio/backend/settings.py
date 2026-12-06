from dataclasses import dataclass, field
from os import getenv
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class GeminiConfig:
    api_key: str = field(repr=False)
    model: str = 'gemini-3.1-flash-lite'

    @classmethod
    def from_environment(cls) -> 'GeminiConfig':
        load_dotenv(Path(__file__).resolve().parents[1] / '.env')
        return cls(
            api_key=getenv('GEMINI_API_KEY', '').strip(),
            model=getenv('GEMINI_MODEL', '').strip() or cls.model,
        )
