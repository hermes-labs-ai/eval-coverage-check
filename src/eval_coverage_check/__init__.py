"""Local coverage checks. Share only summary, since details contains case IDs."""

from ._version import VERSION as __version__
from .api import check, check_inspect, check_pair
from .core import InputError, audit

__all__ = ["InputError", "__version__", "audit", "check", "check_inspect", "check_pair"]
