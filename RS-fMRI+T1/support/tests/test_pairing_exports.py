"""Verify paired-pilot measurements against Step 8 TSV exports from synthetic XCP-D runs."""
from importlib import import_module
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import yaml

LAB = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(LAB / name) for name in ('support/workflow', 'support/pipeline')]

from support.workflow import _paired_connectivity as paired
from support.pipeline._shared import sha
xcpd = import_module('🔴05-postprocessing-XCP-D.code.optional.xcpd_integrated_qc.04_01_seeded_xcpd')
pair_export = import_module('🔴08-export.code._05_01_analysis_tables').pair_export


def export_fixture(study, monkeypatch, hashed):
    folder = study / '03-imaging'
    ptid, sub, ses = '999_S_9999', 'sub-999S9999', 'ses-EPII200T1I100'
    pair = folder / 'results' / ptid / ses[4:]
    plan = dict(ptid=ptid, epi_image_id='200', t1_image_id='100', date='2020-01-01', t1_date='2020-01-02',
                epi=dict(NIFTI_SHA256='a'*64, JSON_SHA256='b'*64, SERIES_UID='1.2.200'),
                t1=dict(NIFTI_SHA256='c'*64))
    sidecar = study / 'bold.json'
    xcpd.save(sidecar, dict(MatchedT1ImageID='100', TaskName='rest'))
    plan['epi'].update(BIDS_JSON_PATH=str(sidecar), JSON_SHA256=sha(sidecar))
    selection = paired.selection_path(study)
    bound = study / '02-bids/binding/07.binding-receipt.json'
    xcpd.save(selection, {})
    xcpd.save(bound, dict(inputs=dict(pairing_receipt=dict(path=str(selection), sha256=sha(selection))), outputs={}))
    handoff = dict(binding_receipt=str(bound), pairs=[str(pair)], acquisitions=[
        dict(status='published', pair=str(pair), epi_key='synthetic')])
    monkeypatch.setattr(paired, 'verified_handoff', lambda root: handoff)
    monkeypatch.setattr(paired.binding, 'verify_plan', lambda receipt, key: plan)
    xcpd.save(folder / 'cohort.json', dict(receipt=str(bound)))
    xcpd.save(folder / 'preprocessed-pairs.json', handoff)
    prep = paired.template('local_batch.seeded.example.json')['preprocessing_template']
    (folder / 'preprocessing.yaml').write_text(yaml.safe_dump(prep))
    config = paired.template('xcpd_linc.seeded.example.json')
    config.update(root=str(folder), verified_case_archives=True)
    xcpd.save(folder / 'xcpd.json', config)
    identity = xcpd.run_configuration(config, xcpd.DEFAULT_UPSTREAM.resolve())
    cid = config['run_id'] + '-' + xcpd.digest(identity)[:12]
    hub = folder / 'postprocessing' / cid
    frozen = dict(identity, _config_id=cid)
    xcpd.save(hub / 'configuration.json', frozen)
    app = SimpleNamespace(config_id=cid, hub=hub, cfg=frozen)
    monkeypatch.setattr(paired.XcpdReview, 'completed_study', lambda config: app)
    xcpd.save(folder / 'processed-pairs.json', dict(config_id=cid, pairs=handoff['pairs']))
    meta = dict(ptid=ptid, pair_id=pair.name, epi_image_id='200', mt1_image_id='100',
                epi_date=plan['date'], mt1_date=plan['t1_date'])
    xcpd.save(pair / 'pair_metadata.json', dict(meta, subject=sub[4:], execution_session_label=ses[4:]))
    stage = pair / 's10' / cid
    xcpd.save(stage / 'configuration.json', frozen)
    xcpd.save(stage / 'provenance.json', dict(repo_commit='f'*40))

    stem = f'{sub}_{ses}'
    head = stem + '_task-rest'
    conf = pair / 'fmriprep' / sub / ses / 'func' / (head + '_desc-confounds_timeseries.tsv')
    conf.parent.mkdir(parents=True)
    conf.write_text('framewise_displacement\tdvars\tstd_dvars\n' + '0.1\t1\t1\n'*122)
    for modality, filename in [('anat', stem + '_T1w.json'), ('func', head + '_bold.json')]:
        xcpd.save(pair / 'mriqc' / sub / ses / modality / filename, dict(efc=.51))
    stats = pair / 'fmriprep/sourcedata/freesurfer' / stem / 'stats'
    stats.mkdir(parents=True)
    for name in ('aseg.stats', 'lh.aparc.stats', 'rh.aparc.stats'):
        (stats / name).write_text('# Measure Cortex, MeanThickness, synthetic, 2.4, mm\n')
    row = dict(meta, **xcpd.identity(head), config_id=cid, source_confounds_file=str(conf),
               input_files={str(conf): sha(conf)}, freesurfer_subject=stem, pre_xcpd_qc_status='review_required')
    xcpd.save(stage / 'pre_qc.json', dict(rows=[row]))
    attempt = stage / 'runs' / xcpd.run_key(row) / 'attempt-001'
    derivatives = attempt / 'derivatives'
    func = derivatives / sub / ses / 'func'
    func.mkdir(parents=True)
    (func / (head + '_motion.tsv')).write_text('framewise_displacement\n' + '0.1\n'*121)
    (func / (head + '_outliers.tsv')).write_text('framewise_displacement\n0\n1\n' + '0\n'*119)
    (func / (head + '_desc-preproc_design.tsv')).write_text('trans_x\n' + '0\n'*121)
    columns = ['coreg_dice', 'mean_fd', 'mean_dvars_final']
    if hashed:
        columns = [name + '_hash-a123' for name in columns]
    (func / (head + '_desc-linc_qc.tsv')).write_text('\t'.join(columns) + '\n0.85\t0.1\t1.23\n')
    atlas = paired.ATLAS
    prefix = str(func / (head + f'_space-{config["space"]}_atlas-{atlas}_stat-'))
    labels = [f'ROI{i:03d}' for i in range(256)]
    ts = pd.DataFrame(np.random.default_rng(1123).normal(size=(120, 256)), columns=labels)
    ts.to_csv(prefix + 'mean_timeseries.tsv', sep='\t', index=False)
    matrix = ts.corr()
    matrix.to_csv(prefix + 'pearsoncorrelation_relmat.tsv', sep='\t', index_label='Node')
    for metric in ('alff', 'reho'):
        ts.iloc[:1].abs().to_csv(prefix + metric + '_bold.tsv', sep='\t', index=False)
    pd.DataFrame({'coverage': .95}, index=labels).to_csv(prefix + 'coverage_bold.tsv', sep='\t', index_label='Node')
    atlas_dir = derivatives / 'sourcedata/atlases'
    atlas_dir.mkdir(parents=True)
    pd.DataFrame(dict(name=labels)).to_csv(atlas_dir / f'tpl-{config["space"]}_atlas-{atlas}_dseg.tsv',
                                           sep='\t', index=False)
    validation = {k: row[k] for k in xcpd.KEYS}
    validation.update(config_id=cid, xcpd_status='success', functional_outputs_valid=True, n_original_volumes=122,
                      n_removed_dummy_volumes=1, n_censored_volumes=1, n_remaining_volumes=120,
                      tr=2.0, remaining_duration_sec=240, xcpd_qc_status='pass')
    xcpd.save(attempt / 'execution.json', dict(config_id=cid, status='success', exit_code=0, input_unchanged=True, row=row))
    xcpd.save(attempt / 'output_validation.json', validation)
    xcpd.save(attempt / 'output_manifest.json', {str(p.relative_to(derivatives)): sha(p)
                                                for p in derivatives.rglob('*') if p.is_file()})
    evidence = {str(p.relative_to(pair)): sha(p) for p in [stage / 'pre_qc.json', *attempt.glob('*.json')]}
    xcpd.save(stage / 'archive_ready.json', dict(status='postprocessing_complete_final_QC_pending',
              config_id=cid, subject=sub[4:], evidence=evidence, runs=[dict(validation, xcpd_attempt=str(attempt))]))
    export = folder / 'analysis' / cid / 'tsv' / ptid / pair.name
    decision = dict(validation, final_qc_status='include', xcpd_attempt=str(attempt))
    approval = dict(review=cid, runs=[xcpd.run_key(row)])
    assert pair_export(pair, cid, export, 'tsv', eligible={xcpd.key(row): decision}, approval=approval) == 'exported'
    return export, matrix, conf


