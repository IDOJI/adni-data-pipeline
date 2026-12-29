"""Run XCP-D on completed fMRIPrep derivatives."""
from contextlib import nullcontext
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._study import parser, run, stage_folder
from support.start._imaging import resource_options


def process(args):
    workflow = import_module('🔴05-postprocessing-XCP-D.code.xcpd_integrated_qc._04_17_postprocessing')
    context = nullcontext(args.study / '03-imaging') if args.dry_run else stage_folder(args.study, '03-imaging')
    with context as folder:
        workflow.postprocess(args, folder)


def main():
    cli = parser(__doc__)
    cli.allow_abbrev = False
    cli.set_defaults(action='postprocess')
    cli.add_argument('--templateflow', type=Path, help='Writable TemplateFlow cache for XCP-D')
    cli.add_argument('--cleanup-xcpd-work', action='store_true',
                     help='Delete only new XCP-D work after verifying each session')
    resource_options(cli)
    run(cli, process, stage='05-postprocessing')


if __name__ == '__main__':
    main()
