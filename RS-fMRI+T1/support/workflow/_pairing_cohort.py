"""Compare anatomical reference policies and plan prospective, isolated study arms."""
from importlib import import_module
from pathlib import Path
from collections import Counter, defaultdict
import hashlib
import json
import math
import random
import re

from support.pipeline._shared import read, sha, snapshot, write
from support.start._step_paths import derivative_root, processing_path, processing_subjects, selected_data, step_path, study_folders
selection = import_module('🔴01-selection.code.image_selection._01_04_select_images')
from support.pipeline import _scan_contract as _selection_identity
VERSION = _selection_identity.VERSION
image_id = _selection_identity.image_id
scan_date = _selection_identity.scan_date
from support.pipeline._bound_plans import proof_files, verify_plan

POLICIES = {'same_day': 0, 'days_90': 90, 'days_180': 180, 'days_365': 365,
            'unrestricted': None, 'past_only': None}
ARMS = ('reference', 'alternative')
PLAN_FIELDS = ('ptid', 'epi_image_id', 'epi_date', 'reference', 'reference_date',
               'alternative', 'alternative_date', 'signed_gap_days', 'phase', 'vendor', 'model')
SEED = 1123


def selection_path(study):
    return selected_data(study) / '07.run-manifest.json'


def inventory(study, inputs=None):
    receipt = selection_path(study)
    proof = proof_files(receipt)
    if proof.get('kind') != VERSION:
        raise ValueError('Use a current Step 1 Image ID selection receipt.')
    if inputs is not None:
        for group in ('inputs', 'outputs'):
            inputs.update({entry['path']: entry['sha256'] for entry in proof[group].values()})
    outputs = proof['outputs']
    images = read(outputs['candidates']['path'], ['IMAGE_ID', 'MODALITY', 'PAIR_SELECTED'])
    policy = json.loads(Path(outputs['policy']['path']).read_text())
    selection.pairing.load_policy(policy)
    _, links, epis = selection.pairing.build_pairs(images)
    grouped = defaultdict(list)
    for link in links:
        grouped[link['EPI_KEY']].append(link)
    if not epis:
        raise ValueError('No BOLD candidates in the selection inventory.')
    # Check that the current ranker reproduces the signed selection before varying its window.
    limit = policy['cross_date_candidate_window_days']
    rows = read(outputs['mapping']['path'])
    observed = {(r['subject_id'], image_id(r['epi_image_id']), image_id(r['t1_image_id']),
                 r['epi_date'], r['t1_date']) for r in rows}
    expected = set()
    for epi in epis:
        link, _ = choose(epi, grouped[epi['EPI_KEY']], limit)
        if link:
            expected.add((epi['PTID'], epi['EPI_IMAGE_ID'], link['T1_IMAGE_ID'],
                          epi['MRI_STUDY_DATE'], link['T1_STUDY_DATE']))
    if expected != observed or len(rows) != len(expected) or len(expected) != proof['summary']['selected_pairs']:
        raise ValueError('Step 1 mapping disagrees with replayed selection.')
    return proof, epis, grouped


def choose(epi, links, window=None, *, past=False, alternate=False):
    """Vary the T1 pool only. Preserve EPI and global UID holds from the full inventory."""
    pool = [dict(r) for r in links if (window is None or r['ABS_DATE_GAP_DAYS'] <= window)
            and (not past or r['SIGNED_T1_MINUS_EPI_DAYS'] <= 0)
            and (not alternate or not r['SAME_DATE'])]
    top, status = selection.pairing.propose(pool)
    blockers = {x for x in epi['REVIEW_FLAGS'].split(';') if x.startswith('epi_source:') or x in {
        'duplicate_epi_series_uid_review', 'epi_series_uid_missing', 'protocol_extension_review',
        'epi_original_QC_or_NFQ_pending', 'epi_source_blocked'}}
    if status not in ('same_day_proposed', 'cross_date_proposed'):
        blockers.add(status)
    for row in top:
        blockers.update(filter(None, row['REVIEW_FLAGS'].split(';')))
    if blockers:
        return None, ';'.join(sorted(blockers))
    return top[0], status


