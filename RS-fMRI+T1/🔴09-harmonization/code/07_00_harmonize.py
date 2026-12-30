"""Audit or harmonize eligible 4S256 functional connectivity across scanners."""
from importlib import import_module
import sys
from pathlib import Path

from hashlib import sha256

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._step_paths import merged_study, step_path, study_folders
from support.start._study import existing, finalized_master, parser, run, settings, step_folder
from support.pipeline._shared import read
from support.pipeline._session_mapping import mapped_scan, session_index
harmonize = import_module('🔴09-harmonization.code.fc_harmonization._07_01_harmonize_cohort').run


def analysis(args):
    master = finalized_master(args.study, args.final_qc)
    rows = read(master, ('config_id',))
    ids = {r['config_id'] for r in rows}
    if len(ids) != 1 or '' in ids:
        raise ValueError('Select a non-empty final QC master with one XCP-D configuration.')
    merged = (study_folders(merged_study(args.study)).metadata / 'archive-merge.json').is_file()
    if not merged:
        mapping = session_index(args.study, (row['ses'] for row in rows))
        for row in rows:
            mapped_scan(mapping, row['sub'], row['ses'], row['epi_image_id'], row['epi_date'],
                        t1_id=row.get('mt1_image_id'), t1_date=row.get('mt1_date'))
    inclusion = (args.inclusion or step_path(args.study, 'Step07') / 'inclusion').expanduser().resolve()
    scanners = existing(args.scanners or study_folders(args.study).review / 'scanners.tsv')
    with step_folder(args) as folder:
        output = (args.output or folder / args.action).expanduser().resolve()
        # A fresh result directory gets a separate config even when rerunning an audit.
        label = sha256(str(output).encode()).hexdigest()[:12]
        options = dict(inclusion_dir=inclusion, final_qc=master, config_id=ids.pop(), scanner_map=scanners,
                       min_batch_size=5, output_dir=output)
        if merged:
            options['merged_study'] = args.study
        config = settings(folder / f'{args.action}-{label}.json', options)
        summary = harmonize(config, audit_only=args.action == 'audit')
        print(f"{summary['status']}: {summary['selected_participants']} participants. Results: {output}")
        if summary['status'] == 'blocked':
            raise ValueError(f"See {output / 'decisions.tsv'}. " + ', '.join(summary['problems']))


if __name__ == '__main__':
    cli = parser(__doc__, ('audit', 'fit'), step='Step09')
    for flag, label in [('inclusion', 'Step 7 inclusion folder'), ('final-qc', 'Finalized XCP-D master TSV'),
                        ('scanners', 'Reviewed scanner map TSV'), ('output', 'New result directory')]:
        cli.add_argument('--' + flag, type=Path, help=label)
    run(cli, analysis, stage='09-harmonization')
