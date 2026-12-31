"""Run XCP-D on completed fMRIPrep derivatives."""
from contextlib import ExitStack
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._events import run_imaging
from support.start._step_paths import step_path, processing_subject, processing_subjects
from support.start._study import parser, processing_folder
from support.start._imaging import resource_options


def process(args):
    if args.preprocessing_dir is not None:
        expected = step_path(args.study, 'Step04B')
        requested = args.preprocessing_dir.expanduser()
        if requested.is_symlink() or requested.resolve() != expected:
            raise ValueError(f'--preprocessing-dir must match the study’s Step 4B folder: {expected}')
    workflow = import_module('🔴05-postprocessing-XCP-D.code.internal.xcpd_integrated_qc._04_17_postprocessing')
    subjects = processing_subjects(args.study, 'Step04B')
    if not subjects:
        with processing_folder(args) as folder:
            workflow.postprocess(args, folder)
        return
    from support.pipeline._shared import read_json
    from support.start._subject_outputs import verified_subjects
    ready = []
    for ptid, source in subjects.items():
        if not (source / 'preprocessed-pairs.json').is_file():
            if (source / 'step3-inputs.json').is_file() and not read_json(source / 'step3-inputs.json')['plans']:
                verified_subjects(source)
                continue
            raise ValueError(f'Complete Step 4B for {ptid} before postprocessing.')
        if read_json(source / 'preprocessed-pairs.json')['pairs']:
            ready.append(ptid)
        else:
            workflow.verified_handoff(source)
    if not ready:
        raise ValueError('No published fMRIPrep inputs for XCP-D.')
    with ExitStack() as locks:
        participants = []
        for ptid in ready:
            with processing_subject(ptid):
                folder = locks.enter_context(processing_folder(args, track_subject=False))
            participants.append((folder, subjects[ptid]))
        workflow.postprocess_batch(args, participants)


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