def observations(path, epis, grouped):
    """Optional reviewed outcomes. Never borrow completion from a different T1."""
    outcomes, clinical = {}, {}
    if path is None:
        return outcomes, clinical
    valid = {(e['PTID'], e['EPI_IMAGE_ID'], e['MRI_STUDY_DATE']): e['EPI_KEY'] for e in epis}
    for row in read(path, ['ptid', 'epi_image_id', 'epi_date', 't1_image_id', 'status']):
        key = valid.get((row['ptid'], image_id(row['epi_image_id']), scan_date(row['epi_date'])))
        tid = image_id(row['t1_image_id'])
        if not key or tid not in {r['T1_IMAGE_ID'] for r in grouped[key]} or (key, tid) in outcomes:
            raise ValueError('Unmatched or repeated observed pair.')
        status = row['status']
        if status not in {'pending', 'failed', 'completed', 'excluded', 'eligible', 'unknown'}:
            raise ValueError('Unknown processing status.')
        age = row.get('age', '')
        if age and (not math.isfinite(float(age)) or float(age) <= 0):
            raise ValueError('Invalid age.')
        values = (age, row.get('diagnosis', '') or 'unknown')
        if clinical.setdefault(key, values) != values:
            raise ValueError('Conflicting clinical metadata for an EPI.')
        outcomes[key, tid] = status
    return outcomes, clinical


def summarize(policy, selected, total, same):
    visits = defaultdict(set)
    for r in selected:
        visits[r['ptid']].add(r['epi_date'])
    observed = Counter(r['observed_status'] for r in selected)
    same_dates = defaultdict(set)
    for person, day in same.values():
        same_dates[person].add(day)
    new_scans = [r for r in selected if r['epi_image_id'] not in same]
    complete = {'eligible', 'excluded', 'completed'}
    return dict(policy=policy, candidate_epis=total, participants=len(visits), epis=len(selected),
                longitudinal=sum(len(days) >= 2 for days in visits.values()), held=total-len(selected),
                added_epis=len(new_scans), added_participants=len(set(visits) - set(same_dates)),
                added_longitudinal=sum(len(days) >= 2 and len(same_dates[p]) < 2 for p, days in visits.items()),
                observed_completed=sum(observed[k] for k in complete),
                added_observed_completed=sum(r['observed_status'] in complete for r in new_scans),
                observed_eligible=observed['eligible'], observed_excluded=observed['excluded'],
                observed_failed=observed['failed'], observed_pending=observed['pending'],
                unknown=observed['unknown'])


def compare(args, out, inputs):
    _, epis, grouped = inventory(args.study, inputs)
    outcomes, clinical = observations(args.observations, epis, grouped)
    decisions, counts, groups, same, pairs = [], [], [], {}, {}
    for policy, window in POLICIES.items():
        selected = []
        for e in epis:
            key = e['EPI_KEY']
            link, reason = choose(e, grouped[key], window, past=policy == 'past_only')
            tid = link['T1_IMAGE_ID'] if link else ''
            age, dx = clinical.get(key, ('', 'unknown'))
            item = dict(policy=policy, ptid=e['PTID'], epi_image_id=e['EPI_IMAGE_ID'],
                        epi_date=e['MRI_STUDY_DATE'], t1_image_id=tid, decision='selected' if link else 'held',
                        reason=reason, signed_gap_days=link['SIGNED_T1_MINUS_EPI_DAYS'] if link else '',
                        observed_status=outcomes.get((key, tid), 'unknown'), site=e['PTID'][:3],
                        phase=e['EPI_PHASE'], vendor=e['EPI_MANUFACTURER'], model=e['EPI_SCANNER_MODEL'],
                        age=age, diagnosis=dx)
            decisions.append(item)
            if link:
                selected.append(item)
                pairs[key, tid] = dict(ptid=e['PTID'], epi_image_id=e['EPI_IMAGE_ID'],
                                       epi_date=e['MRI_STUDY_DATE'], t1_image_id=tid,
                                       status=item['observed_status'], age=age, diagnosis=dx if dx != 'unknown' else '')
                if policy == 'same_day':
                    same[item['epi_image_id']] = (item['ptid'], item['epi_date'])
        counts.append(summarize(policy, selected, len(epis), same))
        for label, rows in [('selected', selected),
                            ('added', [r for r in selected if r['epi_image_id'] not in same])]:
            for field in ('site', 'phase', 'vendor', 'model', 'diagnosis'):
                buckets = defaultdict(list)
                for row in rows:
                    buckets[row[field] or 'unknown'].append(row)
                for group, records in sorted(buckets.items()):
                    ages = [float(r['age']) for r in records if r['age']]
                    groups.append(dict(policy=policy, population=label, field=field, group=group,
                                       epis=len(records), participants=len({r['ptid'] for r in records}),
                                       age_n=len(ages), mean_age=sum(ages)/len(ages) if ages else ''))
    write(out / 'policy_counts.tsv', counts)
    write(out / 'decisions.tsv', decisions)
    write(out / 'observations_template.tsv', pairs.values(),
          ['ptid', 'epi_image_id', 'epi_date', 't1_image_id', 'status', 'age', 'diagnosis'])
    write(out / 'history_template.tsv', [dict(ptid=p, status='unknown', evidence='', advisory_clear='unknown')
          for p in sorted({e['PTID'] for e in epis})])
    write(out / 'composition.tsv', groups, ['policy', 'population', 'field', 'group', 'epis',
                                          'participants', 'age_n', 'mean_age'])
    return dict(candidate_epis=len(epis), policies=len(counts),
                has_observations=any(r['status'] != 'unknown' for r in pairs.values()),
                selection_sha256=inputs[str(selection_path(args.study))])


