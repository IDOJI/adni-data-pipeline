"""Sessionwise entry for new fixed-seed runs. Existing run.py remains immutable."""
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from support.workflow._seed_policy import session_backend

_backend = session_backend(__file__)


def __getattr__(name):
    return getattr(_backend, name)


def _sync_adapters():
    # Preserve the existing timing/logging/transport adapters used by local batches.
    for name in ('subprocess', 'dump'):
        if name in globals():
            setattr(_backend, name, globals()[name])


def run_stage(*args, **kwargs):
    _sync_adapters()
    return _backend.run_stage(*args, **kwargs)


def main(argv=None):
    _sync_adapters()
    return _backend.main(argv)


if __name__ == '__main__':
    main()
