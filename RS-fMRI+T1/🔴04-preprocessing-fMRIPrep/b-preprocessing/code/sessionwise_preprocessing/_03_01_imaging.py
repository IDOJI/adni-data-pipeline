"""Preprocess verified pairs, run XCP-D, export analysis data and complete QC."""
from importlib import import_module
import sys
from pathlib import Path
from collections import defaultdict
from contextlib import nullcontext
import csv
from io import StringIO

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

if sys.platform == 'win32':
    sys.exit('On Windows, open a WSL 2 terminal and use the Linux setup for RS-fMRI. See support/docs/00_02_platform_execution.md.')


from support.start._study import existing, finalized_master, fixed_text, parser, run, selection_receipt, settings, stage_folder
from support.pipeline._shared import read, unchanged, verify_bundle
_selection_identity = import_module('🔴01-selection.code.image_selection._01_05_selection_identity')
image_id = _selection_identity.image_id
scan_date = _selection_identity.scan_date
clinical = import_module('🔴07-quality-control.code._06_06_validate_clinical')
inclusion = import_module('🔴07-quality-control.code._06_07_validate_inclusion')
from support.pipeline._session_mapping import mapped_scan, session_index, study_selection


def add_scan_age(study, links, folder):
    """Carry original scan-age evidence across the S10 to S9.A handoff."""
    _, proof = selection_receipt(study, study_selection(study))
    sources = {m['path']: read(m['path']) for k, m in proof['inputs'].items() if k.startswith('collection_')}
    series = {(r['PTID'], r['IMAGE_ID'], r['MRI_STUDY_DATE']): r['SERIES_UID']
              for r in read(proof['outputs']['candidates']['path']) if r['MODALITY'] == 'EPI'}
    epi = defaultdict(list)
    for row in read(proof['outputs']['rows']['path']):
        if row['MODALITY'] == 'EPI':
            key = (row['PTID'], row['IMAGE_ID'], row['MRI_STUDY_DATE'])
            raw = sources[row['SOURCE_FILE']][int(row['SOURCE_ROW']) - 1]
            epi[key].append(dict(Age=raw.get('Age', raw.get('SEARCH_AGE', '')), Phase=row['SEARCH_PHASE'], SERIES_UID=series[key],
                                 collection_file=row['SOURCE_FILE'], collection_row=row['SOURCE_ROW']))
    scans = read(links, ('sub', 'ses', 'Image_ID', 'Scan_Date'))
    if not scans:
        raise ValueError('The finalization has no clinical scan links.')
    stream = StringIO()
    fields = ['Age', 'Phase', 'SERIES_UID', 'collection_file', 'collection_row']
    writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys([*scans[0], *fields])), delimiter='\t')
    writer.writeheader()
    mapping = session_index(study, (scan['ses'] for scan in scans))
    for scan in scans:
        approved = mapped_scan(mapping, scan['sub'], scan['ses'], scan['Image_ID'], scan['Scan_Date'])
        key = (clinical.link_subject(scan), image_id(scan['Image_ID']), scan_date(scan['Scan_Date']))
        if approved:
            key = (approved['subject_id'], image_id(approved['epi_image_id']), approved['epi_date'])
        if key not in epi:
            raise ValueError(f'Finalized EPI does not match the selected participant, image and date: {key}')
        for source in epi[key]:
            writer.writerow({**scan, **source})
    return fixed_text(folder / 'scan-links-with-age.tsv', stream.getvalue().replace('\r\n', '\n'))


