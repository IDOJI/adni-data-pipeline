"""Export verified analysis tables and labelled FC matrices."""
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._events import run_imaging
from support.start._step_paths import imaging_path, step_path
from support.start._study import parser, step_folder


def process(args):
    tables = import_module('🔴08-export.code._05_01_analysis_tables')
    with step_folder(args) as folder:
        imaging = imaging_path(args.study)
        review = step_path(args.study, 'Step07')
        merged = imaging / 'merged-review.json'
        if args.events.console:
            source = merged if merged.is_file() else step_path(args.study, 'Step05') / 'processed-pairs.json'
            args.events.emit('start', 'Export eligible runs', study=str(args.study), format=args.format,
                             original=str(review / 'finalization.json'),
                             additional_inputs=[str(review / 'inclusion/inclusion_audit.tsv'), str(source)],
                             destination=str(folder), batch_id=None if merged.is_file() else args.study.name)
        tables.export_study(imaging, args.format, review_dir=review, export_dir=folder, events=args.events)


def main():
    cli = parser(__doc__, step='Step08')
    cli.set_defaults(action='export')
    cli.add_argument('--format', choices=('tsv', 'parquet', 'rds', 'bids'), default='tsv', help='Export tables or copy eligible Step 3 BIDS sessions')
    run_imaging(cli, process, step=8, stage='08-export')


if __name__ == '__main__':
    main()
