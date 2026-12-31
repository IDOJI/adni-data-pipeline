from importlib import import_module
import csv
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import nibabel as nib
import numpy as np
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
b = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.internal.bids_identity._02_26_bind_pairs')
g = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.internal.bids_identity._02_21_prepare_pair')
seeded = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.optional.sessionwise.02_22_prepare_seeded_pair')


def csvwrite(p, rows):
    with p.open('w', newline='') as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def fixture(tmp, session='20200101'):
    root = tmp / 'source'; folder = root / 'sub-999S9999' / ('ses-' + session)
    (folder / 'anat').mkdir(parents=True); (folder / 'func').mkdir()
    (root / 'dataset_description.json').write_text('{"Name":"Synthetic","BIDSVersion":"1.10.0"}')
    images, evidence = [], []
    for mod, image_id, kind, suffix, shape in [('T1', '100', 'anat', 'T1w', (4,4,4)), ('EPI','200','func','task-rest_bold',(4,4,4,8))]:
        stem = folder / kind / (f'sub-999S9999_ses-{session}_' + suffix)
        path = Path(str(stem) + '.nii.gz')
        img = nib.Nifti1Image(np.zeros(shape, dtype=np.float32), np.eye(4))
        img.header.set_xyzt_units('mm', 'sec'); img.header.set_dim_info(slice=2)
        img.header.set_zooms((1,1,1,2) if mod == 'EPI' else (1,1,1)); nib.save(img, path)
        meta = {'Manufacturer':'Siemens', 'MagneticFieldStrength':3.0, 'SeriesInstanceUID':'1.2.'+image_id,'AcquisitionDateTime':'2020-01-01T12:00:00'}
        if mod == 'EPI': meta.update(RepetitionTime=2.,SliceTiming=[0.,.5,1.,1.5],PhaseEncodingDirection='j')
        Path(str(stem)+'.json').write_text(json.dumps(meta))
        images.append(dict(PTID='999_S_9999',MRI_STUDY_DATE='2020-01-01',MODALITY=mod,IMAGE_ID=image_id,
                           SERIES_UID=meta['SeriesInstanceUID'],SEARCH_PHASE='ADNI 3',ELIGIBLE='True',QC_STATUS='pass',EXCLUSION_REASONS=''))
        evidence.append(dict(SOURCE_PTID='999_S_9999',STUDY_DATE='2020-01-01',MODALITY=mod,SOURCE_IMAGE_ID='I'+image_id,NIFTI_SHA256=b.sha(path)))
    epi = dict(EPI_KEY='999_S_9999:2020-01-01:I200',PTID='999_S_9999',MRI_STUDY_DATE='2020-01-01',EPI_IMAGE_ID='200',
               PROPOSED_T1_IMAGE_ID='100',T1_PAIRING_STATUS='same_day_proposed',EPI_METADATA_QC_STATE='documented',
               PAIRING_REVIEW_REQUIRED='False',PROTOCOL_SCOPE='GO_2_3',PREPROCESSING_READY='False',ANALYSIS_READY='False')
    ip=tmp/'images.csv'; ep=tmp/'04.epi-analysis-manifest.csv'; hp=tmp/'hashes.csv'
    csvwrite(ip,images); csvwrite(ep,[epi]); csvwrite(hp,evidence)
    proof=tmp/'pairing.json';proof.write_text(json.dumps({'inputs':{'candidates':{'path':str(ip),'sha256':b.sha(ip)}},
                                                       'outputs':{'epi':{'path':str(ep),'sha256':b.sha(ep)}}}))
    cfg=dict(images=str(ip),epi_manifest=str(ep),pairing_receipt=str(proof),bids_roots=[str(root)],hash_evidence=[str(hp)],output_dir=str(tmp/'out'))
    cp=tmp/'config.json';cp.write_text(json.dumps(cfg))
    return cfg,cp,images,epi,root


def refreshed(cp, cfg): cp.write_text(json.dumps(cfg))


