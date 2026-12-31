"""Build cohort flags and record the imaging and clinical decisions."""
from collections import Counter, defaultdict
from copy import copy
import csv
import fcntl
from importlib import import_module
from io import StringIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from support.pipeline import _xcpd_review as xcpd
from support.pipeline._scan_contract import image_id, scan_date
from support.pipeline._session_mapping import mapped_scan, session_index
from support.pipeline._shared import read, sha, unchanged, verify_bundle
from support.start._step_paths import merge_receipt, imaging_path, merged_study, processing_path, processing_subjects, step_path, study_folders
from support.workflow._review_records import review_records
from support.start._imaging import qc_pairs, phase_checks
from support.start._study import LAB, existing, finalized_master, fixed_text, settings

clinical = import_module('🔴07-quality-control.code.optional.clinical_review.06_06_validate_clinical')
inclusion = import_module('🔴07-quality-control.code.optional.clinical_review.06_07_validate_inclusion')


def add_scan_age(study, links, folder, *, age_file=None, mapping=None):
    """Attach verified selection age evidence to finalized EPI scan links."""
    from support.pipeline._scan_age import AGE_FIELDS, write_scan_ages
    if age_file is None:
        age_file = write_scan_ages(study, folder / 'scan-age.tsv')
    epi = defaultdict(list)
    for row in read(age_file, AGE_FIELDS):
        key = (row['PTID'], image_id(row['IMAGE_ID']), scan_date(row['MRI_STUDY_DATE']))
        epi[key].append({k: row[k] for k in ('Age', 'Phase', 'SERIES_UID', 'collection_file', 'collection_row')})
    scans = read(links, ('sub', 'ses', 'Image_ID', 'Scan_Date'))
    if not scans:
        raise ValueError('The finalization has no clinical scan links.')
    stream = StringIO()
    fields = ['Age', 'Phase', 'SERIES_UID', 'collection_file', 'collection_row']
    writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys([*scans[0], *fields])), delimiter='\t')
    writer.writeheader()
    if mapping is None:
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


def progress_for(events, phase):
    if events is None or events.console is None:
        return None

    def progress(completed, total):
        events.emit(phase, 'Reviewing cohort', completed=completed, total=total)

    return progress


