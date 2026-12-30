"""Copy Step 2 images to BIDS and add study fields to the new JSON sidecars."""
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._events import Cancelled, ExecutionEvents
from support.start._step_paths import check_conversion_output, default_folder, study_folders
from support.start._study import STEP2_DIR, STEP2_DIRS, STEP3_DIR, bids_state_dir, parser, run, stage_folder

source = import_module('🔴03-bids.code._02_25_original_to_bids')


def input_folder(study, explicit):
    if explicit:
        return explicit.expanduser().absolute()
    candidates = [study, *(study / name for name in STEP2_DIRS), study / 'nifti_from_dicom']
    roots = [root for root in candidates if source.has_participants(root)]
    if len(roots) > 1:
        raise ValueError('Participant folders found in multiple input locations. Specify NIFTI_DIR.')
    if roots:
        return roots[0]
    return study / STEP2_DIR


def bids(args):
    if args.events.run_id is not None:
        args.errors.run_id = args.events.run_id
    args.events.run_id = args.errors.run_id
    args.events.checkpoint()
    study = args.study
    original = input_folder(study, args.nifti_dir)
    destination = args.bids.expanduser().absolute() if args.bids else None
    if destination is None:
        # A custom input folder does not change an existing study's legacy BIDS layout.
        numbered = original.parent == study and original.name != 'nifti_from_dicom'
        if numbered and (study / '02-bids').is_dir():
            numbered = bids_state_dir(study) == study_folders(study).metadata
        destination = default_folder(study, 'Step03') if numbered else study / 'bids'
    state = bids_state_dir(study, output=destination)
    with stage_folder(study, state.name):
        check_conversion_output(study, 'Step03', destination)
        count, folder = source.copy_to_bids(study, original, destination, events=args.events,
                                            max_pair_days=args.max_pair_days)
        if args.events.console is None:
            print(f'Copied {count} acquisitions into {destination}. See {folder}/sub-<id>/sub-<id>_mapping.json')


def main():
    cli = parser(__doc__)
    cli.set_defaults(action='convert')
    cli.add_argument('nifti_dir', metavar='NIFTI_DIR', nargs='?', type=Path,
                     help=f'Step 2 output path containing participant folders (default: study/{STEP2_DIR} '
                          'or a recognized earlier layout)')
    cli.add_argument('--bids', type=Path,
                     help=f'New or empty BIDS folder (default: study/{STEP3_DIR} for Step 2 inputs)')
    cli.add_argument('--max-pair-days', type=int, default=source.MAX_PAIR_DAYS,
                     help='Maximum absolute EPI–T1w date gap without a verified mapping (default: 28 days)')
    args = cli.parse_intermixed_args()
    if args.max_pair_days < 0:
        cli.error('--max-pair-days must be nonnegative.')
    if str(args.nifti_dir) in ('original', 'nifti', 'convert', 'bind') and not args.nifti_dir.is_dir():
        cli.error('Step 3 takes the study folder and optionally a NIfTI directory.')
    try:
        args.events = ExecutionEvents.from_environment()
    except (ValueError, OverflowError, OSError) as exc:
        cli.error(str(exc))

    def convert(args):
        try:
            bids(args)
        except Exception as exc:
            args.events.emit('error', str(exc))
            raise

    try:
        run(cli, convert, args=args, stage='03-bids')
    except Cancelled:
        args.events.emit('cancelled', 'Stopped before publication')
        raise
    except SystemExit as exc:
        if exc.code == 2:
            args.events.emit('error', 'Invalid study path')
        raise
    args.events.finish()


if __name__ == '__main__':
    main()
