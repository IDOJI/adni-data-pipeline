"""Run intake, MRIQC and fMRIPrep for verified pairs."""
from pathlib import Path
from runpy import run_path


def main():
    runner = Path(__file__).resolve().parents[1] / "03-preprocessing/03_01_imaging.py"
    run_path(str(runner))["main"](('preprocess',), description=__doc__)


if __name__ == "__main__":
    main()
