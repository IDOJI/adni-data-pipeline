"""Organize selected BOLD and T1w images into BIDS sessions."""
from importlib import import_module
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.pipeline._shared import read_json
from support.start._study import existing, parser, read_handoff, run, stage_folder

SELECTION_VERSION = import_module('🔴01-selection.code.image_selection._01_05_selection_identity').VERSION
_convert_dicom = import_module('🔴03-bids.code._02_03_convert_dicom')
EVIDENCE = _convert_dicom.EVIDENCE
convert_images = _convert_dicom.convert_images


def input_paths(args):
    nifti_dir = args.nifti_dir
    if not args.dicom and not nifti_dir:
        previous = read_handoff(args.study, nifti=True)
        if previous:
            nifti_dir = previous.root
    nifti_dir = (nifti_dir or args.study / 'nifti_from_dicom').expanduser().resolve()
    receipt = args.selection or args.study / '01-selection/images/07.run-manifest.json'
    if not args.selection and not receipt.is_file() and not args.dicom:
        manifest = nifti_dir / EVIDENCE / 'conversion.json'
        if manifest.is_file():
            receipt = existing(read_json(manifest)['selection'])
    return nifti_dir, receipt.expanduser().resolve()


def conversion_inputs(args, selection):
    if not selection.is_file() or read_json(selection).get('kind') != SELECTION_VERSION:
        raise ValueError('BIDS conversion requires the Step 1 Image ID mapping. Run Step 1 or supply its receipt with --selection.')
    return args.bids or args.study / 'bids', existing(selection)


def bids(args):
    with stage_folder(args.study, '02-bids'):
        nifti_dir, selection_path = input_paths(args)
        bids_root, receipt = conversion_inputs(args, selection_path)
        bids_root = bids_root.expanduser()
        if bids_root.is_symlink():
            raise ValueError('Conversion requires a new BIDS destination. Run Step 4A for an existing dataset.')
        convert_images(args, bids_root.resolve(), nifti_dir, receipt)


def main():
    cli = parser(__doc__)
    cli.set_defaults(action='convert')
    cli.add_argument('nifti_dir', metavar='NIFTI_DIR', nargs='?', type=Path,
                     help='Participant NIfTI input (default: study/nifti_from_dicom)')
    cli.add_argument('--selection', type=Path, help='Step 1 selection receipt')
    cli.add_argument('--dicom', type=Path, help='Extracted DICOM root for direct conversion')
    cli.add_argument('--bids', type=Path, help='New BIDS destination')
    args = cli.parse_intermixed_args()
    if str(args.nifti_dir) in ('original', 'nifti', 'convert', 'bind') and not args.nifti_dir.is_dir():
        cli.error('Step 3 takes the study folder and optionally a NIfTI directory. Run Step 4A to verify pairs.')
    if args.nifti_dir is not None and args.dicom:
        cli.error('Choose one conversion source: NIFTI_DIR or --dicom.')
    run(cli, bids, args=args, stage='03-bids')


if __name__ == '__main__':
    main()
