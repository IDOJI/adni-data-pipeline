"""Check the current study layout without creating aliases or changing the checkout."""
from pathlib import Path
import sys


def setup(root: Path) -> int:
    overview = root / '🔴04-preprocessing-fMRIPrep/README.md'
    if overview.resolve() != overview or not overview.is_file():
        raise ValueError(f'Missing or redirected study path: {overview}')
    for directory in ('🔴00-installation', '🔴01-selection', '🔴02-dicom-to-nifti', '🔴03-bids',
                      '🔴04-preprocessing-fMRIPrep/a-preparation', '🔴04-preprocessing-fMRIPrep/b-preprocessing',
                      '🔴05-postprocessing-XCP-D', '🔴06-archive-merge', '🔴07-quality-control',
                      '🔴08-export', '🔴09-harmonization'):
        for name in ('code', 'docs', 'README.md'):
            path = root / directory / name
            correct_type = path.is_file() if name == 'README.md' else path.is_dir()
            if path.resolve() != path or not correct_type:
                raise ValueError(f'Missing or redirected study path: {path}')
    return 0


def main():
    try:
        setup(Path(__file__).resolve().parents[2])
    except (OSError, ValueError) as error:
        sys.exit(f'RS-fMRI+T1 layout: {error}')
    print('RS-fMRI+T1 study directories verified.')


if __name__ == '__main__':
    main()