def clinical_qc(args, folder):
    events = args.events
    master = finalized_master(args.study, args.final_qc)
    included = existing(master.with_name('final_included_runs.tsv'))
    events.emit('check', '✓ Final imaging decisions verified')
    events.emit('work', 'Checking scan links, source QC and clinical tables')
    defaults = study_folders(args.study)
    tables = (args.tables or defaults.tables).expanduser().resolve()
    absence = args.st_absence or defaults.review / 'confirmed-st-absence.csv'
    inputs = merged_study(args.study)
    merged = (merge_receipt(inputs)).is_file()
    age_file, merged_source, mapping = None, None, None
    if merged:
        from support.workflow._archive_review import merged_mapping
        mapping = merged_mapping(inputs)
        use_tables = not args.tables and not any((tables / name).exists() for name in ('DXSUM.csv', 'PTDEMOG.csv'))
        use_absence = not args.st_absence and not absence.exists()
        if use_tables or use_absence:
            receipt = json.loads((merge_receipt(inputs)).read_text())
            if any(name.startswith('archived-clinical/') for name in receipt['files']):
                from support.workflow._archive_clinical import verified_clinical
                archived = verified_clinical(inputs, receipt)
                if use_tables:
                    tables = archived
                if use_absence:
                    absence = archived / 'confirmed-st-absence.csv'
        if not args.scan_links or not args.source_qc:
            from support.pipeline._scan_age import merged_inputs
            age_file, merged_source = merged_inputs(inputs, folder, need_age=not args.scan_links,
                                                     need_qc=not args.source_qc)
    elif not args.scan_links or not args.source_qc:
        from support.pipeline._scan_age import direct_inputs
        age_file, merged_source = direct_inputs(args.study, folder, need_age=not args.scan_links,
                                                 need_qc=not args.source_qc)
    links = (existing(args.scan_links) if args.scan_links else
             add_scan_age(args.study, master.with_name('clinical_scan_links.tsv'), folder,
                          age_file=age_file, mapping=mapping))
    if args.scan_links:
        scans = read(links)
        if merged:
            from support.workflow._archive_review import merged_mapping
            mapping = merged_mapping(inputs)
        else:
            mapping = session_index(args.study, (clinical.link_session(scan) for scan in scans))
        for scan in scans:
            if mapping is not None or clinical.link_session(scan).startswith('ses-EPII'):
                mapped_scan(mapping, 'sub-' + clinical.link_subject(scan).replace('_', ''),
                            clinical.link_session(scan), clinical.image_id(scan), scan['Scan_Date'])
    from support.pipeline._session_mapping import study_quality
    source = (args.source_qc or merged_source or study_quality(args.study)).expanduser().resolve()
    dxsum, demog = existing(tables / 'DXSUM.csv'), existing(tables / 'PTDEMOG.csv')
    absence = existing(absence)
    failures = existing(args.conversion_failures) if args.conversion_failures else None
    optional = {k: existing(tables / filename) for k, filename in [('dm', 'DM.csv'), ('adsl', 'ADSL.csv'),
                ('apoe', 'APOERES.csv')] if (tables / filename).is_file()}
    settings(folder / 'clinical-inputs.json', dict(final_qc=master, scan_links=links, source_qc=source,
             dxsum=dxsum, ptdemog=demog, confirmed_st_absence=absence, conversion_failures=failures, **optional))
    for dest, kind, compute in [
        ('clinical', 'clinical_validation_v2',
         lambda out: clinical.process(included, links, dxsum, demog, out,
                                      progress=progress_for(events, 'clinical'), **optional)),
        ('inclusion', 'final_inclusion_validation_v1',
         lambda out: inclusion.process(source, folder / 'clinical', absence, out, failures,
                                       progress=progress_for(events, 'inclusion')))]:
        out = folder / dest
        if out.exists():
            record = verify_bundle(out, kind)
            unchanged(record['inputs_sha256'])
            events.emit('check', f'✓ Existing {dest} records verified')
        else:
            compute(out)
            record = verify_bundle(out, kind)
    audit = folder / 'inclusion/inclusion_audit.tsv'
    review_records(folder, 'clinical', read(audit, ('sub',)), clinical_version='clinical_validation_v2',
                   inclusion_version=record['kind'])
    if events.console is None:
        print(f'Eligibility by image: {audit}')
        return
    counts = Counter(record['summary']['status'])
    participants = {row['sub'] for row in read(audit, ('sub',))}
    unresolved = counts['hold'] + counts['pending']
    if unresolved:
        events.emit('warning', f'{unresolved:,} runs need further eligibility review', count=unresolved)
    events.emit('verified', '✓ Clinical and inclusion records verified · ANALYSIS_READY=False',
                participants=len(participants), records=[('Audit', str(audit))],
                counts=f"Eligible {counts['eligible']:,}  ·  Excluded {counts['excluded']:,}  ·  "
                       f"Held {counts['hold']:,}  ·  Pending {counts['pending']:,}")


def review_inputs(folder, xcpd):
    study = folder.parent
    if (merge_receipt(merged_study(study))).is_file():
        from support.workflow._archive_review import open_review
        return open_review(imaging_path(study), xcpd, review_dir=folder)
    if processing_subjects(study, 'Step05'):
        from support.workflow._archive_review import subject_review
        return subject_review(study, review_dir=folder)
    from support.start._subject_outputs import verified_subjects

    post = processing_path(study, 'Step05')
    app = xcpd.XcpdReview.completed_study(existing(post / 'xcpd.json'))
    verified_subjects(processing_path(study, 'Step04B'))
    verified_subjects(post)
    app.hub = folder / 'postprocessing' / app.config_id
    if app.hub.resolve() != app.hub:
        raise ValueError(f'Redirected review folder: {app.hub}')
    app.hub.mkdir(parents=True, exist_ok=True)
    return app, qc_pairs(post, app), None


