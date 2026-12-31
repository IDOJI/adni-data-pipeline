"""Exercise normal XCP-D filenames, archive evidence, selection and upstream ComBat."""
from importlib import import_module
from collections import Counter
from pathlib import Path
import json
import runpy
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'support/pipeline'))
from support.pipeline._shared import finish, read, sha, write
s10 = import_module('🔴05-postprocessing-XCP-D.code.internal.xcpd_integrated_qc._04_02_run_xcpd')
connectome = import_module('🔴09-harmonization.code.fc_harmonization._07_02_connectome')
model = import_module('🔴09-harmonization.code.fc_harmonization._07_03_combat_model')
stage = import_module('🔴09-harmonization.code.fc_harmonization._07_01_harmonize_cohort')

LABELS = [f'region-{i:03}' for i in range(256)]


def archive(base, profile, index, *, merged=False):
    site = '998' if index < 8 else '999'
    sub = f'{site}S{9000 + index}'
    ptid = f'{site}_S_{9000 + index}'
    date = '2020-03-17'
    image = str(90000 + index)
    pair = base / 'pairs' / sub
    cid = profile['_config_id']
    row = dict.fromkeys(s10.KEYS, '')
    row.update(sub='sub-' + sub, ses='ses-visit', task='task-rest', ptid=ptid, site=site,
               config_id=cid, epi_image_id=image, epi_date=date, pair_id='pair-' + image,
               final_qc_status='include', final_include='True', xcpd_status='success',
               functional_outputs_valid='True', source_pair=str(pair))
    if merged:
        t1 = str(80000 + index)
        name = f'EPII{image}T1I{t1}'
        pair = base / '03-imaging/results' / ptid / name
        row.update(source_pair=str(pair), pair_id=name, ses='ses-' + name, mt1_image_id=t1, mt1_date=date)
    folder = pair / 's10' / cid
    attempt = folder / 'runs' / s10.run_key(row) / 'attempt-001'
    row['xcpd_attempt'] = str(attempt)
    derivatives = attempt / 'derivatives'
    func = derivatives / row['sub'] / row['ses'] / 'func'
    func.mkdir(parents=True)
    prefix = '_'.join([row['sub'], row['ses'], row['task'], 'atlas-4S256Parcels'])
    fc = func / (prefix + '_stat-pearsoncorrelation_relmat.tsv')
    coverage = func / (prefix + '_stat-coverage_bold.tsv')
    rng = np.random.default_rng(index)
    data = rng.normal(size=(100, 256))
    data += rng.normal(size=(100, 1)) * (0.2 + 0.65 * (site == '999') + 0.12 * (index % 3))
    pd.DataFrame(np.corrcoef(data.T), index=LABELS, columns=LABELS).to_csv(fc, sep='\t', float_format='%.8f')
    pd.DataFrame({'coverage': np.ones(256)}, index=LABELS).to_csv(coverage, sep='\t')
    metadata = dict(ptid=ptid, subject=sub, epi_image_id=image, epi_date=date, pair_id=row['pair_id'],
                    execution_session_label='visit', execution_identity={'fmriprep': {
                        'runner_sha256': '0' * 64, 'image': {'resolved': 'example@sha256:' + '1' * 64}}})
    if merged:
        metadata.update(execution_session_label=row['pair_id'], mt1_image_id=t1, mt1_date=date)
    s10.save(pair / 'pair_metadata.json', metadata)
    s10.save(folder / 'configuration.json', profile)
    execution = dict(row=row, status='success', input_unchanged=True, exit_code=0, config_id=cid)
    valid = {k:row[k] for k in s10.KEYS}
    valid.update(config_id=cid, xcpd_status='success', functional_outputs_valid=True)
    s10.save(attempt / 'execution.json', execution)
    s10.save(attempt / 'output_validation.json', valid)
    s10.save(attempt / 'output_manifest.json', {str(p.relative_to(derivatives)):sha(p) for p in (fc, coverage)})
    evidence = {str(p.relative_to(pair)):sha(p) for p in attempt.glob('*.json')}
    s10.save(folder / 'archive_ready.json', dict(subject=sub, config_id=cid, evidence=evidence,
             status='postprocessing_complete_final_QC_pending',
             runs=[{**valid, 'xcpd_attempt':str(attempt)}]))
    clinical = dict(PTID=ptid, sub=row['sub'], ses=row['ses'], IMAGE_ID='I'+image, MRI_STUDY_DATE=date,
                    SOURCE_MODALITY='EPI', SOURCE_QC_STATUS='pass', CLINICAL_STATUS='pass',
                    INCLUSION_STATUS='eligible', BIOLOGICAL_SEX=('Female','Male')[index % 2],
                    MRI_AGE_YEARS=str(60 + (index * 7) % 13), DIAGNOSIS=str(1 + index % 3))
    scanner = dict(ptid=ptid, date=date, image_id=image, site=site, scanner='system',
                   review_ref='review/' + image, preprocessing_profile='synthetic-profile')
    return clinical, row, scanner


