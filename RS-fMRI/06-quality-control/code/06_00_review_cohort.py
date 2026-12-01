"""Compute cohort flags, finalize QC or assess clinical eligibility."""
from pathlib import Path
from runpy import run_path


def main():
    runner = Path(__file__).resolve().parents[2] / "03-preprocessing/code/sessionwise_preprocessing/03_01_imaging.py"
    run_path(str(runner))["main"](('iqms', 'finalize', 'clinical'), description=__doc__)


if __name__ == "__main__":
    main()