@pytest.mark.parametrize('hashed', [False, True])
def test_verified_step8_export_measures_labelled_edges_and_kept_frames(tmp_path, monkeypatch, hashed):
    export, matrix, source = export_fixture(tmp_path, monkeypatch, hashed)
    inputs = {}
    planned = {'200': ('999_S_9999', '2020-01-01', '100', '2020-01-02')}
    records = paired.verified_exports(tmp_path, inputs, planned)
    assert set(records) == {'200'}
    result = records['200']
    assert result['status'] == 'computed' and result['labels'] == matrix.columns.tolist()
    assert result['edges'].shape == (32640,)
    np.testing.assert_allclose(result['edges'], matrix.to_numpy()[np.triu_indices(256, 1)])
    assert result['duration_sec'] == 240 and result['frames'] == (122, 2., (2, *range(4, 123)))
    assert (result['dice'], result['mean_fd'], result['dvars'], result['min_coverage']) == (.85, .1, 1.23, .95)
    fc, = export.glob('*/atlas-*/fc.tsv')
    assert inputs[str(fc)] == sha(fc)
    changed = source if hashed else fc
    changed.write_text('changed')
    with pytest.raises(ValueError, match='File changed'):
        paired.verified_exports(tmp_path, {})


def test_wrong_anatomy_and_incomplete_handoffs(tmp_path, monkeypatch):
    export, _, _ = export_fixture(tmp_path, monkeypatch, hashed=False)
    wrong = {'200': ('999_S_9999', '2020-01-01', '101', '2020-01-02')}
    with pytest.raises(ValueError, match='different_planned_pair'):
        paired.verified_exports(tmp_path, {}, wrong)
    export.rename(export.with_name('incomplete'))
    assert paired.verified_exports(tmp_path, {})['200']['status'] == 'awaiting_export'
    (tmp_path / '03-imaging/processed-pairs.json').unlink()
    assert paired.verified_exports(tmp_path, {})['200']['status'] == 'awaiting_postprocessing'