def profile():
    cfg = json.loads((ROOT / '🔴05-postprocessing-XCP-D/code/config/xcpd_linc.seeded.example.json').read_text())
    return {**cfg, '_config_id':cfg['run_id'] + '-' + s10.digest(cfg)[:12]}


def config(tmp_path, records):
    clinical, qc, scanner = zip(*records)
    inc = tmp_path / '9b'
    inc.mkdir()
    write(inc / 'inclusion_audit.tsv', clinical)
    finish(inc, 'final_inclusion_validation_v1', {}, {})
    master = tmp_path / 'final_qc_master.tsv'
    write(master, qc)
    s10.save(master.with_name('summary.json'), dict(cohort_finalization_deferred=False, runs=len(qc),
             counts={'final_qc_status':dict(Counter(r['final_qc_status'] for r in qc))}))
    mapping = tmp_path / 'scanner_map.tsv'
    write(mapping, scanner)
    conf = tmp_path / 'config.json'
    s10.save(conf, dict(inclusion_dir=str(inc), final_qc=str(master), scanner_map=str(mapping),
                        config_id=qc[0]['config_id'], min_batch_size=5, output_dir=str(tmp_path / 'result')))
    return conf


def cli(cfg, *opts):
    return subprocess.run([sys.executable, ROOT / 'support/workflow/00_03_inspect_pipeline.py', 'harmonize-fc',
                           '--config', cfg, *opts], text=True, capture_output=True)


def test_step9_checks_export_before_registering_output(tmp_path):
    from support.start._step_paths import register_step, step_path

    export = register_step(tmp_path, 'Step08', tmp_path / 'Exported scans')
    export.mkdir(exist_ok=True)
    output = tmp_path / 'Custom harmonization'
    master = tmp_path / 'final_qc_master.tsv'
    write(master, [dict(config_id='review-id')])
    s10.save(master.with_name('summary.json'), dict(cohort_finalization_deferred=False))
    script = ROOT / '🔴09-harmonization/code/07_00_harmonize.py'
    args = [sys.executable, script, tmp_path, 'audit', '--final-qc', master, '--step-dir', output]
    for path, message in [(tmp_path / 'Another export', '--export-dir'), (export, 'Missing Step 8 export')]:
        result = subprocess.run([*args, '--export-dir', path], text=True, capture_output=True)
        assert result.returncode == 1 and message in result.stderr
        assert not output.exists() and step_path(tmp_path, 'Step09') != output

    manifest = export / 'analysis/review-id/tsv/999_S_0001/pair/manifest.json'
    s10.save(manifest, dict(format='tsv', approval=dict(review='other-review')))
    result = subprocess.run([*args, '--export-dir', export], text=True, capture_output=True)
    assert result.returncode == 1 and 'differs from the final QC configuration' in result.stderr
    assert not output.exists()


