"""Run intake, MRIQC and fMRIPrep for verified pairs."""
from contextlib import nullcontext
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from support.start._study import parser, run, stage_folder
from support.start._imaging import resource_options


def process(args):
    runner = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.sessionwise_preprocessing._03_01_imaging')
    context = nullcontext(args.study / '03-imaging') if args.dry_run else stage_folder(args.study, '03-imaging')
    with context as folder:
        runner.preprocess(args, folder)


def main():
    cli = parser(__doc__)
    cli.set_defaults(action='preprocess')
    cli.add_argument('--binding', type=Path, help='Select a Step 4A receipt')
    cli.add_argument('--bids', type=Path, help='Check the binding against this BIDS directory')
    cli.add_argument('--pairs', type=Path, help='One verified EPI key per line')
    resource_options(cli).add_argument('--jobs', type=int, metavar='N', help='Run N pairs concurrently')
    cleanup = cli.add_mutually_exclusive_group()
    cleanup.add_argument('--cleanup-fmriprep-work', dest='cleanup_work', action='store_const', const='fmriprep',
                         help='Delete fMRIPrep work only for verified and published sessions in this run')
    cleanup.add_argument('--cleanup-work', action='store_const', const='all',
                         help='Delete MRIQC and fMRIPrep work for verified and published sessions in this run')
    args = cli.parse_args()
    if args.jobs is not None and args.jobs < 1:
        cli.error('--jobs must be a positive integer.')
    run(cli, process, args=args, stage='04b-preprocessing')


if __name__ == '__main__':
    main()
