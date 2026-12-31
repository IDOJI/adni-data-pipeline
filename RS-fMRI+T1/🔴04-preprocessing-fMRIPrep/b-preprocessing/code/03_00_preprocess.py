"""Run MRIQC and fMRIPrep using a matching Step 4A receipt or the Step 3 dataset."""
from contextlib import ExitStack
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from support.start._step_paths import processing_subject, processing_subjects, processing_path, step_path
from support.start._events import run_imaging
from support.start._study import parser, processing_folder
from support.start._imaging import resource_options


def process(args):
    runner = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.internal.sessionwise_preprocessing._03_01_imaging')
    public = step_path(args.study, args.step, args.step_dir)
    previous = processing_subjects(args.study, args.step, args.step_dir)
    if not previous and (processing_path(args.study, args.step, args.step_dir) != public
                         or public.name == '03-imaging' or (public / 'cohort.json').exists()):
        with processing_folder(args) as folder:
            runner.preprocess(args, folder)
        return
    # Keep the participant locks until the shared scheduler has drained its workers.
    with ExitStack() as locks:
        participants = []
        for ptid, selection in runner.participant_inputs(args, public, previous):
            with processing_subject(ptid):
                folder = locks.enter_context(processing_folder(args, track_subject=False))
            participants.append((folder, selection))
        runner.preprocess_batch(args, participants)


def main():
    cli = parser(__doc__, step='Step04B')
    cli.set_defaults(action='preprocess')
    cli.add_argument('--bids', type=Path, help='Step 3 BIDS directory (default: the only dataset in the study)')
    cli.add_argument('--binding', type=Path, help='Select a specific Step 4A receipt instead of automatic discovery')
    cli.add_argument('--pairs', type=Path, help='One EPI key per line')
    cli.add_argument('--slice-timing-correction', choices=('on', 'off'),
                     help='Require SliceTiming for correction or ignore slice timing (default: on for new runs)')
    cli.add_argument('--epi-correction', choices=('on', 'off'),
                     help='SyN distortion correction when PhaseEncodingDirection is present (default: on for new runs)')
    resource_options(cli).add_argument('--jobs', type=int, metavar='N',
                                       help='Run N pairs concurrently across the selected participants')
    cleanup = cli.add_mutually_exclusive_group()
    cleanup.add_argument('--cleanup-fmriprep-work', dest='cleanup_work', action='store_const', const='fmriprep',
                         help='Delete fMRIPrep work only for verified and published sessions in this run')
    cleanup.add_argument('--cleanup-work', action='store_const', const='all',
                         help='Delete MRIQC and fMRIPrep work for verified and published sessions in this run')
    args = cli.parse_args()
    if args.jobs is not None and args.jobs < 1:
        cli.error('--jobs must be a positive integer.')
    run_imaging(cli, process, args=args, step='4B', stage='04b-preprocessing')


if __name__ == '__main__':
    main()