def reviewed_history(path):
    people = {}
    for row in read(path, ('ptid', 'status', 'evidence', 'advisory_clear')):
        person, state = row['ptid'], row['status']
        if not re.fullmatch(r'\d{3}_S_\d{4,}', person) or person in people:
            raise ValueError('Invalid or duplicate participant in processing history.')
        if state not in ('unprocessed', 'active', 'started', 'failed', 'completed', 'unknown'):
            raise ValueError('Unrecognized history state.')
        if row['advisory_clear'] != 'yes':
            state = 'advisory_hold'
        if row['evidence'].strip().lower() in ('', 'unknown', 'none', 'n/a'):
            state = 'unknown'
        people[person] = state
    return people


def previous_cases(studies, inputs):
    """Catch conflicts with local case, derivative and cohort records, even after a failure."""
    seen = set()
    for study in studies:
        if not study.is_dir():
            raise ValueError('Missing prior study directory.')
        scoped = processing_subjects(study, 'Step04B')
        seen.update(scoped)
        seen.update(processing_subjects(study, 'Step05'))
        folder = processing_path(study, 'Step04B')
        cohort = folder / 'cohort.json'
        if cohort.exists():
            inputs.update(snapshot([cohort]))
            seen.update(key.split(':')[0] for key in json.loads(cohort.read_text())['epi_keys'])
        for p in folder.glob('cases/*/pair/verified-config.yaml'):
            import yaml
            inputs.update(snapshot([p]))
            seen.add(yaml.safe_load(p.read_text())['epi_key'].split(':')[0])
        for p in folder.glob('results/*/*/pair_metadata.json'):
            inputs.update(snapshot([p]))
            seen.add(json.loads(p.read_text())['ptid'])
        for base, pattern in ((study, 'derivatives/*/sub-*'), (study, 'runs/*'), (study, 'results/*'),
                              (folder, 'results/*'), (derivative_root(folder), '*/sub-*'),
                              (derivative_root(processing_path(study, 'Step05')), '*/sub-*')):
            for p in base.glob(pattern):
                m = re.fullmatch(r'(?:sub-)?(?:ADNI)?(\d{3})_?S_?(\d{4,})', p.name)
                if m:
                    seen.add('_S_'.join(m.groups()))
        for p in study.glob('logs/*'):
            m = re.search(r'sub-(?:ADNI)?(\d{3})_?S_?(\d{4,})(?!\d)', p.name)
            if m:
                seen.add('_S_'.join(m.groups()))
    return seen


