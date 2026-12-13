"""Use a smaller Agg canvas for tests unless the caller explicitly selects a DPI."""
import os


def pytest_configure(config):
    os.environ.setdefault("STRUDS_DPI", "72")
