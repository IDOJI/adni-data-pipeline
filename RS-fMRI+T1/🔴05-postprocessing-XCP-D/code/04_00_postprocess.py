"""Run XCP-D on completed fMRIPrep derivatives."""
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._events import run_imaging
from support.start._step_paths import step_path
from support.start._study import parser, processing_folder
from support.start._imaging import resource_options


def process(args):
    if args.preprocessing_dir is not None:
        expected = step_path(args.study, 'Step04B')
        requested = args.preprocessing_dir.expanduser()
        if requested.is_symlink() or requested.resolve() != expected:
            raise ValueError(f'--preprocessing-dir must match the study’s Step 4B folder: {expected}')
    workflow = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_17_postprocessing')
    with processing_folder(args) as folder:
        workflow.postprocess(args, folder)


def main():
    cli = parser(__doc__, step='Step05')
    cli.allow_abbrev = False
    cli.set_defaults(action='postprocess')
    cli.add_argument('--preprocessing-dir', type=Path, help='Step 4B folder (default: recorded study folder)')
    cli.add_argument('--templateflow', type=Path, help='Writable XCP-D cache (default for a new run: study/templateflow/)')
    cli.add_argument('--cleanup-xcpd-work', action='store_true',
                     help='Delete only new XCP-D work after verifying each session')
    resource_options(cli)
    run_imaging(cli, process, step=5, stage='05-postprocessing')


if __name__ == '__main__':
    main()
