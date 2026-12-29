"""Audit or harmonize eligible 4S256 functional connectivity across scanners."""
from importlib import import_module
import sys
from pathlib import Path

from hashlib import sha256

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._study import existing, finalized_master, parser, run, settings, stage_folder
from support.pipeline._shared import read
from support.pipeline._session_mapping import mapped_scan, session_index
harmonize = import_module('🔴08-harmonization.code.fc_harmonization._07_01_harmonize_cohort').run


def analysis(args):
    master = finalized_master(args.study, args.final_qc)
    rows = read(master, ('config_id',))
    ids = {r['config_id'] for r in rows}
    if len(ids) != 1 or '' in ids:
        raise ValueError('Select a non-empty final QC master with one XCP-D configuration.')
    if (args.study / '03-imaging/merged-review.json').exists():
        from support.workflow._archive_review import merged_mapping
        mapping = merged_mapping(args.study)
        if any(row.get('source_config_id') != row['config_id'] for row in rows):
            raise ValueError('Harmonization requires one original XCP-D configuration across all merged studies.')
    else:
        mapping = session_index(args.study, (row['ses'] for row in rows))
    for row in rows:
        mapped_scan(mapping, row['sub'], row['ses'], row['epi_image_id'], row['epi_date'],
                    t1_id=row.get('mt1_image_id'), t1_date=row.get('mt1_date'))
    inclusion = (args.inclusion or args.study / '03-imaging/inclusion').expanduser().resolve()
    scanners = existing(args.scanners or args.study / 'review/scanners.tsv')
    with stage_folder(args.study, '04-harmonization') as folder:
        output = (args.output or folder / args.action).expanduser().resolve()
        # A fresh result directory gets a separate config even when rerunning an audit.
        label = sha256(str(output).encode()).hexdigest()[:12]
        config = settings(folder / f'{args.action}-{label}.json', dict(inclusion_dir=inclusion, final_qc=master,
                          config_id=ids.pop(), scanner_map=scanners, min_batch_size=5, output_dir=output))
        summary = harmonize(config, audit_only=args.action == 'audit')
        print(f"{summary['status']}: {summary['selected_participants']} participants. Results: {output}")
        if summary['status'] == 'blocked':
            raise ValueError(f"See {output / 'decisions.tsv'}. " + ', '.join(summary['problems']))


if __name__ == '__main__':
    cli = parser(__doc__, ('audit', 'fit'))
    for flag, label in [('inclusion', 'Step 9.B inclusion folder'), ('final-qc', 'Finalized XCP-D master TSV'),
                        ('scanners', 'Reviewed scanner map TSV'), ('output', 'New result directory')]:
        cli.add_argument('--' + flag, type=Path, help=label)
    run(cli, analysis, stage='08-harmonization')
