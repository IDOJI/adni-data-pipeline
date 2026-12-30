#!/usr/bin/env python3
"""Pack private studies, verify their ZIPs or merge participant archives into a fresh cohort."""
import argparse
from pathlib import Path
import sys
from zipfile import BadZipFile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._step_paths import STEP_DEFAULTS, reserve_step
from support.workflow._archive_files import ROOT
from support.workflow._study_archive import pack


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest='action', required=True)
    build = commands.add_parser('pack', help='Create a participant ZIP set from a study or legacy runtime')
    build.add_argument('study', type=Path)
    build.add_argument('--output', type=Path, help='New archive directory')
    build.add_argument('--original', type=Path, help='External participant NIfTI root used for this study')
    build.add_argument('--bids', type=Path, help='Non-default BIDS dataset used by this study')
    build.add_argument('--dry-run', action='store_true', help='List participants without copying or hashing images')
    build.add_argument('--include-work', action='store_true', help='Include per-case working trees')
    for name, help_text in [('verify', 'Check archive integrity and scan identities'),
                            ('merge', 'Verify and combine one or more archive sets')]:
        command = commands.add_parser(name, help=help_text)
        command.add_argument('archives', nargs='+', type=Path, help='Archive directory or participant ZIP')
        if name == 'merge':
            command.add_argument('--reprocess', action='store_true',
                                 help='Build a fresh Step 4A study from participant ZIPs with --output.')
            dest = command.add_mutually_exclusive_group(required=True)
            dest.add_argument('--output', type=Path, help='New standalone cohort directory')
            dest.add_argument('--step-dir', type=Path,
                              help=f"Step folder under the batch parent, e.g. {STEP_DEFAULTS['Step06']}. "
                                   "Register its cohort/ for Step 7.")
    args = cli.parse_args()
    try:
        if args.action == 'pack':
            if not args.output and not args.dry_run:
                cli.error('pack requires --output unless using --dry-run')
            pack(args.study.expanduser().resolve(strict=True), args.output,
                 include_work=args.include_work, dry_run=args.dry_run,
                 original=args.original and args.original.expanduser().resolve(),
                 dataset=args.bids and args.bids.expanduser().resolve())
        else:
            from support.workflow._archive_merge import process
            inputs = [p.expanduser().resolve(strict=True) for p in args.archives]
            output = getattr(args, 'output', None)
            if args.action == 'merge' and args.reprocess and not output:
                cli.error('--reprocess requires --output for a new study.')
            if args.action == 'merge' and args.step_dir:
                folder = args.step_dir.expanduser().absolute()
                study = folder.parent.resolve()
                if (not study.is_dir() or study.is_relative_to(ROOT) or ROOT.is_relative_to(study)
                        or any(study.is_relative_to(src) for src in inputs)
                        or any((study / marker).exists() for marker in (
                            'metadata/archive-merge.json', 'metadata/current.json', '03-imaging',
                            'Step01', STEP_DEFAULTS['Step01']))):
                    raise ValueError('Use a separate workspace for merged cohorts, outside each batch and the repository.')
                with reserve_step(study, 'Step06', folder) as target:
                    process(inputs, target / 'cohort')
            else:
                process(inputs, output, reprocess=getattr(args, 'reprocess', False))
    except (ValueError, OSError, BadZipFile, KeyError, TypeError, RuntimeError, EOFError) as exc:
        cli.exit(1, f'Stopped: {exc}\n')


if __name__ == '__main__':
    main()