def clinical_qc(args, folder):
    master = finalized_master(args.study, args.final_qc)
    included = existing(master.with_name('final_included_runs.tsv'))
    tables = (args.tables or args.study / 'LONI_download/clindata').expanduser().resolve()
    merged = (folder / 'merged-review.json').is_file()
    if merged and not args.scan_links:
        raise ValueError('For merged cohorts supply reviewed --scan-links with age and --source-qc for the full cohort.')
    links = (existing(args.scan_links) if args.scan_links else
             add_scan_age(args.study, master.with_name('clinical_scan_links.tsv'), folder))
    if args.scan_links:
        scans = read(links)
        if merged:
            from support.workflow._archive_review import merged_mapping
            mapping = merged_mapping(args.study)
        else:
            mapping = session_index(args.study, (clinical.link_session(scan) for scan in scans))
        for scan in scans:
            if mapping is not None or clinical.link_session(scan).startswith('ses-EPII'):
                mapped_scan(mapping, 'sub-' + clinical.link_subject(scan).replace('_', ''),
                            clinical.link_session(scan), clinical.image_id(scan), scan['Scan_Date'])
    source = (args.source_qc or args.study / '01-selection/source-qc').expanduser().resolve()
    dxsum, demog = existing(tables / 'DXSUM.csv'), existing(tables / 'PTDEMOG.csv')
    absence = existing(args.st_absence or args.study / 'review/confirmed-st-absence.csv')
    failures = existing(args.conversion_failures) if args.conversion_failures else None
    optional = {k: existing(tables / filename) for k, filename in [('dm', 'DM.csv'), ('adsl', 'ADSL.csv'),
                ('apoe', 'APOERES.csv')] if (tables / filename).is_file()}
    settings(folder / 'clinical-inputs.json', dict(final_qc=master, scan_links=links, source_qc=source,
             dxsum=dxsum, ptdemog=demog, confirmed_st_absence=absence, conversion_failures=failures, **optional))
    for dest, kind, compute in [
        ('clinical', 'clinical_validation_v2',
         lambda out: clinical.process(included, links, dxsum, demog, out, **optional)),
        ('inclusion', 'final_inclusion_validation_v1',
         lambda out: inclusion.process(source, folder / 'clinical', absence, out, failures))]:
        out = folder / dest
        if out.exists():
            unchanged(verify_bundle(out, kind)['inputs_sha256'])
        else:
            compute(out)
    print(f'Eligibility by image: {folder / "inclusion/inclusion_audit.tsv"}')


def process(args):
    args.errors.stage = {
        'run': '04b-preprocessing', 'preprocess': '04b-preprocessing', 'postprocess': '05-postprocessing',
        'export': '06-export', 'iqms': '07-quality-control', 'finalize': '07-quality-control',
        'preview': '07-quality-control', 'clinical': '07-quality-control',
    }[args.action]
    if args.action not in ('run', 'preprocess') and any((args.bids, args.pairs, args.binding)):
        raise ValueError('--bids, --binding and --pairs apply to preprocessing.')
    if args.action not in ('run', 'preprocess', 'postprocess') and any(
            value is not None for value in (args.max_cpus, args.max_memory_gib, args.max_jobs)):
        raise ValueError('Resource limits apply to preprocessing and postprocessing.')
    if args.jobs is not None and args.action not in ('run', 'preprocess'):
        raise ValueError('--jobs applies to preprocessing.')
    if args.cleanup_work and args.action not in ('run', 'preprocess'):
        raise ValueError('Work cleanup applies to preprocessing.')
    if args.cleanup_xcpd_work and args.action not in ('run', 'postprocess'):
        raise ValueError('--cleanup-xcpd-work applies to postprocessing.')
    if args.dry_run and args.action not in ('run', 'preprocess', 'postprocess'):
        raise ValueError('--dry-run previews the imaging resource allocation.')
    if args.action != 'export' and args.format is not None:
        raise ValueError('--format is used with the export action.')
    context = nullcontext(args.study / '03-imaging') if args.dry_run else stage_folder(args.study, '03-imaging')
    with context as folder:
        if args.action == 'clinical':
            clinical_qc(args, folder)
        elif args.action == 'export':
            export_study = import_module('🔴06-export.code._05_01_analysis_tables').export_study
            export_study(folder, args.format or 'tsv')
        else:
            from support.start._imaging import run_images, preprocess, postprocess, cohort_iqms, finalize
            if args.action == 'run':
                run_images(args, folder)
            elif args.action == 'preprocess':
                preprocess(args, folder)
            elif args.action == 'postprocess':
                postprocess(args, folder)
            elif args.action == 'iqms':
                cohort_iqms(args, folder)
            else:
                finalize(args, folder)