def test_positive_binding_and_plan(tmp_path):
    cfg,cp,_,epi,_=fixture(tmp_path);s=b.run(cp)
    assert s['preprocessing_ready']==1 and s['analysis_ready']==0
    p=b.verify_plan(Path(cfg['output_dir'])/b.NAMES['receipt'],epi['EPI_KEY'])
    assert p['t1_image_id']=='100' and p['epi_image_id']=='200'
    receipt = Path(cfg['output_dir']) / b.NAMES['receipt']
    proof = json.loads(receipt.read_text())
    assert '_02_20_bind_images.py' in proof['producer_sources']
    for key in ('code', 'scanner_code', 'scan_contract_code'):
        assert Path(proof[key]['path']).parent == ROOT / 'support/pipeline'
    # Receipts from before the participant filename change pin both earlier readers.
    proof['code']['sha256'] = 'cd849768c8d849cefa30cac91b45f69910e503e61ce5375143d6fa95adb5e478'
    proof['scan_contract_code']['sha256'] = 'dcae86a5bb00746ae72181878fa566cb91640d54e263642022f01cb860d456ca'
    receipt.write_text(json.dumps(proof))
    assert b.verify_plan(receipt, epi['EPI_KEY']) == p
    proof['scan_contract_code']['sha256'] = '0' * 64
    receipt.write_text(json.dumps(proof))
    with pytest.raises(ValueError, match='validation code changed'):
        b.verify_plan(receipt, epi['EPI_KEY'])


@pytest.mark.parametrize('modality', ['T1', 'EPI'])
@pytest.mark.parametrize('state', ['blocked', 'pending', ''])
def test_aggregate_source_qc_cannot_be_overridden_by_manifest(tmp_path, modality, state):
    cfg, _, images, epi, root = fixture(tmp_path)
    next(r for r in images if r['MODALITY'] == modality)['SOURCE_QC_STATUS'] = state
    _, _, linked, plans = b.bind(images, [epi], [root], b.load_expected(cfg['hash_evidence']))
    assert not plans and not linked[0]['PREPROCESSING_READY']
    assert modality + '_source_QC_pending_or_blocked' in linked[0]['READINESS_BLOCKERS']


def test_same_epi_image_cannot_be_repeated_under_a_different_key(tmp_path):
    cfg, _, images, epi, root = fixture(tmp_path)
    with pytest.raises(ValueError, match='identity conflict'):
        b.bind(images, [epi, {**epi, 'EPI_KEY': 'another-key'}], [root], b.load_expected(cfg['hash_evidence']))


@pytest.mark.parametrize('change',['tie','cross_date','source_pending','review_pending','extension'])
def test_policy_pending_never_dispatches(tmp_path,change):
    cfg,cp,_,epi,_=fixture(tmp_path)
    if change=='tie':epi.update(PROPOSED_T1_IMAGE_ID='',T1_PAIRING_STATUS='same_day_tie_review')
    elif change=='cross_date':epi['T1_PAIRING_STATUS']='cross_date_review'
    elif change=='source_pending':epi['EPI_METADATA_QC_STATE']='pending'
    elif change=='review_pending':epi['PAIRING_REVIEW_REQUIRED']='True'
    else:epi['PROTOCOL_SCOPE']='extension_review'
    csvwrite(Path(cfg['epi_manifest']),[epi]);proof=json.loads(Path(cfg['pairing_receipt']).read_text());proof['outputs']['epi']['sha256']=b.sha(cfg['epi_manifest']);Path(cfg['pairing_receipt']).write_text(json.dumps(proof))
    s=b.run(cp);assert s['preprocessing_ready']==0 and s['retained_epi']==1
    with pytest.raises(ValueError,match='pending'):b.verify_plan(Path(cfg['output_dir'])/b.NAMES['receipt'],epi['EPI_KEY'])


@pytest.mark.parametrize('change',['uid_missing','uid_wrong','participant','date','image_id','tr','st','ped','symlink','hash'])
def test_unverified_files_held(tmp_path,change):
    cfg,cp,_,_,root=fixture(tmp_path)
    f=next(root.glob('sub-*/ses-*/func/*.json'));m=json.loads(f.read_text())
    if change=='uid_missing':m.pop('SeriesInstanceUID')
    elif change=='uid_wrong':m['SeriesInstanceUID']='1.2.999'
    elif change=='date':m['AcquisitionDateTime']='2021-01-01T00:00:00'
    elif change=='image_id':m['ImageID']='999'
    elif change=='tr':m['RepetitionTime']=3.
    elif change=='st':m['SliceTiming']=[0.]
    elif change=='ped':m.pop('PhaseEncodingDirection')
    elif change=='participant':
        subject=root/'sub-999S9999';subject.rename(root/'sub-998S9999')
    elif change=='symlink':
        nii=f.with_suffix('.nii.gz');target=tmp_path/'outside.nii.gz';nii.rename(target);nii.symlink_to(target)
    else:
        with f.with_suffix('.nii.gz').open('ab') as stream:stream.write(b'changed')
    if change!='participant':f.write_text(json.dumps(m))
    s=b.run(cp);assert s['preprocessing_ready']==0 and s['held_epi']==1


