"""Location of the compiled Sonic-specific Vita loader and external game data."""
from pathlib import Path

PREFIX = 'stt/game/'
RUNTIME = Path(__file__).resolve().parent / 'vendor' / 'stt-loader.bin'