def report_cross_dates(folder, identities, events):
    """Summarize the verified review cohort once, before any imaging exclusions."""
    from support.workflow._archive_inputs import check_pair, mapped_row

    rows = []
    seen = set()
    for pair, (sub, ses) in identities.items():
        row = mapped_row(xcpd.load(pair / 'pair_metadata.json'))
        check_pair(row, row['subject_id'], sub)
        if row['bids_session_id'] != ses or row['epi_image_id'] in seen:
            raise ValueError(f'Conflicting or repeated EPI in the review cohort: {sub}/{ses}')
        seen.add(row['epi_image_id'])
        if int(row['interval_days']):
            rows.append(row)
    rows.sort(key=lambda r: (-abs(int(r['interval_days'])), r['subject_id'], r['epi_date'], r['epi_image_id']))
    report = folder / 'cross-date-pairs.tsv'
    if report.is_symlink() or (not rows and report.exists()):
        raise ValueError(f'Unexpected cross-date report. Check the review folder: {report}')
    message = f'Different acquisition dates: {len(rows):,}/{len(identities):,} EPI–T1w pairs'
    if rows:
        fields = ['subject_id', 'bids_session_id', 'epi_image_id', 'epi_date', 't1_image_id', 't1_date',
                  'interval_days']
        stream = StringIO()
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter='\t', lineterminator='\n',
                                extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
        fixed_text(report, stream.getvalue())
        message += f'. See {report}'
    events.emit('check', message)
    if events.console is None:
        print(message)


def cohort_iqms(args, folder):
    """Build the two wide metric tables used by the native seeded R fitter."""
    xcpd.inspect_protocol(LAB)
    app, identities, _ = review_inputs(folder, xcpd)
    events = args.events
    events.emit('check', f'✓ Imaging records verified · {len(identities):,} pairs')
    report_cross_dates(folder, identities, events)
    total = 2 * len(identities)
    completed = 0
    if total:
        events.emit('iqms', 'Reading MRIQC measures', completed=0, total=total)
    cfg = {}
    for modality, modality_dir, metrics in [
            ('bold', 'func', 'aor aqi efc fd_mean dvars_std fwhm_avg snr tsnr'),
            ('T1w', 'anat', 'cjv efc fwhm_avg cnr snr_total tpm_overlap_csf tpm_overlap_gm tpm_overlap_wm')]:
        suffix = '_T1w' if modality == 'T1w' else ''
        fields = {m: m + suffix for m in metrics.split()}
        stream = StringIO()
        writer = csv.DictWriter(stream, fieldnames=['participant_id', 'ses_id', *fields.values()], delimiter='\t',
                                lineterminator='\n')
        writer.writeheader()
        for pair, (sub, ses) in identities.items():
            base = pair / 'mriqc' / sub / ses / modality_dir
            files = list(base.glob(f'{sub}_{ses}_*{modality}.json'))
            if len(files) != 1:
                raise ValueError(f'Expected one {modality} IQM file in {base}.')
            iqms = json.loads(files[0].read_text())
            writer.writerow(dict(participant_id=sub, ses_id=ses, **{name: iqms.get(m) for m, name in fields.items()}))
            completed += 1
            events.emit('iqms', 'Reading MRIQC measures', completed=completed, total=total)
        cfg['group_' + modality.lower() + '_tsv'] = str(fixed_text(folder / f'iqms-{modality}.tsv', stream.getvalue()))
    config = settings(folder / 'iqms.json', dict(mriqc=cfg))
    target = folder / 'cohort-iqms'
    events.emit('work', 'Computing cohort MRIQC flags with R')
    command = [sys.executable, LAB / 'support/workflow/_00_19_iqm_seeded.py', '--config', config,
               '--out-dir', target, '--execute']
    try:
        result = subprocess.run(command, check=True, text=True,
                                stdout=subprocess.DEVNULL if events.console else None,
                                stderr=subprocess.PIPE if events.console else None)
    except subprocess.CalledProcessError as exc:
        if exc.stderr:
            print(exc.stderr, file=sys.stderr, end='')
        raise
    flags = existing(target / 'all_IQMs_with_QC_flags_clean.tsv')
    rows = read(flags, ('sub', 'ses', 'qc_status_any'))
    if len(rows) != len(identities) or {(row['sub'], row['ses']) for row in rows} != set(identities.values()):
        raise ValueError('MRIQC flag identities differ from the verified cohort.')
    review_records(folder, 'iqms', rows)
    if events.console is None:
        print(f'Review the cohort flags in {flags}')
        return
    # R sends package startup notices and its warning summary to the same stream.
    for line in result.stderr.splitlines():
        match = re.search(r'There (?:was|were) (\d+) warnings?', line)
        if match:
            events.emit('warning', line, count=int(match.group(1)))
        elif line.startswith('Warning'):
            events.emit('warning', line)
    counts = Counter(row['qc_status_any'] for row in rows)
    if counts['missing']:
        events.emit('warning', f"{counts['missing']:,} sessions lack complete MRIQC flags", count=counts['missing'])
    events.emit('verified', '✓ Cohort MRIQC flags saved', participants=len({row['sub'] for row in rows}),
                records=[('MRIQC flags', str(flags))],
                counts=f"Sessions {len(rows):,}  ·  Flagged {counts['excluded']:,}  ·  Missing {counts['missing']:,}")


