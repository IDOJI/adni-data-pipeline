"""Run XCP-D on completed fMRIPrep derivatives."""
from pathlib import Path
from runpy import run_path


def main():
    runner = Path(__file__).resolve().parents[2] / "🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_01_imaging.py"
    run_path(str(runner))["main"](('postprocess',), description=__doc__)


if __name__ == "__main__":
    main()