@pytest.mark.parametrize('count', [1, 16])
def test_step9_terminal_distinguishes_blocked_audit_and_fit(tmp_path, monkeypatch, capsys, count):
    pytest.importorskip('rich')
    if count == 16:
        pytest.importorskip('neuroCombat')
    cfg = profile()
    records = [archive(tmp_path, cfg, i) for i in range(count)]
    inputs = s10.load(config(tmp_path, records))
    script = ROOT / '🔴09-harmonization/code/07_00_harmonize.py'
    folder = tmp_path / 'Custom harmonization'
    args = [str(script), str(tmp_path), '--step-dir', str(folder), '--inclusion', inputs['inclusion_dir'],
            '--final-qc', inputs['final_qc'], '--scanners', inputs['scanner_map']]
    monkeypatch.setattr(sys.stdout, 'isatty', lambda: True)
    monkeypatch.setenv('TERM', 'xterm-256color')
    monkeypatch.setattr(sys, 'argv', [*args, 'audit'])
    if count == 1:
        with pytest.raises(SystemExit, match='1'):
            runpy.run_path(str(script), run_name='__main__')
        text = capsys.readouterr().out
        assert 'Blocked' in text and 'undersized_batch' in text and 'Failed' in text
        assert 'Success' not in text and 'Saved to' not in text
        assert s10.load(folder / 'audit/artifact.json')['summary']['status'] == 'blocked'
        assert not (folder / 'audit/fc.npz').exists()
        return
    runpy.run_path(str(script), run_name='__main__')
    text = capsys.readouterr().out
    assert 'ADNI Pipeline | Step 09' in text and '16/16 EPIs (100%)' in text
    assert 'Scanner groups 2' in text and 'Selected 16' in text
    assert 'Review scanner groups before fitting' in text and 'batch_design.tsv' in text
    assert 'fc.npz' not in text and not (folder / 'audit/fc.npz').exists()
    monkeypatch.setattr(sys, 'argv', [*args, 'fit'])
    runpy.run_path(str(script), run_name='__main__')
    text = capsys.readouterr().out
    assert text.index('3/3 steps (100%)') < text.index('ComBat fit and diagnostics saved') < text.index('Success')
    assert str(folder / 'fit/fc.npz') in text and 'diagnostics.json' in text
    assert (folder / 'fit/fc.npz').is_file()
    for action in ('audit', 'fit'):
        participant = folder / action / records[0][0]['PTID']
        path = participant / f'{participant.name}_harmonization_{action}.json'
        assert list(participant.glob('*.json')) == [path]
        assert action in s10.load(path)['actions']
    with pytest.raises(SystemExit, match='1'):
        runpy.run_path(str(script), run_name='__main__')
    text = capsys.readouterr().out
    assert 'Failed' in text and 'Success' not in text and 'Saved to' not in text


def test_full_cli_and_upstream_agreement(tmp_path):
    upstream = pytest.importorskip('neuroCombat').neuroCombat
    cfg = profile()
    records = [archive(tmp_path, cfg, i) for i in range(16)]
    conf = config(tmp_path, records)
    proc = cli(conf)
    assert proc.returncode == 0, proc.stderr
    summary = json.loads(proc.stdout)
    assert summary['status'] == 'fitted' and summary['selected_participants'] == 16
    out = tmp_path / 'result'
    cohort = read(out / 'cohort.tsv')
    edges = read(out / 'edges.tsv')
    assert len(edges) == 32640 and edges[0]['roi_j'] == LABELS[1] and edges[-1]['roi_j'] == LABELS[-1]
    fc = np.load(out / 'fc.npz')
    first_source = next(Path(records[0][1]['xcpd_attempt']).rglob('*relmat.tsv'))
    ref = pd.read_csv(first_source, sep='\t', index_col=0).values
    assert fc['raw_r'].shape == (16, 32640)
    np.testing.assert_allclose(fc['raw_r'][0], ref[np.triu_indices(256, 1)])
    np.testing.assert_allclose(fc['raw_z'], np.arctanh(fc['raw_r']))
    frame = pd.DataFrame(cohort)[['batch','age','sex','diagnosis']].astype({'age':float})
    expected = upstream(fc['raw_z'].T, frame, 'batch', categorical_cols=['sex','diagnosis'],
                        continuous_cols=['age'])['data'].T
    np.testing.assert_allclose(fc['adjusted_z'], expected)
    np.testing.assert_allclose(fc['adjusted_r'], np.tanh(expected))
    assert np.median(np.abs(fc['adjusted_z'][8:].mean(0) - fc['adjusted_z'][:8].mean(0))) < 0.5 * np.median(
        np.abs(fc['raw_z'][8:].mean(0) - fc['raw_z'][:8].mean(0)))
    assert all(sha(out / name) == digest for name, digest in s10.load(out / 'artifact.json')['outputs_sha256'].items())
    assert 'gamma.star' in np.load(out / 'model.npz') and read(out / 'batch_design.tsv')
    assert cli(conf).returncode != 0


