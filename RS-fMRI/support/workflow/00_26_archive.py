#!/usr/bin/env python3
"""Pack private studies, verify their ZIPs or merge participant archives into a fresh cohort."""
import argparse
from pathlib import Path
import sys
from zipfile import BadZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'start'))
from support import study  # Establish the same protocol imports as the eight study commands.
from study_archive import pack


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
            command.add_argument('--output', required=True, type=Path, help='New cohort directory')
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
            from archive_merge import process
            process([p.expanduser().resolve(strict=True) for p in args.archives], getattr(args, 'output', None))
    except (ValueError, OSError, BadZipFile, KeyError, TypeError, RuntimeError, EOFError) as exc:
        cli.exit(1, f'Stopped: {exc}\n')


if __name__ == '__main__':
    main()
