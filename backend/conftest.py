"""Lets pytest find the `app` package when run from the project root."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