def test_uid_ambiguity_never_picks_first(tmp_path):
    cfg,cp,images,_,root=fixture(tmp_path);images.append({**images[1],'IMAGE_ID':'201'})
    rows,files,linked,plans=b.bind(images,b.read_csv(cfg['epi_manifest']),[root],b.load_expected(cfg['hash_evidence']))
    assert not plans and len(linked)==1
    assert any('ambiguous' in f['REASON'] for f in files)


def test_equivalent_copies_are_audited(tmp_path):
    cfg,cp,_,_,root=fixture(tmp_path);copy=tmp_path/'copy';shutil.copytree(root,copy)
    cfg['bids_roots'].append(str(copy));refreshed(cp,cfg);s=b.run(cp)
    assert s['file_observations']==4 and s['preprocessing_ready']==1


def test_conflicting_copy_blocks_other_good_copy(tmp_path):
    cfg,cp,_,_,root=fixture(tmp_path);copy=tmp_path/'copy';shutil.copytree(root,copy)
    f=next(copy.glob('sub-*/ses-*/func/*.json'));m=json.loads(f.read_text());m['SliceTiming']=[1.,1.5,0.,.5];f.write_text(json.dumps(m))
    cfg['bids_roots'].append(str(copy));refreshed(cp,cfg);s=b.run(cp)
    assert s['image_status']['conflict']==1 and s['held_epi']==1


def test_missing_root_retains_all_epi(tmp_path):
    cfg,cp,_,_,_=fixture(tmp_path);cfg['bids_roots']=[str(tmp_path/'offline')];refreshed(cp,cfg)
    s=b.run(cp);assert s['retained_epi']==1 and s['held_epi']==1


def test_source_mutation_after_binding_refused(tmp_path):
    cfg,cp,_,epi,root=fixture(tmp_path);b.run(cp)
    f=next(root.glob('sub-*/ses-*/anat/*.json'));f.write_text('{}')
    with pytest.raises(ValueError,match='changed'):b.verify_plan(Path(cfg['output_dir'])/b.NAMES['receipt'],epi['EPI_KEY'])


def test_output_mutation_refused(tmp_path):
    cfg,cp,_,epi,_=fixture(tmp_path);b.run(cp);p=Path(cfg['output_dir'])/b.NAMES['plans'];p.write_text('[]')
    with pytest.raises(ValueError,match='fingerprint'):b.verify_plan(Path(cfg['output_dir'])/b.NAMES['receipt'],epi['EPI_KEY'])


def test_existing_output_never_overwritten(tmp_path):
    cfg,cp,_,_,_=fixture(tmp_path);b.run(cp);out=Path(cfg['output_dir']);before={p.name:b.sha(p) for p in out.iterdir()}
    with pytest.raises(FileExistsError):b.run(cp)
    assert before=={p.name:b.sha(p) for p in out.iterdir()}


def test_source_registry_change_refused(tmp_path):
    cfg,cp,_,_,_=fixture(tmp_path);Path(cfg['images']).write_text('changed')
    with pytest.raises(ValueError,match='fingerprint'):b.run(cp)


def test_prepare_pending_before_backend_or_mkdir(tmp_path,monkeypatch):
    cfg,cp,_,epi,root=fixture(tmp_path);cfg['bids_roots']=[];refreshed(cp,cfg);b.run(cp)
    monkeypatch.setattr(g,'backend',lambda:pytest.fail('Backend must not be called'))
    target=tmp_path/'isolated'
    with pytest.raises(ValueError,match='pending'):g.prepare(Path(cfg['output_dir'])/b.NAMES['receipt'],epi['EPI_KEY'],target,tmp_path/'none.yaml')
    assert not target.exists()


