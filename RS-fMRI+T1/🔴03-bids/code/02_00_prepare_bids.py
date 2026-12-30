"""Copy Step 2 images to BIDS and add study fields to the new JSON sidecars."""
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._events import Cancelled, ExecutionEvents
from support.start._step_paths import check_conversion_output
from support.start._study import STEP2_DIR, STEP2_DIRS, STEP3_DIR, bids_state_dir, parser, read_handoff, run, stage_folder

source = import_module('🔴03-bids.code._02_25_original_to_bids')


def input_folder(study, explicit):
    if explicit:
        root = explicit.expanduser().absolute()
        read_handoff(study, nifti=True, pinned=str(root / source.EVIDENCE / 'conversion.json'))
        return root
    previous = read_handoff(study, nifti=True)
    # A verified local handoff identifies the folder selected by the last Step 2 command.
    if previous and previous.root.parent == study and (study / 'metadata/nifti.json').is_file():
        return previous.root
    candidates = [study, *(study / name for name in STEP2_DIRS), study / 'nifti_from_dicom']
    if previous and previous.root not in candidates:
        candidates.append(previous.root)
    roots = [root for root in candidates if source.has_participants(root)]
    if len(roots) > 1:
        raise ValueError('Participant folders found in multiple input locations. Specify NIFTI_DIR.')
    if roots:
        return roots[0]
    return previous.root if previous else study / STEP2_DIR


def bids(args):
    if args.events.run_id is not None:
        args.errors.run_id = args.events.run_id
    args.events.run_id = args.errors.run_id
    args.events.checkpoint()
    study = args.study
    destination = args.bids.expanduser().absolute() if args.bids else None
    state = bids_state_dir(study, output=destination)
    if (study / 'metadata').is_symlink():
        raise ValueError(f'Redirected study path: {study / "metadata"}')
    with stage_folder(study, state.name):
        original = input_folder(study, args.nifti_dir)
        if destination is None:
            default = STEP3_DIR if original.parent == study and state == study / 'metadata' else 'bids'
            destination = study / default
        check_conversion_output(study, 'Step03', destination)
        count, folder = source.copy_to_bids(study, original, destination, batch_id=args.batch_id, events=args.events)
        if args.events.console is None:
            print(f'Copied {count} acquisitions into {destination}. See {folder}/sub-<id>.json')


def main():
    cli = parser(__doc__)
    cli.set_defaults(action='convert')
    cli.add_argument('nifti_dir', metavar='NIFTI_DIR', nargs='?', type=Path,
                     help='Participant folders (auto-detected in the study or the recorded Step 2 output)')
    cli.add_argument('--bids', type=Path, help=f'BIDS destination (default: study/{STEP3_DIR} for Step 2 inputs)')
    cli.add_argument('--batch-id', help='Batch name recorded per session (defaults to the study folder name)')
    args = cli.parse_intermixed_args()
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
