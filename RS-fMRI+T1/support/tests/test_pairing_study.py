"""Exercise the anatomical-reference study on synthetic records only."""
import json
from pathlib import Path
import runpy
import subprocess
import sys

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[2]
tool = runpy.run_path(str(LAB / 'support/workflow/00_25_pairing_study.py'))
from support.pipeline._shared import read, sha, write
from support.start._study import STEP2_DIR, STEP3_DIR
from support.workflow import _pairing_cohort as cohort
from support.workflow import _paired_connectivity as fc


def run(action, source, out, *flags):
    args = tool['parser']().parse_args(list(map(str, [action, source, '--out', out, *flags])))
    tool['execute'](args)
    return json.loads((out / 'artifact.json').read_text())['summary']


@pytest.fixture(scope='module')
def study(tmp_path_factory):
    folder = tmp_path_factory.mktemp('pairing') / 'synthetic source'
    subprocess.run([sys.executable, LAB / 'support/reproducibility/00_24_run_pairing_example.py',
                    '--root', folder], check=True)
    return folder


PERSON = '999_S_9999'


def history(tmp_path):
    path = tmp_path / 'history.tsv'
    write(path, [dict(ptid=PERSON, status='unprocessed', evidence='synthetic log review', advisory_clear='yes')])
    return path


def test_replay_keeps_counts_and_observed_acquisitions_separate(study, tmp_path):
    path = tmp_path / 'outcomes.tsv'
    observations = [dict(ptid=PERSON, epi_image_id='I201', epi_date='2020-01-09',
                         t1_image_id='101', status='eligible', age='74', diagnosis='CN')]
    write(path, observations)
    result = tmp_path / 'compare'
    stats = run('compare-pairing', study, result, '--observations', path)
    assert stats['has_observations'] and stats['candidate_epis'] == 3
    counts = {r['policy']: r for r in read(result / 'policy_counts.tsv')}
    assert list(counts) == list(cohort.POLICIES)
    assert [r['epis'] for r in counts.values()] == ['1', '2', '2', '2', '2', '3']
    wide = counts['unrestricted']
    assert wide['participants'] == wide['added_epis'] == wide['longitudinal'] == wide['held'] == '1'
    assert wide['added_longitudinal'] == wide['added_observed_completed'] == '1'
    assert cohort.reviewed_history(result / 'history_template.tsv') == {PERSON: 'unknown'}
    assert len(read(result / 'observations_template.tsv')) == 4
    replay = tmp_path / 'replay'
    run('compare-pairing', study, replay, '--observations', result / 'observations_template.tsv')
    assert read(replay / 'policy_counts.tsv') == read(result / 'policy_counts.tsv')
    assert wide['observed_completed'] == wide['observed_eligible'] == '1'
    assert wide['added_participants'] == '0'
    assert counts['past_only']['observed_completed'] == '0'
    assert counts['past_only']['unknown'] == '3'
    assert any(r['group'] == 'CN' and r['mean_age'] == '74.0' for r in read(result / 'composition.tsv'))
    with pytest.raises(ValueError, match='new output'):
        run('compare-pairing', study, result)
    write(path, observations * 2)
    with pytest.raises(ValueError, match='repeated'):
        run('compare-pairing', study, tmp_path / 'bad', '--observations', path)
    with pytest.raises(ValueError, match='source changed'):
        run('paper-report', result, tmp_path / 'report')


def test_inclusive_boundaries_holds_and_history(study, tmp_path):
    _, epis, grouped = cohort.inventory(study)
    first = next(e for e in epis if e['EPI_IMAGE_ID'] == '200')
    link, = [r for r in grouped[first['EPI_KEY']] if not r['SAME_DATE']]
    for limit in (90, 180, 365):
        candidate = dict(link, ABS_DATE_GAP_DAYS=limit, SIGNED_T1_MINUS_EPI_DAYS=limit)
        assert cohort.choose(first, [candidate], limit)[0]
        assert not cohort.choose(first, [candidate], limit-1)[0]
        assert not cohort.choose(first, [candidate], past=True)[0]
        flagged = dict(first, REVIEW_FLAGS='epi_source:duplicate_series_uid_review')
        assert not cohort.choose(flagged, [candidate], limit)[0]
    for state in (None, 'active', 'unknown', 'completed', 'failed', 'started', 'advisory_hold'):
        choices, _, eligible = cohort.sample(epis, grouped, {PERSON: state} if state else {}, set(), 20, 1123)
        assert choices == [] and eligible == 0
    for evidence, clear in [('unknown', 'yes'), ('verified', 'no'), (' ', 'yes')]:
        path = tmp_path / 'prior.tsv'
        write(path, [dict(ptid=PERSON, status='unprocessed', evidence=evidence, advisory_clear=clear)])
        assert cohort.reviewed_history(path)[PERSON] != 'unprocessed'


