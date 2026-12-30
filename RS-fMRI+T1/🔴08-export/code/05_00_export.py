"""Export eligible analysis tables and FC matrices or copy the original BIDS sessions."""
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._events import run_imaging
from support.start._step_paths import imaging_path, processing_path, step_path
from support.start._study import parser, step_folder


def process(args):
    review = step_path(args.study, 'Step07')
    if args.review_dir is not None:
        requested = args.review_dir.expanduser()
        if requested.is_symlink() or not requested.is_dir() or requested.resolve() != review:
            raise ValueError(f'--review-dir must match the study’s Step 7 folder: {review}')
    tables = import_module('🔴08-export.code._05_01_analysis_tables')
    with step_folder(args) as folder:
        imaging = imaging_path(args.study)
        merged = imaging / 'merged-review.json'
        if args.events.console:
            source = merged if merged.is_file() else processing_path(args.study, 'Step05') / 'processed-pairs.json'
            args.events.emit('start', 'Export eligible runs', study=str(args.study), format=args.format,
                             original=str(review / 'finalization.json'),
                             additional_inputs=[str(review / 'inclusion/inclusion_audit.tsv'), str(source)],
                             destination=str(folder), batch_id=None if merged.is_file() else args.study.name)
        tables.export_study(imaging, args.format, review_dir=review, export_dir=folder, events=args.events)


def main():
    cli = parser(__doc__, step='Step08')
    cli.set_defaults(action='export')
    cli.add_argument('--review-dir', type=Path, help='Step 7 QC and clinical review folder (default: recorded study folder)')
    cli.add_argument('--format', choices=('tsv', 'parquet', 'rds', 'bids'), default='tsv',
                     help='Table format (default: tsv). Use bids for eligible Step 3 images and sidecars.')
    run_imaging(cli, process, step=8, stage='08-export')


if __name__ == '__main__':
    main()