def prepared(tmp, adapter=g):
    cfg,cp,_,epi,_=fixture(tmp);b.run(cp)
    path = prepare_bound(tmp, adapter, cfg, epi)
    return path, yaml.safe_load(path.read_text())


def prepare_bound(tmp, adapter, cfg, epi):
    template=tmp/'template.yaml'
    template.write_text(yaml.safe_dump({'resources':{'cpus':1,'omp_nthreads':1,'workflow_memory_mb':1000,'docker_memory':'2g'},
                                      'images':{'mriqc':'example','fmriprep':'example'},'output_spaces':['MNI152NLin6Asym'],'random_seed':1,'seed_policy':'fixed-seed-v1','freesurfer_license':str(tmp/'license')}))
    path=adapter.prepare(Path(cfg['output_dir'])/b.NAMES['receipt'],epi['EPI_KEY'],tmp/'isolated',template)
    return path


@pytest.mark.parametrize('adapter', [g, seeded], ids=['unseeded', 'seeded'])
def test_prepare_uses_exact_pair_and_real_backend(tmp_path, adapter):
    path,cfg=prepared(tmp_path, adapter);result=adapter.dispatch(path,'check')
    assert result['analysis_ready'] is False and cfg['runs'][0]['t1_image_id']=='100'
    assert 'source_templateflow' not in cfg
    assert not (Path(cfg['runtime']) / 'templateflow').exists()
    assert cfg['execution_session_scheme'] == g.PAIRED_SESSION_SCHEME
    plan = b.verify_plan(cfg['binding_receipt'], cfg['epi_key'])
    assert plan['session'] == '20200101'
    assert g.execution_session(plan, cfg) == 'EPI20200101T1W20200101'
    files = json.loads((path.parent / 'isolated-inputs.json').read_text())['files']
    assert len(files) == 4
    for item in files:
        assert 'ses-20200101' in Path(item['source']).parts
        assert 'ses-EPI20200101T1W20200101' in Path(item['path']).parts
        assert b.sha(item['source']) == b.sha(item['path'])
    paths=adapter.backend().paths_for(cfg,cfg['runs'][0])
    assert len(paths) == 4 and all('ses-EPI20200101T1W20200101' in p.parts for p in paths.values())


def test_session_contract_uses_independent_acquisition_dates():
    plan = {'date': '2020-01-01', 'session': 'M03', 'epi': {'MRI_STUDY_DATE': '2020-01-01'},
            't1': {'MRI_STUDY_DATE': '2020-01-03'}}
    paired = 'EPI20200101T1W20200103'
    assert g.execution_session(plan) == paired
    old_session = 'EPI20200101T1w20200103'
    old_cfg = {'execution_session_scheme': 'paired-acquisition-dates-v1', 'runs': [{'session': old_session}]}
    assert g.execution_session(plan, old_cfg) == old_session
    for scheme, mismatch in [(g.PAIRED_SESSION_SCHEME, old_session), ('paired-acquisition-dates-v1', paired)]:
        with pytest.raises(ValueError, match='pairing'):
            g.execution_session(plan, {'execution_session_scheme': scheme, 'runs': [{'session': mismatch}]})
    assert g.execution_session(plan, {'runs': [{'session': 'M03'}]}) == 'M03'
    for scheme in ({}, {'execution_session_scheme': None}, {'execution_session_scheme': 'other'}):
        with pytest.raises(ValueError, match='session'):
            g.execution_session(plan, dict(scheme, runs=[{'session': paired}]))
    with pytest.raises(ValueError, match='pairing'):
        g.execution_session(plan, {'execution_session_scheme': g.PAIRED_SESSION_SCHEME, 'runs': [{'session': 'M03'}]})
    with pytest.raises(ValueError, match='acquisition date'):
        g.execution_session(dict(plan, t1={'MRI_STUDY_DATE':'2020-02-30'}))
    with pytest.raises(ValueError, match='acquisition date'):
        g.execution_session(dict(plan, date='2020-01-02'))


