"""Compute cohort flags, preview reviews, finalize QC or assess clinical eligibility."""
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._events import run_imaging
from support.start._step_paths import merged_study, step_path, study_folders
from support.start._study import parser, step_folder


def process(args):
    review = import_module('🔴07-quality-control.code._06_11_cohort_review')
    with step_folder(args) as folder:
        if args.events.console:
            merged = study_folders(merged_study(args.study)).metadata / 'archive-merge.json'
            if args.action == 'clinical':
                inputs = [args.final_qc or folder / 'finalization.json',
                          args.tables or study_folders(args.study).tables]
            else:
                inputs = [merged if merged.is_file() else step_path(args.study, 'Step05') / 'processed-pairs.json']
                if args.action != 'iqms':
                    inputs.append(args.mriqc_flags or folder / 'cohort-iqms/all_IQMs_with_QC_flags_clean.tsv')
            args.events.emit('start', 'Review cohort', action=args.action, study=str(args.study),
                             original=str(inputs[0]), additional_inputs=[str(path) for path in inputs[1:]],
                             destination=str(folder), batch_id=None if merged.is_file() else args.study.name)
        if args.action == 'clinical':
            review.clinical_qc(args, folder)
        elif args.action == 'iqms':
            review.cohort_iqms(args, folder)
        else:
            review.finalize(args, folder)


def main():
    cli = parser(__doc__, ('iqms', 'preview', 'finalize', 'clinical'), step='Step07')
    cli.add_argument('--mriqc-flags', type=Path, help='Reviewed cohort MRIQC flags')
    cli.add_argument('--cohort-complete', action='store_true', help='Confirm the cohort is ready for final QC')
    cli.add_argument('--allow-pending', action='store_true', help='Keep pending reviews out of included runs')
    for flag, description in (
            ('final-qc', 'Final QC master'), ('tables', 'Clinical study files directory'),
            ('st-absence', 'Reviewed slice-timing exclusion CSV'), ('source-qc', 'Source QC directory'),
            ('scan-links', 'Audited scan links with age'), ('conversion-failures', 'Conversion exclusion CSV')):
        cli.add_argument('--' + flag, type=Path, help=description)
    args = cli.parse_args()
    if args.action != 'finalize' and (args.cohort_complete or args.allow_pending):
        cli.error('--cohort-complete and --allow-pending apply only to finalize.')
    run_imaging(cli, process, args=args, step=7, stage='07-quality-control')


if __name__ == '__main__':
    main()