def test_previous_session_disqualifies_a_whole_participant(study, tmp_path):
    prior = tmp_path / 'prior'
    (prior / 'logs/20261011_fmriprep_sub-999S9999_ses-other').mkdir(parents=True)
    out = tmp_path / 'empty'
    stats = run('plan-paired-pilot', study, out, '--history', history(tmp_path), '--prior-study', prior)
    assert stats['selected'] == stats['planned_runs'] == 0 and stats['shortfall'] == 20
    assert not (out / 'reference').exists()
    assert {r['history'] for r in read(out / 'screening.tsv')} == {'prior_study_record'}
    with pytest.raises(ValueError, match='unique participant'):
        run('evaluate-paired-fc', out, tmp_path / 'invalid')


def test_two_real_bindings_and_incomplete_report(study, tmp_path):
    base = sha(cohort.selection_path(study))
    pilot = tmp_path / 'pilot'
    comparison = tmp_path / 'comparison'
    run('compare-pairing', study, comparison)
    stats = run('plan-paired-pilot', study, pilot, '--history', history(tmp_path))
    assert stats['shortfall'] == 19 and stats['planned_runs'] == 2 and not stats['imaging_executed']
    assert (pilot / 'download_ids.txt').read_text().splitlines() == ['I100', 'I101', 'I200']
    plan, = read(pilot / 'plan.tsv')
    assert (plan['reference'], plan['alternative'], plan['signed_gap_days']) == ('100', '101', '10')
    bids = LAB / '🔴03-bids/code/02_00_prepare_bids.py'
    prepare = LAB / '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'
    hashes = set()
    subprocess.run([sys.executable, LAB / 'support/reproducibility/00_24_run_pairing_example.py',
                    '--root', study, '--pilot-inputs', pilot], check=True)
    for arm in cohort.ARMS:
        root = pilot / arm
        input_root = root / STEP2_DIR
        bids_root = root / STEP3_DIR
        copied = {p.relative_to(root).as_posix(): sha(p) for p in input_root.rglob('*')
                  if p.is_file()}
        assert len(copied) == 4
        subprocess.run([sys.executable, bids, root, input_root, '--bids', bids_root], check=True)
        assert not (bids_root / 'sourcedata').exists()
        mapping = bids_root / 'sub-999S9999/sub-999S9999_mapping.json'
        data = json.loads(mapping.read_text())
        session, = data['Sessions']
        assert session['BatchID'] == arm
        assert session['FMRI']['ImageID'] == '200' and session['T1']['ImageID'] == plan[arm]
        mapped, output_inodes = set(), set()
        for role in ('FMRI', 'T1'):
            scan = session[role]
            for ext in ('.nii.gz', '.json'):
                source = (input_root / scan['OriginalStem']).with_suffix(ext)
                target = (bids_root / scan['BIDSStem']).with_suffix(ext)
                name = source.relative_to(root).as_posix()
                mapped.add(name)
                assert source.is_file() and sha(source) == copied[name]
                assert target.is_file() and not source.samefile(target)
                if ext == '.json':
                    assert scan['OriginalJSONSHA256'] == copied[name]
                else:
                    assert sha(target) == copied[name]
                    output_inodes.add(target.stat().st_ino)
        assert mapped == set(copied) and len(output_inodes) == 2
        from support.pipeline._participant_metadata import participant_rows
        for record in participant_rows(mapping):
            iid = record['SOURCE_IMAGE_ID']
            source_json = input_root / (record['ORIGINAL_NIFTI'].removesuffix('.nii.gz') + '.json')
            sidecar = (bids_root / record['BIDS_NIFTI']).with_suffix('').with_suffix('.json')
            assert sha(source_json) == record['ORIGINAL_JSON_SHA256']
            assert sha(sidecar) == record['CONVERTED_JSON_SHA256']
            expected = dict(json.loads(source_json.read_text()), ADNISubjectID=PERSON, ImageID=iid,
                            StudyDate=record['STUDY_DATE'])
            if record['MODALITY'] == 'EPI':
                expected.update(TaskName='rest', MatchedT1ImageID=plan[arm])
            else:
                expected['MatchedFMRIImageID'] = '200'
            assert json.loads(sidecar.read_text()) == expected
        subprocess.run([sys.executable, prepare, root], check=True)
        receipt = root / 'Step04A_preparation/binding/07.binding-receipt.json'
        bound = fc.binding.verify_plan(receipt, PERSON + ':2020-01-01:I200')
        assert bound['t1_image_id'] == plan[arm]
        hashes.add((bound['epi']['NIFTI_SHA256'], bound['epi']['JSON_SHA256']))
    assert len(hashes) == 2 and len({nifti for nifti, _ in hashes}) == 1
    assert sha(cohort.selection_path(study)) == base
    check = tmp_path / 'inputs'
    assert run('verify-paired-inputs', pilot, check)['matched'] == 1
    assert (check / 'matched_keys.txt').read_text().splitlines() == [PERSON + ':2020-01-01:I200']
    review = tmp_path / 'review'
    assert run('prepare-paired-review', pilot, review)['unverified'] == 2
    failures = tmp_path / 'failures.tsv'
    write(failures, [dict(ptid=PERSON, arm='alternative', epi_image_id='I200', t1_image_id='I101', evidence='log')])
    evaluation = tmp_path / 'evaluation'
    result = run('evaluate-paired-fc', pilot, evaluation, '--failures', failures)
    assert result['run_status'] == {'failed': 1, 'unobserved': 1}
    assert result['observed_failure_fraction'] == 1 and result['technical_mae']['mean'] is None
    report = tmp_path / 'report'
    assert run('paper-report', comparison, report, '--evaluation', evaluation)['figures'] == ['cohort_retention.png']
    assert 'Unavailable' in (report / 'report.md').read_text() and PERSON not in (report / 'report.md').read_text()
    (pilot / 'plan.tsv').write_text('changed')
    with pytest.raises(ValueError, match='artifact changed'):
        run('evaluate-paired-fc', pilot, tmp_path / 'changed')


