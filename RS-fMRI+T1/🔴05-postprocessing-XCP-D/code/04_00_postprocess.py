"""Run XCP-D on completed fMRIPrep derivatives."""
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._events import run_imaging
from support.start._study import parser, step_folder
from support.start._imaging import resource_options


def process(args):
    workflow = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_17_postprocessing')
    with step_folder(args) as folder:
        workflow.postprocess(args, folder)


def main():
    cli = parser(__doc__, step='Step05')
    cli.allow_abbrev = False
    cli.set_defaults(action='postprocess')
    cli.add_argument('--templateflow', type=Path, help='Writable TemplateFlow cache for XCP-D')
    cli.add_argument('--cleanup-xcpd-work', action='store_true',
                     help='Delete only new XCP-D work after verifying each session')
    resource_options(cli)
    run_imaging(cli, process, step=5, stage='05-postprocessing')


if __name__ == '__main__':
    main()
