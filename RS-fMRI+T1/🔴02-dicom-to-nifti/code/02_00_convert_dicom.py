"""Convert selected ADNI DICOM series to participant NIfTI/JSON folders."""
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._study import STEP2_DIR, bids_state_dir, parser, run, stage_folder

convert_images = import_module('🔴02-dicom-to-nifti.code._02_03_convert_dicom').convert_images


def participant_folders(args):
    output = (args.nifti_dir or args.study / STEP2_DIR).expanduser().resolve()
    state = 'metadata' if output == args.study / STEP2_DIR else bids_state_dir(args.study).name
    with stage_folder(args.study, state):
        selection = args.selection or args.study / '01-selection/images/07.run-manifest.json'
        convert_images(args, output, selection.expanduser().resolve())


def main():
    cli = parser(__doc__)
    cli.add_argument('nifti_dir', metavar='NIFTI_DIR', nargs='?', type=Path,
                     help=f'NIfTI output folder (default: study/{STEP2_DIR})')
    cli.add_argument('--dicom', type=Path, help='Extracted DICOM root (default: study/LONI_download/sourcedata)')
    cli.add_argument('--selection', type=Path, help='Existing selection receipt')
    cli.set_defaults(action='nifti')
    args = cli.parse_intermixed_args()
    run(cli, participant_folders, args=args, stage='02-dicom-to-nifti')


if __name__ == '__main__':
    main()
