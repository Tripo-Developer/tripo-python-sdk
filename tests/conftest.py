"""Pytest configuration for tripo3d tests."""

import os

# Prevent tripo3d.__init__ from spawning live network/DNS geo detection during test collection.
os.environ.setdefault("TRIPO_DISABLE_GEO_DETECTION", "1")