def sample(epis, grouped, history, prior, target, seed):
    """Choose one eligible EPI per person, then rotate through vendor and gap strata."""
    by_subject, strata, audit = defaultdict(list), defaultdict(list), []
    for e in epis:
        ptid = e['PTID']
        state = 'prior_study_record' if ptid in prior else history.get(ptid, 'unknown')
        links = grouped[e['EPI_KEY']]
        ref, ref_reason = choose(e, links, 0)
        alt, alt_reason = choose(e, links, alternate=True)
        row = dict(ptid=ptid, epi_image_id=e['EPI_IMAGE_ID'], history=state,
                   reference=ref_reason, alternative=alt_reason, selected=False)
        audit.append(row)
        if state != 'unprocessed' or not ref or not alt:
            continue
        item = dict(ptid=ptid, epi_image_id=e['EPI_IMAGE_ID'], epi_date=e['MRI_STUDY_DATE'],
                    reference=ref['T1_IMAGE_ID'], reference_date=ref['T1_STUDY_DATE'],
                    alternative=alt['T1_IMAGE_ID'], alternative_date=alt['T1_STUDY_DATE'],
                    signed_gap_days=alt['SIGNED_T1_MINUS_EPI_DAYS'], phase=e['EPI_PHASE'],
                    vendor=e['EPI_MANUFACTURER'], model=e['EPI_SCANNER_MODEL'])
        by_subject[ptid].append((item, row))
    rng = random.Random(seed)
    for ptid in sorted(by_subject):
        item, row = rng.choice(sorted(by_subject[ptid], key=lambda pair: pair[0]['epi_image_id']))
        band = sum(abs(item['signed_gap_days']) > k for k in (90, 180, 365))
        strata[item['vendor'], band].append((item, row))
    selected = []
    for group in strata.values():
        rng.shuffle(group)
    while strata and len(selected) < target:
        keys = sorted(strata)
        rng.shuffle(keys)
        for key in keys:
            item, row = strata[key].pop()
            row['selected'] = True
            selected.append(item)
            if not strata[key]:
                del strata[key]
            if len(selected) == target:
                break
    return selected, audit, len(by_subject)


def prepare_arm(proof, plan, arm, root):
    """Rerun the real selector on an explicit experimental subset, never edit a receipt."""
    config = json.loads(Path(proof['inputs']['config']['path']).read_text())
    ids = {row[field] for row in plan for field in ('epi_image_id', arm)}
    directory = study_folders(root).collections
    directory.mkdir(parents=True)
    collections = []
    for i, entry in enumerate(config['collections']):
        source = Path(entry['path']).resolve()
        if str(source) != proof['inputs'][f'collection_{i}']['path']:
            raise ValueError('Selection collection differs from recorded source.')
        rows = [r for r in read(source) if image_id(selection.cell(r, 'IMAGE_ID', entry.get('columns', {}))) in ids]
        if rows:
            dest = directory / f'{i}{source.suffix}'
            write(dest, rows)
            collections.append({**entry, 'path': str(dest)})
    # Every planned pair has already passed full-pool source QC, holds and tie checks.
    # Only included source rows are copied. Do not relax the original exclusion ledger.
    qc = Path(proof['inputs']['source_qc_receipt']['path']).parent
    folder = step_path(root, 'Step01')
    cfg = dict(collections=collections, source_qc=str(qc), output_dir=str(selected_data(root)))
    if config.get('confirmed_exclusions'):
        excluded = read(proof['inputs']['confirmed_exclusions']['path'])
        if any(image_id(r['IMAGE_ID']) in ids for r in excluded):
            raise ValueError('Pilot selection conflicts with an exclusion.')
    file = folder / 'selection.json'
    file.parent.mkdir(exist_ok=True)
    file.write_text(json.dumps(cfg, indent=2) + '\n')
    selection.run(file, metadata_dir=selected_data(root))
    receipt = selection_path(root)
    generated = proof_files(receipt)
    actual = {(r['subject_id'], image_id(r['epi_image_id']), image_id(r['t1_image_id']),
               r['epi_date'], r['t1_date']) for r in read(generated['outputs']['mapping']['path'])}
    expected = {(r['ptid'], r['epi_image_id'], r[arm], r['epi_date'], r[arm+'_date']) for r in plan}
    if actual != expected:
        raise ValueError('Experimental Step 1 selection does not match the plan.')
    return sha(receipt)