def test_unstamped_prepared_runtime_keeps_the_original_session(tmp_path, monkeypatch):
    # Reproduce the source-session directory layout written by the previous adapter.
    with monkeypatch.context() as old:
        old.setattr(g, 'execution_session', lambda plan, cfg=None: plan['session'])
        path, cfg = prepared(tmp_path)
    cfg.pop('execution_session_scheme')
    path.write_text(yaml.safe_dump(cfg))
    manifest = path.parent / 'isolated-inputs.json'
    evidence = b.read_json(manifest)
    evidence.pop('execution_session_scheme')
    manifest.write_text(json.dumps(evidence))
    assert g.dispatch(path, 'check')['verified_pair'] == cfg['epi_key']
    assert cfg['runs'][0]['session'] == '20200101'


def test_extra_t1_cannot_enter_anatomical_template(tmp_path):
    path,cfg=prepared(tmp_path);paths=g.backend().paths_for(cfg,cfg['runs'][0])
    shutil.copy2(paths['t1w'],paths['t1w'].with_name('sub-999S9999_ses-20200101_run-2_T1w.nii.gz'))
    with pytest.raises(ValueError,match='Extra'):g.dispatch(path,'check')


def test_runtime_t1_swap_refused_before_dispatch(tmp_path):
    path,cfg=prepared(tmp_path);f=g.backend().paths_for(cfg,cfg['runs'][0])['t1w'];f.write_bytes(b'swapped')
    with pytest.raises(ValueError,match='Runtime BIDS'):g.dispatch(path,'run','fmriprep')


def test_config_t1_change_refused(tmp_path):
    path,cfg=prepared(tmp_path);cfg['runs'][0]['t1_image_id']='999';path.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError,match='pairing'):g.dispatch(path,'run','fmriprep')


@pytest.mark.parametrize('change,reason', [
    ('vendors','pair_scanner_mismatch:MANUFACTURER'),
    ('strengths','pair_scanner_mismatch:FIELD_STRENGTH'),
    ('models','pair_scanner_mismatch:SCANNER_MODEL'),
    ('unknown','pair_scanner_unverified:MANUFACTURER'),
    ('source','Source/JSON scanner conflict:MANUFACTURER')])
def test_scanner_evidence_controls_physical_pair(tmp_path,change,reason):
    cfg,cp,images,epi,root=fixture(tmp_path)
    for pattern in ('anat','func'):
        p=next(root.glob('sub-*/ses-*/'+pattern+'/*.json')); meta=json.loads(p.read_text())
        if change=='vendors' and pattern=='anat': meta['Manufacturer']='Philips'
        if change=='strengths' and pattern=='anat': meta['MagneticFieldStrength']=1.5
        if change=='models': meta['ManufacturersModelName']='Alpha' if pattern=='anat' else 'Beta'
        if change=='unknown' and pattern=='anat': meta.pop('Manufacturer')
        if change=='source' and pattern=='anat': images[0]['MANUFACTURER']='GE'
        p.write_text(json.dumps(meta))
    _,files,linked,plans=b.bind(images,[epi],[root],b.load_expected(cfg['hash_evidence']))
    assert not plans and (reason in linked[0]['READINESS_BLOCKERS'] or any(reason in f['REASON'] for f in files))


@pytest.mark.parametrize('missing_second_t1', [False, True])
def test_v4_binds_each_epi_to_its_own_cross_date_session(tmp_path, missing_second_t1):
    from test_image_selection import collection, quality, selection, setup
    first, second = 'EPII200T1I100', 'EPII201T1I100'
    cfg, config, _, _, root = fixture(tmp_path, session=first)
    directory = root / 'sub-999S9999'
    source = directory / ('ses-' + first)
    anat, = source.glob('anat/*.json')
    meta = json.loads(anat.read_text())
    meta['AcquisitionDateTime'] = '2019-12-30T12:00:00'
    anat.write_text(json.dumps(meta))
    target = directory / ('ses-' + second)
    for f in source.glob('*/*'):
        if f.parent.name == 'anat' and missing_second_t1:
            continue
        path = target / f.parent.name / f.name.replace(first, second)
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, path)
        if path.name.endswith('bold.json'):
            meta = json.loads(path.read_text())
            meta['SeriesInstanceUID'] = '1.2.201'
            path.write_text(json.dumps(meta))
    hashes = Path(cfg['hash_evidence'][0])
    evidence = b.read_csv(hashes)
    evidence[0]['STUDY_DATE'] = '2019-12-30'
    csvwrite(hashes, [*evidence, {**evidence[1], 'SOURCE_IMAGE_ID': 'I201'}])
    opts, sp, _ = setup(tmp_path, [collection('100', '12/30/2019'), collection('200'), collection('201')],
                        [quality('100', 'T1', '2019-12-30'), quality('200', 'EPI'), quality('201', 'EPI')])
    selection.run(sp)
    out = Path(opts['output_dir'])
    cfg.update(images=str(out / selection.NAMES['candidates']), epi_manifest=str(out / selection.NAMES['epi']),
               pairing_receipt=str(out / selection.NAMES['receipt']))
    config.write_text(json.dumps(cfg))
    summary = b.run(config)
    assert summary['preprocessing_ready'] == (1 if missing_second_t1 else 2)
    receipt = Path(cfg['output_dir']) / b.NAMES['receipt']
    plans = b.read_json(Path(cfg['output_dir']) / b.NAMES['plans'])
    for entry in plans:
        plan = b.verify_plan(receipt, entry['epi_key'])
        assert plan['session_scheme'] == 'image_ids'
        assert plan['date'] == '2020-01-01' and plan['t1_date'] == '2019-12-30'
        for role in ('epi', 't1'):
            assert 'ses-' + plan['session'] in Path(plan[role]['BIDS_NIFTI_PATH']).parts
    if missing_second_t1:
        assert plans[0]['session'] == first


