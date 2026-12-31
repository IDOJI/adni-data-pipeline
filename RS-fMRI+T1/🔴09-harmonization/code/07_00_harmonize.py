"""Audit or harmonize eligible 4S256 functional connectivity across scanners."""
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._events import run_imaging
from support.start._step_paths import merge_receipt, merged_study, processing_subjects, step_path, study_folders
from support.start._study import existing, finalized_master, parser, settings, step_folder
from support.pipeline._shared import read
from support.pipeline._session_mapping import mapped_scan, session_index
harmonize = import_module('🔴09-harmonization.code.fc_harmonization._07_01_harmonize_cohort').run


def check_export(study, requested, config_id):
    """Locate the Step 8 export for this review. XCP-D archives remain the FC source."""
    expected = step_path(study, 'Step08')
    path = requested.expanduser()
    if path.is_symlink() or not path.is_dir() or path.resolve() != expected:
        raise ValueError(f'--export-dir must match the study’s Step 8 folder: {expected}')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', config_id):
        raise ValueError('Invalid config_id')
    analysis = expected / 'analysis' / config_id
    if analysis.resolve() != analysis:
        raise ValueError(f'Redirected Step 8 export: {analysis}')
    found = False
    for fmt in ('tsv', 'parquet', 'rds'):
        for manifest in (analysis / fmt).glob('*/*/manifest.json'):
            if manifest.resolve() != manifest:
                raise ValueError(f'Redirected Step 8 manifest: {manifest}')
            record = json.loads(manifest.read_text())
            if record.get('format') != fmt or record.get('approval', {}).get('review') != config_id:
                raise ValueError(f'Step 8 export differs from the final QC configuration: {manifest}')
            found = True
    description = analysis / 'bids/dataset_description.json'
    if found or (description.is_file() and description.resolve() == description):
        return analysis
    raise ValueError(f'Missing Step 8 export for this QC configuration: {analysis}')


def analysis(args):
    events = args.events
    inclusion = (args.inclusion or step_path(args.study, 'Step07') / 'inclusion').expanduser().resolve()
    scanners = args.scanners or study_folders(args.study).review / 'scanners.tsv'
    if events.console:
        folder = step_path(args.study, 'Step09', args.step_dir)
        destination = (args.output or folder / args.action).expanduser().resolve()
        events.emit('start', 'Harmonize connectivity', action=args.action, study=str(args.study),
                    original=str(args.final_qc or step_path(args.study, 'Step07') / 'finalization.json'),
                    additional_inputs=[str(inclusion / 'inclusion_audit.tsv'), str(scanners)],
                    destination=str(destination), batch_id=args.study.name)
    master = finalized_master(args.study, args.final_qc)
    rows = read(master, ('config_id',))
    ids = {r['config_id'] for r in rows}
    if len(ids) != 1 or '' in ids:
        raise ValueError('Select a non-empty final QC master with one XCP-D configuration.')
    config_id, = ids
    if args.export_dir is not None:
        export = check_export(args.study, args.export_dir, config_id)
        events.emit('check', f'✓ Step 8 export located · {export}')
    merged = (merge_receipt(merged_study(args.study))).is_file()
    if not merged:
        mapping = session_index(args.study, (row['ses'] for row in rows))
        for row in rows:
            mapped_scan(mapping, row['sub'], row['ses'], row['epi_image_id'], row['epi_date'],
                        t1_id=row.get('mt1_image_id'), t1_date=row.get('mt1_date'))
    scanners = existing(scanners)
    events.emit('check', '✓ Final QC master and scanner map located')
    with step_folder(args) as folder:
        output = (args.output or folder / args.action).expanduser().resolve()
        # A fresh result directory gets a separate config even when rerunning an audit.
        label = sha256(str(output).encode()).hexdigest()[:12]
        options = dict(inclusion_dir=inclusion, final_qc=master, config_id=config_id, scanner_map=scanners,
                       min_batch_size=5, output_dir=output)
        if merged:
            options['merged_study'] = args.study
        elif processing_subjects(args.study, 'Step05'):
            options['participant_study'] = args.study
        config = settings(folder / f'{args.action}-{label}.json', options)
        summary = harmonize(config, audit_only=args.action == 'audit', events=events)
        if events.console:
            report_result(events, summary, output)
        else:
            print(f"{summary['status']}: {summary['selected_participants']} participants. Results: {output}")
        if summary['status'] == 'blocked':
            raise ValueError(f"See {output / 'decisions.tsv'}. " + ', '.join(summary['problems']))


def report_result(events, summary, output):
    status = summary['status']
    selected = summary['selected_participants']
    held = summary['audited_epi_rows'] - selected
    if held:
        events.emit('warning', f'{held:,} EPI records held out of the cohort', count=held)
    records = [('Decisions', str(output / 'decisions.tsv')), ('Design', str(output / 'batch_design.tsv')),
               ('Artifact', str(output / 'artifact.json'))]
    if status == 'fitted':
        records.extend([('Connectivity', str(output / 'fc.npz')), ('Diagnostics', str(output / 'diagnostics.json'))])
    messages = {'blocked': 'Blocked · ' + ', '.join(summary['problems']),
                'audit_passed': '✓ Scanner group audit passed', 'fitted': '✓ ComBat fit and diagnostics saved'}
    events.emit('result', messages[status], status=status, selected=selected, held=held,
                audited=summary['audited_epi_rows'], groups=len(summary['batch_counts']),
                minimum=summary['minimum_per_batch'], records=records)


def main():
    cli = parser(__doc__, ('audit', 'fit'), step='Step09')
    cli.epilog = 'Run audit first. Review decisions.tsv and batch_design.tsv before running fit.'
    for flag, label in [('export-dir', 'Step 8 export folder for the selected QC configuration'),
                        ('inclusion', 'Step 7 inclusion folder'), ('final-qc', 'Finalized XCP-D master TSV'),
                        ('scanners', 'Reviewed scanner map TSV'), ('output', 'New result directory')]:
        cli.add_argument('--' + flag, type=Path, help=label)
    run_imaging(cli, analysis, step=9, stage='09-harmonization')


if __name__ == '__main__':
    main()