def test_matched_edges_and_participant_level_uncertainty():
    edge = np.zeros(32640)
    edge[0] = .3
    a = dict(bold_hash='same', frames=(1, 3), profile=dict(seed=1123), labels=['a'], edges=edge)
    b = dict(a, edges=-edge)
    result = fc.paired_difference(a, b)
    assert result['mae'] == pytest.approx(.6 / 32640)
    assert result['correlation'] == pytest.approx(-1)
    assert fc.paired_difference(dict(a, t1_hash='copy'), dict(b, t1_hash='copy')) == 'identical_t1_payload'
    for field, reason in [('labels', 'different_roi_order'), ('frames', 'different_retained_frames'),
                          ('profile', 'different_processing_profile'), ('bold_hash', 'different_bold')]:
        assert fc.paired_difference(a, dict(b, **{field: 'other'})) == reason
    assert fc.estimate([.02], .01)['ci95'] is None
    est = fc.estimate([.01, .02, .03], .01)
    assert est['mean'] == pytest.approx(.02) and est['estimated_complete_pairs'] == 4
    assert est['ci95'] == pytest.approx([-.0048414, .0448414], abs=1e-6)


def test_scored_report_uses_unique_participants(study, tmp_path, monkeypatch):
    pilot = tmp_path / 'pilot'
    comparison = tmp_path / 'comparison'
    run('compare-pairing', study, comparison)
    run('plan-paired-pilot', study, pilot, '--history', history(tmp_path))

    def exports(path, inputs, planned):
        assert planned['200'][0] == PERSON
        return {'200': dict(status='computed', bold_hash='same', profile={}, labels=['a'], frames=[1, 3],
                            edges=np.linspace(-.3, .3, 32640) + (.1 if path.name == 'alternative' else 0),
                            dice=.9, min_coverage=.8, mean_fd=.1, dvars=.5, duration_sec=240, xcpd_qc='pass')}

    monkeypatch.setattr(fc, 'verified_exports', exports)
    evaluation = tmp_path / 'evaluation'
    result = run('evaluate-paired-fc', pilot, evaluation)
    assert result['technical_mae']['mean'] == pytest.approx(.1)
    assert result['reviewed_mae']['n'] == 0
    out = tmp_path / 'paper'
    report = run('paper-report', comparison, out, '--evaluation', evaluation)
    assert report['comparable_pairs'] == 1 and 'paired_sensitivity.png' in report['figures']
    assert all(PERSON not in f.read_text() for f in out.glob('*.tsv'))
