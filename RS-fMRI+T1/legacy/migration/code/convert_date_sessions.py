"""Reproduce historical date-based sessions without updating current study handoffs."""
import argparse
from importlib import import_module
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('nifti_dir', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--selection', type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    source = import_module('🔴03-bids.code._02_25_original_to_bids')
    selection = args.selection.resolve(strict=True) if args.selection else None
    done, total = source.convert_original_to_bids(selection, args.nifti_dir.resolve(), args.destination.resolve())
    if done != total:
        parser.error('Incomplete conversion. Review the conversion audit.')


if __name__ == '__main__':
    main()
