"""Shared fixtures and module loading for the test suite.

The application lives in a single script named ``yt-dlr-interactive.py``.
Its name contains hyphens and a ``.py`` suffix that make it impossible to
import with a normal ``import`` statement, so we load it explicitly via
``importlib`` and expose it as the ``ytdlr`` fixture / module.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parent.parent / "yt-dlr-interactive.py"


def load_module():
    """Load the yt-dlr-interactive.py script as an importable module."""
    spec = importlib.util.spec_from_file_location("ytdlr_interactive", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    # Register before executing so that dataclasses / pickling behave.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ytdlr_module = load_module()


@pytest.fixture
def ytdlr():
    """Return the loaded yt-dlr-interactive module."""
    return ytdlr_module