def test_audit_only_reports_missing_and_exits_without_fit(tmp_path):
    cfg = config(tmp_path, [archive(tmp_path, profile(), 0)])
    settings = s10.load(cfg)
    settings['final_qc'] = str(tmp_path / 'unavailable.tsv')
    s10.save(cfg, settings)
    proc = cli(cfg, '--audit-only')
    assert proc.returncode == 0, proc.stderr
    assert 'missing_final_qc' in json.loads(proc.stdout)['problems']
    assert not (tmp_path / 'result/fc.npz').exists()
    row, = read(tmp_path / 'result/attrition.tsv')
    assert row['reason'] == 'missing_or_ambiguous_final_qc_run' and row['scanner'] == 'system'


@pytest.mark.parametrize('error,reason', [('tampered','changed_evidence'), ('pending','final_qc_pending_review'),
                        ('threshold','roi_coverage_below'), ('site','scanner_site_conflict'),
                        ('dup','missing_or_ambiguous_final_qc_run'), ('clinical','step9b_pending'),
                        ('covariate','incomplete_biological_covariates'),
                        ('source','unverified_source_configuration')])
def test_fail_closed_evidence(tmp_path, error, reason):
    cfg = profile()
    c,q,m = archive(tmp_path, cfg, 0)
    if error == 'tampered':
        p = next(Path(q['xcpd_attempt']).rglob('*relmat.tsv'))
        with p.open('a') as stream:
            stream.write('\n')
    elif error == 'threshold':
        p = next(Path(q['xcpd_attempt']).rglob('*coverage_bold.tsv'))
        p.write_text(p.read_text().replace('1.0','0.4',1))
        fc = next(p.parent.glob('*relmat.tsv'))
        with pytest.raises(ValueError, match=reason):
            connectome.read_edges(fc,p,.5)
        return
    elif error == 'pending':
        q.update(final_qc_status='pending_review',final_include='False')
    elif error == 'clinical':
        c['INCLUSION_STATUS'] = 'pending'
    elif error == 'covariate':
        c['BIOLOGICAL_SEX'] = ''
    elif error == 'site':
        q['site'] = '001'
    elif error == 'source':
        q['source_config_id'] = 'other'
    audit, candidates = stage.assemble([c], [q,q] if error == 'dup' else [q], [m], cfg['_config_id'], {})
    assert candidates == [] and reason in audit[0]['reason']


def merged_study(root, *, mismatch=False, count=2):
    """Create two source hosts with one review policy and independently hashed archives."""
    folder = root / '03-imaging'
    mapping = root / 'metadata/bids_session_mapping.tsv'
    mapping.parent.mkdir()
    pairs, rows, files, records = {}, [], {}, []
    for index in range(count):
        settings = profile()
        settings.pop('_config_id')
        settings.update(root=f'/synthetic/host-{index % 2}', verified_case_archives=True)
        if mismatch and index == 1:
            settings['fd_threshold'] = 0.4
        cid = settings['run_id'] + '-' + s10.digest(settings)[:12]
        record = archive(root, dict(settings, _config_id=cid), index, merged=True)
        records.append(record)
        _, row, _ = record
        pair = Path(row['source_pair'])
        ready = pair / 's10' / cid / 'archive_ready.json'
        pairs[str(pair.relative_to(folder))] = dict(pair=pair.name, source_config_id=cid,
            epi=row['epi_image_id'], t1=row['mt1_image_id'], receipt_sha256=sha(ready))
        rows.append(dict(subject_id=row['ptid'], bids_subject_id=row['sub'], bids_session_id=row['ses'],
                         epi_image_id='I' + row['epi_image_id'], t1_image_id='I' + row['mt1_image_id'],
                         epi_date=row['epi_date'], t1_date=row['mt1_date']))
        for path in (pair / 'pair_metadata.json', ready, ready.with_name('configuration.json')):
            files[str(path.relative_to(root))] = sha(path)
        if not index:
            policy = {k: v for k, v in settings.items() if k not in
                      ('root', 'repo', 'templateflow', 'license', 'resources', 'run_id', 'mriqc_flags_file')}
            policy['resources'] = {'omp_nthreads': settings['resources']['omp_nthreads']}
    write(mapping, rows)
    review = folder / 'merged-review.json'
    s10.save(review, dict(pairs=pairs, mapping=sha(mapping), policy=policy))
    s10.save(root / 'metadata/archive-merge.json', dict(imaging_review='pending_review', review_sha256=sha(review),
                                                       pairs=len(rows), files=files))
    joint = 'merged-' + sha(review)[:16]
    for _, row, _ in records:
        row.update(source_config_id=row['config_id'], config_id=joint, echo='NA')
    conf = config(root, records)
    master = root / 'final_qc_master.tsv'
    s10.save(folder / 'finalization.json', dict(final_qc=str(master), sha256=sha(master)))
    s10.save(conf, dict(s10.load(conf), merged_study=str(root)))
    return conf