def test_historical_binding_api_remains_available():
    import inspect
    # Both historical module paths are used in private pipeline scripts.
    packaged = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.internal.bids_identity._02_26_bind_pairs')
    released = {name for name, fn in inspect.getmembers(b.legacy, inspect.isfunction)
                if fn.__module__ == b.legacy.__name__ and not name.startswith('_')}
    for api in (b, packaged):
        assert all(callable(getattr(api, name, None)) for name in released)


@pytest.mark.parametrize('change,error', [
    ({'PhaseEncodingDirection': 'k-'}, 'axes coincide'),
    ({'PhaseEncodingAxis': 'i'}, 'phase axis mismatch'),
    ({'SliceTiming': ['0', '.5', '1', '1.5']}, 'count/type'),
    ({'SliceTiming': [[0], [.5], [1.0], [1.5]]}, 'count/type'),
    ({'SliceTiming': [0, .5, 1, float('nan')]}, 'outside TR'),
])
def test_conflicting_encoding_or_invalid_timing_cannot_authorize_pair(tmp_path, change, error):
    cfg, cp, _, _, root = fixture(tmp_path)
    bold, = root.glob('sub-*/ses-*/func/*_bold.json')
    bold.write_text(json.dumps({**json.loads(bold.read_text()), **change}))
    assert b.run(cp)['preprocessing_ready'] == 0
    files = b.read_csv(Path(cfg['output_dir']) / b.NAMES['files'])
    assert any(r['MODALITY'] == 'EPI' and error in r['REASON'] for r in files)


def test_non_k_slice_axis_used_consistently_by_binding_and_preflight(tmp_path):
    cfg, cp, _, epi, root = fixture(tmp_path)
    bold, = root.glob('sub-*/ses-*/func/*_bold.nii.gz')
    image = nib.Nifti1Image(np.zeros((4, 5, 6, 8), dtype=np.float32), np.eye(4))
    image.header.set_xyzt_units('mm', 'sec')
    image.header.set_zooms((1, 1, 1, 2))
    image.header.set_dim_info(phase=1, slice=0)
    nib.save(image, bold)
    meta = json.loads(bold.with_suffix('').with_suffix('.json').read_text())
    with pytest.raises(ValueError, match='phase axis mismatch'):
        b.inspect_header(bold, {**meta, 'PhaseEncodingDirection': 'k-'}, 'EPI')
    evidence = Path(cfg['hash_evidence'][0])
    records = b.read_csv(evidence)
    next(row for row in records if row['MODALITY'] == 'EPI')['NIFTI_SHA256'] = b.sha(bold)
    csvwrite(evidence, records)
    assert b.run(cp)['preprocessing_ready'] == 1
    path = prepare_bound(tmp_path, seeded, cfg, epi)
    settings = yaml.safe_load(path.read_text())
    preflight = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.internal.sessionwise_preprocessing._03_02_make_source_manifest')
    _, visit = preflight.inspect(settings)
    assert visit[0]['slice_axis'] == 'i'
