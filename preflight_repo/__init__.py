"""Read-only checks for project instructions and documentation."""

from .checks import scan
from .context import compare, trace

__version__ = "0.2.0"
__all__ = ["scan", "trace", "compare"]