def test_merged_hosts_use_original_connectomes_after_joint_review(tmp_path):
    conf = merged_study(tmp_path)
    cfg = s10.load(conf)
    master = Path(cfg['final_qc'])
    rows = read(master)
    inputs = {str(master): sha(master)}
    sources = connectome.verified_merged_sources(tmp_path, master, rows, cfg['config_id'], inputs)
    assert len(set(sources.values())) == 2
    clinical = read(Path(cfg['inclusion_dir']) / 'inclusion_audit.tsv')
    audit, candidates = stage.assemble(clinical, rows, read(cfg['scanner_map']), cfg['config_id'], inputs,
                                       sources=sources)
    assert len(stage.earliest(candidates)) == 2, audit
    assert all(str(path) in inputs for path in tmp_path.glob('03-imaging/results/*/*/s10/*/archive_ready.json'))
    assert str(tmp_path / 'metadata/bids_session_mapping.tsv') in inputs
    scanners = read(cfg['scanner_map'])
    scanners[0]['pair_dir'] = rows[1]['source_pair']
    audit, candidates = stage.assemble(clinical, rows, scanners, cfg['config_id'], inputs, sources=sources)
    assert len(candidates) == 1 and audit[0]['reason'] == 'merged_scanner_pair_conflict'


@pytest.mark.parametrize('problem,reason', [('source', 'source identity'), ('policy', 'policy'),
                                          ('mapping', 'mapping changed'), ('receipt', 'archive evidence'),
                                          ('master', 'finalization')])
def test_merged_evidence_conflict_blocks_harmonization(tmp_path, problem, reason):
    conf = merged_study(tmp_path, mismatch=problem == 'policy')
    cfg = s10.load(conf)
    master = Path(cfg['final_qc'])
    rows = read(master)
    if problem == 'source':
        rows[0]['source_config_id'] = rows[1]['source_config_id']
        write(master, rows)
        s10.save(tmp_path / '03-imaging/finalization.json', dict(final_qc=str(master), sha256=sha(master)))
    if problem == 'mapping':
        path = tmp_path / 'metadata/bids_session_mapping.tsv'
        path.write_bytes(path.read_bytes() + b'\\n')
    if problem == 'receipt':
        path = next(tmp_path.glob('03-imaging/results/*/*/s10/*/archive_ready.json'))
        path.write_bytes(path.read_bytes() + b'\\n')
    if problem == 'master':
        master.write_bytes(master.read_bytes() + b'\\n')
    with pytest.raises(ValueError, match=reason):
        connectome.verified_merged_sources(tmp_path, master, rows, cfg['config_id'], {str(master): sha(master)})


def test_earliest_requires_documented_tie_choice():
    def candidate(day, ref=''):
        return (dict(ptid='synthetic', date=day, tie_choice_ref=ref),)
    a,b,c = candidate('2020-01-01'),candidate('2020-01-01'),candidate('2021-01-01')
    assert not stage.earliest([c,a,b])
    assert a[0]['reason'] == 'unresolved_earliest_day_tie' and c[0]['reason'] == 'later_eligible_visit'
    b[0]['tie_choice_ref'] = 'review/decision'
    assert stage.earliest([c,a,b]) == [b]


def test_design_confounds_and_zero_variance():
    cohort = [dict(batch=str(i//3), age=i+60, sex=str(i%2), diagnosis=str(i//3)) for i in range(6)]
    _,_,matrix,problems = model.design(cohort, 5)
    assert {'undersized_batch','confounded_or_rank_deficient_design'} <= set(problems)
    assert model.feature_check(np.ones((6,10)),matrix)