def pilot(args, out, inputs):
    if not 1 <= args.target <= 20:
        raise ValueError('The pilot supports 1–20 previously unprocessed participants.')
    proof, epis, grouped = inventory(args.study, inputs)
    history = reviewed_history(args.history)
    prior = previous_cases([args.study, *args.prior_study], inputs)
    selected, audit, eligible = sample(epis, grouped, history, prior, args.target, args.seed)
    out.mkdir(mode=0o700)
    write(out / 'plan.tsv', selected, PLAN_FIELDS)
    write(out / 'screening.tsv', audit)
    ids = {row[k] for row in selected for k in ('epi_image_id', *ARMS)}
    (out / 'download_ids.txt').write_text(''.join('I'+iid+'\n' for iid in sorted(ids, key=int)))
    arms = {arm: prepare_arm(proof, selected, arm, out / arm) for arm in ARMS} if selected else {}
    return dict(target=args.target, eligible=eligible, selected=len(selected), shortfall=args.target-len(selected),
                planned_runs=2*len(selected), seed=args.seed, arm_receipts=arms,
                selection_sha256=inputs[str(selection_path(args.study))], imaging_executed=False)


def bold_signature(plan):
    """Compare the same BOLD acquisition across arms with different anatomical references."""
    epi = plan['epi']
    meta = json.loads(Path(epi['BIDS_JSON_PATH']).read_text())
    digest = epi['JSON_SHA256']
    if 'MatchedT1ImageID' in meta:
        if meta.pop('MatchedT1ImageID') != plan['t1_image_id']:
            raise ValueError('BOLD sidecar names a different T1w reference.')
        digest = hashlib.sha256(json.dumps(meta, sort_keys=True, allow_nan=False).encode()).hexdigest()
    return epi['NIFTI_SHA256'], digest, epi['SERIES_UID']


def selection_digest(bound):
    receipt = bound['inputs']['pairing_receipt']
    if 'verification' not in json.loads(Path(receipt['path']).read_text()).get('inputs', {}):
        return receipt['sha256']
    return proof_files(receipt['path'])['selection_sha256']


def verify_inputs(root, out, inputs, plan):
    """Check the original two study bindings before allocating imaging resources."""
    expected = {f"{p['ptid']}:{p['epi_date']}:I{p['epi_image_id']}": p for p in plan}
    bound = defaultdict(dict)
    for arm in ARMS:
        study = root / arm
        directory = step_path(study, 'Step04A')
        receipt = directory / 'binding/07.binding-receipt.json'
        if any(path != receipt for path in directory.glob('*/07.binding-receipt.json')):
            raise ValueError('Use a pilot with one unambiguous Step 4A binding per arm.')
        inputs.update(snapshot([receipt]))
        proof = proof_files(receipt)
        if selection_digest(proof) != sha(selection_path(study)):
            raise ValueError('Different pilot selection in Step 4A binding.')
        for entry in json.loads(Path(proof['outputs']['plans']['path']).read_text()):
            key = entry['epi_key']
            if key not in expected or arm in bound[key]:
                raise ValueError('Unknown or repeated pilot acquisition.')
            p = expected[key]
            item = verify_plan(receipt, key)
            if (item['ptid'], item['date'], item['epi_image_id'], item['t1_image_id'], item['t1_date']) != (
                    p['ptid'], p['epi_date'], p['epi_image_id'], p[arm], p[arm + '_date']):
                raise ValueError('Step 4A acquisition differs from pilot plan.')
            bound[key][arm] = item
    rows, matched = [], []
    for key in expected:
        cases = bound[key]
        reason = 'missing_binding'
        if len(cases) == 2:
            ref, alt = (cases[a] for a in ARMS)
            if bold_signature(ref) != bold_signature(alt):
                reason = 'different_bold'
            elif ref['t1']['NIFTI_SHA256'] == alt['t1']['NIFTI_SHA256']:
                reason = 'identical_t1_payload'
            else:
                reason = 'matched'
                matched.append(key)
        rows.append(dict(epi_key=key, reference='reference' in cases, alternative='alternative' in cases,
                         status=reason))
    write(out / 'input_checks.tsv', rows)
    (out / 'matched_keys.txt').write_text(''.join(key + '\n' for key in matched))
    return dict(planned=len(plan), matched=len(matched), held=len(plan)-len(matched), imaging_executed=False)
