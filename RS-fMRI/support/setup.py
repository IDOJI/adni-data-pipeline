"""Set up command compatibility in a new checkout."""
from pathlib import Path
from runpy import run_path

_implementation = run_path(str(Path(__file__).with_name("00_00_setup.py")))
setup = _implementation["setup"]

if __name__ == "__main__":
    _implementation["main"]()