def main(actions=('run', 'preprocess', 'postprocess', 'export', 'iqms', 'preview', 'finalize', 'clinical'), *, description=__doc__):
    cli = parser(description, actions if len(actions) > 1 else ())
    if len(actions) == 1:
        cli.set_defaults(action=actions[0])
    imaging = {'run', 'preprocess', 'postprocess'}
    controls = [
        ({'run', 'preprocess'}, [('binding', 'Select a Step 4A receipt instead of the active or sole binding'),
                                 ('bids', 'Check that the selected binding uses this BIDS directory'),
                                 ('pairs', 'One verified EPI key per line')]),
        (imaging, [('license', 'FreeSurfer license file')]),
        ({'run', 'postprocess'}, [('templateflow', 'Writable TemplateFlow cache for XCP-D only')]),
        ({'preview', 'finalize'}, [('mriqc-flags', 'Reviewed cohort MRIQC flags')]),
        ({'clinical'}, [('final-qc', 'Final QC master'), ('tables', 'Clinical study files directory'),
                        ('st-absence', 'Reviewed slice-timing exclusion CSV'), ('source-qc', 'Source QC directory'),
                        ('scan-links', 'Audited scan links with age'), ('conversion-failures', 'Conversion exclusion CSV')]),
    ]
    cli.set_defaults(binding=None, pairs=None, bids=None, format=None, dry_run=False,
                     max_cpus=None, max_memory_gib=None, max_jobs=None)
    for applies_to, flags in controls:
        if applies_to.intersection(actions):
            for flag, help_text in flags:
                cli.add_argument('--' + flag, type=Path, help=help_text)
    if 'finalize' in actions:
        cli.add_argument('--cohort-complete', action='store_true', help='Confirm the cohort is ready for final QC')
        cli.add_argument('--allow-pending', action='store_true',
                         help='Finalize while keeping pending reviews out of included runs')
    if imaging.intersection(actions):
        cli.add_argument('--max-cpus', type=int, help='CPU budget ceiling')
        cli.add_argument('--max-memory-gib', type=int, help='Memory budget ceiling in GiB')
        concurrency = cli.add_mutually_exclusive_group()
        concurrency.add_argument('--max-jobs', type=int, help='Cap automatic concurrency')
        if {'run', 'preprocess'}.intersection(actions):
            concurrency.add_argument('--jobs', type=int, metavar='N',
                                     help='Run N preprocessing pairs concurrently from the start')
            cleanup = cli.add_mutually_exclusive_group()
            cleanup.add_argument('--cleanup-fmriprep-work', dest='cleanup_work', action='store_const', const='fmriprep',
                                 help='Delete only fMRIPrep work for each session verified and published in this run')
            cleanup.add_argument('--cleanup-work', action='store_const', const='all',
                                 help='Delete MRIQC and fMRIPrep work for each session verified and published in this run')
        if {'run', 'postprocess'}.intersection(actions):
            # Never interpret a shortened flag such as --cleanup as permission to delete files.
            cli.allow_abbrev = False
            cli.add_argument('--cleanup-xcpd-work', action='store_true',
                             help='Delete only new XCP-D work after verifying each session')
        cli.add_argument('--dry-run', action='store_true', help='Preview resources without starting jobs')
    if 'export' in actions:
        cli.add_argument('--format', choices=('tsv', 'parquet', 'rds'), help='Analysis export format (default: tsv)')
    cli.set_defaults(jobs=None, cleanup_work=None, cleanup_xcpd_work=False)
    args = cli.parse_args()
    if args.jobs is not None and args.jobs < 1:
        cli.error('--jobs must be a positive integer.')
    if args.action != 'finalize' and (getattr(args, 'cohort_complete', False) or getattr(args, 'allow_pending', False)):
        cli.error('--cohort-complete and --allow-pending apply only to finalize.')
    run(cli, process, args=args)


if __name__ == '__main__':
    main()
