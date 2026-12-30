"""Convert selected ADNI DICOM series to participant NIfTI/JSON folders."""
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._console import terminal
from support.start._events import ExecutionEvents
from support.start._step_paths import check_conversion_output, default_folder, step_path
from support.start._study import STEP2_DIR, bids_state_dir, parser, run, stage_folder

convert_images = import_module('🔴02-dicom-to-nifti.code._02_03_convert_dicom').convert_images


def participant_folders(args):
    output = (args.nifti_dir or default_folder(args.study, 'Step02')).expanduser().absolute()
    state = bids_state_dir(args.study, output=output)
    with stage_folder(args.study, state.name):
        check_conversion_output(args.study, 'Step02', output)
        selection = args.selection or step_path(args.study, 'Step01') / 'images/07.run-manifest.json'
        convert_images(args, output.resolve(), selection.expanduser().resolve())


def main():
    cli = parser(__doc__)
    cli.add_argument('nifti_dir', metavar='NIFTI_DIR', nargs='?', type=Path,
                     help=f'New NIfTI output folder (default: study/{STEP2_DIR})')
    cli.add_argument('--dicom', type=Path, help='Extracted DICOM root (default: study/02-sourcedata or the existing download folder)')
    cli.add_argument('--selection', type=Path,
                     help='Step 1 manifest (default: images/07.run-manifest.json in the selection folder)')
    cli.set_defaults(action='nifti')
    args = cli.parse_intermixed_args()
    args.events = ExecutionEvents(console=terminal(step=2))
    try:
        run(cli, participant_folders, args=args, stage='02-dicom-to-nifti')
    except KeyboardInterrupt:
        args.events.emit('cancelled', 'DICOM conversion interrupted')
        raise
    except (Exception, SystemExit):
        args.events.emit('error', 'DICOM conversion failed')
        raise
    args.events.finish()


if __name__ == '__main__':
    main()
