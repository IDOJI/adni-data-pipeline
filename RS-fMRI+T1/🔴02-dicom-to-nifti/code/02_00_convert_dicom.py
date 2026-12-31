"""Convert selected ADNI DICOM series to participant NIfTI/JSON folders."""
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._console import terminal
from support.start._events import ExecutionEvents
from support.start._step_paths import check_conversion_output, default_folder, selected_data, study_lock
from support.start._study import STEP2_DIR, parser, run

convert_images = import_module('🔴02-dicom-to-nifti.code._02_03_convert_dicom').convert_images


def participant_folders(args):
    output = (args.nifti_dir or default_folder(args.study, 'Step02')).expanduser().absolute()
    with study_lock(args.study):
        check_conversion_output(args.study, 'Step02', output)
        selection = args.selection or selected_data(args.study) / '07.run-manifest.json'
        convert_images(args, output.resolve(), selection.expanduser().resolve())


def main():
    cli = parser(__doc__)
    cli.add_argument('nifti_dir', metavar='NIFTI_DIR', nargs='?', type=Path,
                     help=f'New NIfTI output folder (default: study/{STEP2_DIR})')
    cli.add_argument('--dicom', type=Path, help='Extracted DICOM root (default: Step01_selection/3.downloaded-dcm)')
    cli.add_argument('--selection', type=Path,
                     help='Step 1 manifest (default: 2.selected-data/07.run-manifest.json in the selection folder)')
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
