"""Convert selected ADNI DICOM series to participant NIfTI/JSON folders."""
from pathlib import Path
from runpy import run_path


def main():
    stages = Path(__file__).resolve().parents[2]
    entry = stages / '03-bids/code/02_00_prepare_bids.py'
    run_path(str(entry))['main'](action='nifti', description=__doc__)


if __name__ == '__main__':
    main()
