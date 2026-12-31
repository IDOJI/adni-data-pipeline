#!/usr/bin/env python3
"""Pack private studies, verify their ZIPs or merge participant archives into a fresh cohort."""
import argparse
from importlib import import_module
from pathlib import Path
import sys
from zipfile import BadZipFile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._console import terminal
from support.start._events import ExecutionEvents
from support.start._step_paths import STEP_DEFAULTS, reserve_step, step_path
from support.workflow._archive_files import ROOT

pack = import_module('🔴06-archive-merge.code.internal._06_01_pack').pack


def has_processing_outputs(study):
    # A Step 0 installation may supply clinical inputs and an empty DICOM scaffold.
    selection = step_path(study, 'Step01')
    if selection.exists():
        if any(p.name not in {'1.clinical-data', '3.downloaded-dcm', '.DS_Store', '.stage.json'}
               or p.is_symlink() for p in selection.iterdir()):
            return True
        dicom = selection / '3.downloaded-dcm'
        if dicom.exists() and (not dicom.is_dir() or any(dicom.iterdir())):
            return True
    for step in ('Step02', 'Step03', 'Step04A', 'Step04B', 'Step05'):
        if (study / STEP_DEFAULTS[step]).exists() or (study / step).exists():
            return True
    return any((p / 'dataset_description.json').is_file() or any(p.glob('sub-*/sub-*_mapping.json'))
               for p in study.iterdir() if p.is_dir())


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest='action', required=True)
    build = commands.add_parser('pack', help='Create one independent ZIP per participant')
    build.add_argument('study', type=Path, help='Study, Step 3 dataset, one sub-* folder or legacy runtime')
    build.add_argument('--output', type=Path, help='New or existing participant ZIP directory outside the source study')
    build.add_argument('--subject', metavar='PTID', action='append',
                       help='Pack only this participant. Repeat for more PTIDs. Defaults to all.')
    build.add_argument('--original', type=Path, help='External participant NIfTI root used for this study')
    build.add_argument('--bids', type=Path, help='Non-default BIDS dataset used by this study')
    build.add_argument('--dry-run', action='store_true', help='List participants without copying or hashing images')
    build.add_argument('--include-clinical', action='store_true',
                       help='Include only each participant’s rows from prepared Step 7 clinical and review tables')
    build.add_argument('--include-work', action='store_true', help='Include per-case working trees')
    for name, help_text in [('verify', 'Check archive integrity and scan identities'),
                            ('merge', 'Combine individual ZIPs or ZIP directories for Step 7')]:
        command = commands.add_parser(name, help=help_text)
        command.add_argument('archives', nargs='+', type=Path, help='Archive directory or participant ZIP')
        if name == 'merge':
            command.add_argument('--reprocess', action='store_true',
                                 help='Build a fresh Step 4A study from participant ZIPs with --output.')
            dest = command.add_mutually_exclusive_group(required=True)
            dest.add_argument('--output', type=Path, help='New standalone cohort directory')
            dest.add_argument('--step-dir', type=Path,
                              help=f"Step folder under the analysis workspace, e.g. {STEP_DEFAULTS['Step06']}. "
                                   "Register its cohort/ for Step 7.")
    args = cli.parse_args()
    events = ExecutionEvents(console=terminal(step=6))
    try:
        if args.action == 'pack':
            if not args.output and not args.dry_run:
                cli.error('pack requires --output unless using --dry-run')
            root = args.study.expanduser().resolve(strict=True)
            original = args.original and args.original.expanduser().resolve()
            dataset = args.bids and args.bids.expanduser().resolve()
            sources = [str(path) for path in (original, dataset) if path]
            events.emit('start', 'Pack study', operation='Archive packing', study=str(root),
                        original=sources[0] if sources else str(root), additional_inputs=sources[1:],
                        destination=None if args.dry_run else str(args.output.expanduser().resolve()))
            pack(root, args.output, subjects=args.subject, events=events,
                 include_work=args.include_work, include_clinical=args.include_clinical,
                 dry_run=args.dry_run, original=original, dataset=dataset)
        else:
            process = import_module('🔴06-archive-merge.code.internal._06_02_merge').process
            inputs = [p.expanduser().resolve(strict=True) for p in args.archives]
            reprocess = getattr(args, 'reprocess', False)
            output = getattr(args, 'output', None)
            if reprocess and not output:
                cli.error('--reprocess requires --output for a new study.')
            step_dir = getattr(args, 'step_dir', None)
            if step_dir:
                folder = step_dir.expanduser().absolute()
                study = folder.parent.resolve()
                output = folder / 'cohort'
            else:
                study = output.expanduser().resolve().parent if output else inputs[0].parent
            operation = 'Reprocessing study preparation' if reprocess else (
                'Cohort merge' if output else 'Archive verification')
            events.emit('start', 'Read archives', operation=operation, study=str(study),
                        original=str(inputs[0]), additional_inputs=[str(p) for p in inputs[1:]],
                        destination=str(output.expanduser().resolve()) if output else None)
            if step_dir:
                if (not study.is_dir() or study.is_relative_to(ROOT) or ROOT.is_relative_to(study)
                        or any(study.is_relative_to(src) for src in inputs)
                        or any((study / marker).exists() for marker in (
                            'archive-merge.json', 'metadata/archive-merge.json', 'metadata/current.json', 'shared-metadata/archive-merge.json',
                            'shared-metadata/current.json', '03-imaging'))
                        or has_processing_outputs(study)):
                    raise ValueError('Use a separate workspace for merged cohorts, outside each source and the repository.')
                with reserve_step(study, 'Step06', folder) as target:
                    process(inputs, target / 'cohort', events=events)
            else:
                process(inputs, output, reprocess=reprocess, events=events)
    except KeyboardInterrupt:
        events.emit('cancelled', 'Archive operation interrupted')
        raise
    except (ValueError, OSError, BadZipFile, KeyError, TypeError, RuntimeError, EOFError) as exc:
        events.emit('error', 'Archive operation failed')
        cli.exit(1, f'Stopped: {exc}\n')
    if not getattr(args, 'dry_run', False):
        events.finish()


if __name__ == '__main__':
    main()