def review_cohort(app, flags, pointer, *, preview, allow_pending, checks, errors, events=None):
    """Use the final QC rules in a private staging area before publishing a decision."""

    with (app.hub / 'aggregation.lock').open('a') as lock, TemporaryDirectory(dir=app.hub, prefix='.review-') as temp:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if pointer.exists() or pointer.is_symlink():
            raise ValueError(f'A finalization is already recorded in {pointer}. Use clinical to continue.')
        # Keep the real cohort and attempt paths. Only the aggregation output
        # directory changes, so preview and finalize share every QC decision.
        staged = copy(app)
        staged.hub = Path(temp)
        visual = app.hub / 'visual_review.tsv'
        edited = staged.hub / visual.name
        if visual.exists():
            shutil.copyfile(visual, edited)
        original = sha(edited) if edited.exists() else None
        flags_hash = sha(flags)
        rows = staged.aggregate(cohort_ready=True, mriqc_flags=str(flags), phase_checks=checks,
                                progress=progress_for(events, 'review'))
        if not rows:
            raise ValueError('No completed runs available for cohort review.')
        if sha(flags) != flags_hash or (sha(visual) if visual.exists() else None) != original:
            raise ValueError('Review inputs changed during aggregation. Repeat preview.')
        if original:
            history = app.hub / 'manual_review_history' / (original + '.tsv')
            history.parent.mkdir(exist_ok=True)
            if not history.exists():
                os.link(staged.hub / 'manual_review_history' / history.name, history)
            if sha(history) != original:
                raise ValueError(f'Cannot verify the archived visual review in {history}.')
        review_hash = sha(edited)
        if original != review_hash:
            edited.replace(visual)
        report = app.hub / 'review-preview.tsv'
        columns = [*xcpd.KEYS, 'ptid', 'epi_image_id', 'mt1_image_id',
                   'review_reason', 'euler_qc_status', 'euler_qc_reason', 'euler_reference_subjects',
                   'mriqc_flag_status', 'mriqc_exclude_flag', *xcpd.PHASE_FIELDS,
                   'phase_review_status', 'phase_review_reason',
                   'visual_qc_status', 'euler_visual_qc_status', 'provisional_status', 'reason']
        xcpd.tsv(report, [dict(r, provisional_status=r['final_qc_status'], reason=r['final_exclusion_reason'])
                          for r in rows], columns)
        for row in rows:
            if row['phase_qc_status'] == 'mismatch':
                errors.add(f"{row['phase_qc_reason']} Phase review: {row['phase_review_status']}.",
                           status='Held' if row['phase_review_status'] == 'pending' else 'Reviewed',
                           subject=row['ptid'], epi=row['epi_image_id'], t1=row['mt1_image_id'],
                           session=row['ses'], evidence=report)
        counts = Counter(r['final_qc_status'] for r in rows)
        pending = counts['pending_review']
        rich = events is not None and events.console is not None
        if rich:
            if pending:
                events.emit('warning', f'{pending:,} runs still require review', count=pending)
            if counts['processing_failed']:
                events.emit('warning', f"{counts['processing_failed']:,} runs failed processing checks",
                            count=counts['processing_failed'])
            summary = dict(participants=len({r['sub'] for r in rows}), pending=pending,
                           counts=f"Included {counts['include']:,}  ·  Excluded {counts['exclude']:,}  ·  "
                                  f"Pending {pending:,}  ·  Processing failed {counts['processing_failed']:,}")
        else:
            print(f'Pending reviews: {pending}/{len(rows)}. Review {report}.')
            if preview or (pending and not allow_pending):
                print(f'Record any required visual and phase decisions in {visual}.')
        if preview:
            review_records(pointer.parent, 'preview', rows, config_id=app.config_id)
            if rich:
                events.emit('verified', '✓ Provisional decisions saved',
                            records=[('Preview', str(report)), ('Edit review', str(visual))], **summary)
            return
        if pending and not allow_pending:
            if rich:
                events.emit('work', f'Review {report} and update {visual}')
            raise ValueError('Complete pending reviews and repeat preview, or use --allow-pending '
                             'to keep pending runs out of clinical eligibility.')
        result, = (staged.hub / 'finalizations').iterdir()
        destination = app.hub / 'finalizations' / result.name
        destination.parent.mkdir(exist_ok=True)
        if destination.exists():
            raise ValueError(f'Finalization already exists at {destination}.')
        if sha(visual) != review_hash or sha(flags) != flags_hash:
            raise ValueError('Review inputs changed before finalization. Repeat preview.')
        result.rename(destination)
        master = destination / 'final_qc_master.tsv'
        review_records(pointer.parent, 'finalize', read(master), config_id=app.config_id,
                       allow_pending=allow_pending)
        settings(pointer, dict(final_qc=str(master), sha256=sha(master), pending_reviews=pending,
                               allow_pending=allow_pending, mriqc_flags_sha256=flags_hash, review_sha256=review_hash))
        if rich:
            if pending:
                events.emit('work', 'Pending runs remain outside clinical eligibility')
            events.emit('verified', '✓ Final imaging decisions recorded',
                        records=[('QC master', str(master)), ('Receipt', str(pointer))], **summary)
        else:
            print(f'Final imaging decisions: {master}')


def finalize(args, folder):
    preview = args.action == 'preview'
    if not preview and not args.cohort_complete:
        raise ValueError('Finish cohort and visual review, then add --cohort-complete.')
    flags = existing(args.mriqc_flags or folder / 'cohort-iqms/all_IQMs_with_QC_flags_clean.tsv')
    xcpd.inspect_protocol(LAB)
    app, identities, checks = review_inputs(folder, xcpd)
    args.events.emit('check', '✓ Cohort records and MRIQC flags located')
    if args.mriqc_flags:
        # Supplied MRIQC flags allow review without running the local iqms action.
        report_cross_dates(folder, identities, args.events)
    args.events.emit('work', 'Checking phase encoding, Euler metrics and visual review')
    review_cohort(app, flags, folder / 'finalization.json', preview=preview, allow_pending=args.allow_pending,
                  checks=checks if checks is not None else phase_checks(imaging_path(args.study), identities),
                  errors=args.errors, events=args.events)
