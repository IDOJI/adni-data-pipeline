"""Export verified analysis tables and labelled FC matrices."""
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._study import parser, run, stage_folder


def process(args):
    tables = import_module('🔴06-export.code._05_01_analysis_tables')
    with stage_folder(args.study, '03-imaging') as folder:
        tables.export_study(folder, args.format)


def main():
    cli = parser(__doc__)
    cli.set_defaults(action='export')
    cli.add_argument('--format', choices=('tsv', 'parquet', 'rds'), default='tsv', help='Analysis export format')
    run(cli, process, stage='06-export')


if __name__ == '__main__':
    main()
