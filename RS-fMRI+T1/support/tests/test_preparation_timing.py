"""Synthetic Philips timing checks against the Step 1 raw NFQ audit."""
from importlib import import_module
import json

import nibabel as nib
import numpy as np
import pytest

from support.pipeline._shared import sha, write
from test_direct_conversion import mapped_selection
from test_source_qc import spine, step

direct = import_module('🔴03-bids.code._02_03_convert_dicom')
philips_repairs = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code._02_28_recover_timing').philips_repairs


def nfq_row(**changes):
    return dict(dict(RID=9999, SCANDATE='2020-01-01', SERIESDATE='2020-01-01', SERIESTIME='12:00:01',
                     MANUFACTURER='Philips Medical Systems', SERIESNUMBER='200', OVERALLQC=2,
                     REPETITIONTIME=2000, SLICETIMING='100_101_100.5_101.5'), **changes)


def source_tables(root, exports, *, duplicate=False):
    proof = json.loads(mapped_selection(root).read_text())
    mriqc = root / 'scanner.csv'
    scans = [dict(spine(iid), SeriesInstanceUID='1.2.' + iid) for iid in ('200', '201')]
    if duplicate:
        scans[1]['SeriesNumber'] = '200'
    write(mriqc, scans)
    paths = {}
    for name, rows in exports.items():
        paths[name] = root / f'{name}.csv'
        write(paths[name], rows)
    folder = root / 'source-qc'
    step.process({'MRIQC': mriqc}, paths, folder)
    for key, name in [('source_qc_receipt', 'artifact.json'), ('source_qc', 'image_qc.tsv')]:
        proof['inputs'][key] = dict(path=str(folder / name), sha256=sha(folder / name))
    return proof


def epi(root, iid='200', *, sign=1, direction=None, **changes):
    pair = dict(bids_subject_id='sub-999S9999', bids_session_id='ses-EPII' + iid + 'T1I100')
    stem = direct.pair_stem(pair, 'EPI')
    nifti = root / 'bids' / stem.with_suffix('.nii.gz')
    nifti.parent.mkdir(parents=True)
    image = nib.Nifti1Image(np.zeros((3, 2, 4, 6), dtype=np.int16), np.diag([1, 1, sign, 1]))
    image.header.set_dim_info(slice=2)
    image.header.set_xyzt_units('mm', 'sec')
    image.header.set_zooms((1, 1, 1, 2))
    nib.save(image, nifti)
    meta = dict(ImageID=iid, Manufacturer='Philips', SeriesInstanceUID='1.2.' + iid,
                RepetitionTime=2., PhaseEncodingDirection='j', SeriesNumber=int(iid))
    if direction:
        meta['SliceEncodingDirection'] = direction
    sidecar = root / 'prepared' / stem.with_suffix('.json')
    sidecar.parent.mkdir(parents=True)
    direct.save(sidecar, {**meta, **changes})
    direct.save(root / 'bids' / stem.with_suffix('.json'), {**meta, **changes})
    return sidecar, dict(SOURCE_IMAGE_ID=iid, MODALITY='EPI', SOURCE_PTID='999_S_9999', STUDY_DATE='2020-01-01',
                         SERIES_UID='1.2.' + iid, NIFTI_SHA256=sha(nifti), BIDS_NIFTI=str(stem.with_suffix('.nii.gz')),
                         CONVERTED_JSON_SHA256=sha(sidecar))


def repair(root, proof, records, path=None, recorded=None):
    return philips_repairs(root / 'prepared', proof, records, path, recorded=recorded, images_root=root / 'bids')


@pytest.mark.parametrize('sign,direction,expected', [
    (1, None, [0, 1, .5, 1.5]), (-1, None, [1.5, .5, 1, 0]),
    (1, 'k-', [1.5, .5, 1, 0]), (-1, 'k-', [0, 1, .5, 1.5])])
def test_composite_mapping_and_slice_polarity(tmp_path, sign, direction, expected):
    proof = source_tables(tmp_path, {'raw': [nfq_row()]})
    target, record = epi(tmp_path, sign=sign, direction=direction)
    source = tmp_path / 'bids' / target.relative_to(tmp_path / 'prepared')
    before = source.read_bytes()
    other, missing = epi(tmp_path, '201')
    audit = repair(tmp_path, proof, [record, missing])
    assert set(audit['unresolved']) == {'201'}
    assert 'SliceTiming' not in json.loads(other.read_text())
    assert audit['repairs']['200']['match_basis'] == 'rid-date-series-number-time'
    assert audit['repairs']['200']['nfq_row'] == 2
    assert json.loads(target.read_text()) == {**json.loads(before), 'SliceTiming': expected}
    assert source.read_bytes() == before
    assert repair(tmp_path, proof, [record, missing], audit['path'], audit) == audit
    target.write_text('{}')
    with pytest.raises(ValueError, match='verified NFQ repair'):
        repair(tmp_path, proof, [record, missing], audit['path'], audit)


@pytest.mark.parametrize('changes', [
    dict(SERIESTIME='12:00:01.001'), dict(SERIESTIME=''), dict(SCANDATE='2019-12-31'),
    dict(SERIES_UID='1.2.201'), dict(REPETITIONTIME=3000), dict(SLICETIMING='1_2_3_4'),
    dict(SLICETIMING='1_1.5_2_NaN'), dict(SLICETIMING='1_2'), dict(MANUFACTURER='Siemens'),
    dict(SLICETIMING='1_1.5__2_2.5'), dict(REPETITIONTIME=2050), dict(LONI_IMAGE='I201')])
def test_unusable_nfq_leaves_sidecar_unchanged(tmp_path, changes):
    proof = source_tables(tmp_path, {'raw': [nfq_row(**changes)]})
    target, record = epi(tmp_path)
    original = target.read_bytes()
    result = repair(tmp_path, proof, [record])
    assert result['unresolved']['200'] and not result['repairs']
    assert target.read_bytes() == original


def test_ambiguous_mriqc_and_existing_slice_timing(tmp_path):
    proof = source_tables(tmp_path, {'raw': [nfq_row()]}, duplicate=True)
    first, record = epi(tmp_path)
    other, existing = epi(tmp_path, '201', SliceTiming=[])
    result = repair(tmp_path, proof, [record, existing])
    assert 'Ambiguous' in result['unresolved']['200'] and '201' not in result['unresolved']
    assert 'SliceTiming' not in json.loads(first.read_text())
    assert json.loads(other.read_text())['SliceTiming'] == []


def test_multiple_exports_reject_conflicts_and_keep_unique_matches(tmp_path):
    proof = source_tables(tmp_path, {'z': [nfq_row(), nfq_row(SERIESNUMBER='201')],
                                     'a': [nfq_row(SLICETIMING='1_1.5_2_2.5')]})
    _, first = epi(tmp_path)
    _, other = epi(tmp_path, '201')
    result = repair(tmp_path, proof, [first, other], tmp_path / 'a.csv')
    assert set(result['unresolved']) == {'200'}
    assert result['repairs']['201']['nfq_path'] == str(tmp_path / 'z.csv')
    assert repair(tmp_path, proof, [first, other], result['path'], result) == result
    (tmp_path / 'z.csv').write_text('changed')
    with pytest.raises(ValueError, match='Step 1 QC input'):
        repair(tmp_path, proof, [first, other], result['path'], result)


def test_reject_wrong_source_and_changed_raw_audit(tmp_path):
    proof = source_tables(tmp_path, {'raw': [nfq_row()]})
    _, record = epi(tmp_path)
    with pytest.raises(ValueError, match='Step 1 QC input'):
        repair(tmp_path, proof, [record], tmp_path / 'scanner.csv')
    (tmp_path / 'source-qc/nfq_raw_audit.tsv').write_text('changed')
    with pytest.raises(ValueError, match='changed'):
        repair(tmp_path, proof, [record])


def test_uid_match_and_legacy_replay(tmp_path):
    proof = json.loads(mapped_selection(tmp_path).read_text())
    _, record = epi(tmp_path)
    path = tmp_path / 'raw.csv'
    write(path, [nfq_row(SERIES_UID='1.2.200')])
    receipt = tmp_path / 'qc.json'
    direct.save(receipt, dict(kind='source_qc_v1', inputs_sha256={str(path): sha(path)}))
    proof['inputs']['source_qc_receipt'] = dict(path=str(receipt), sha256=sha(receipt))
    audit = repair(tmp_path, proof, [record], path)
    assert audit['repairs']['200']['match_basis'] == 'series-uid'
    del audit['unresolved'], audit['repairs']['200']['match_basis'], audit['repairs']['200']['nfq_path']
    assert repair(tmp_path, proof, [record], path, audit) == audit


def test_no_optional_source_or_eligible_scan(tmp_path):
    proof = json.loads(mapped_selection(tmp_path).read_text())
    _, record = epi(tmp_path)
    _, skipped = epi(tmp_path, '201', Manufacturer='Siemens')
    assert repair(tmp_path, proof, [skipped]) is None
    assert repair(tmp_path, proof, [record])['unresolved']['200']


@pytest.mark.parametrize('changes', [
    dict(SeriesNumber=201), dict(SeriesTime='12:00:19'), dict(SeriesDate='20200102'),
    dict(SeriesInstanceUID=None), dict(PhaseEncodingDirection='k'), dict(SliceEncodingDirection='i')])
def test_contradictory_or_missing_metadata_holds_only_this_pair(tmp_path, changes):
    proof = source_tables(tmp_path, {'raw': [nfq_row(), nfq_row(SERIESNUMBER='201')]})
    target, record = epi(tmp_path, **changes)
    _, other = epi(tmp_path, '201')
    result = repair(tmp_path, proof, [record, other])
    assert set(result['repairs']) == {'201'} and set(result['unresolved']) == {'200'}
    assert 'SliceTiming' not in json.loads(target.read_text())


def test_conflicting_qform_and_sform_do_not_invent_a_slice_order(tmp_path):
    proof = source_tables(tmp_path, {'raw': [nfq_row()]})
    _, record = epi(tmp_path)
    path = tmp_path / 'bids' / record['BIDS_NIFTI']
    image = nib.Nifti1Image(np.zeros((3, 2, 4, 6), dtype=np.int16), np.eye(4), nib.load(path).header)
    image.set_qform(np.diag([1, 1, -1, 1]), code=1)
    image.set_sform(np.eye(4), code=1)
    nib.save(image, path)
    record['NIFTI_SHA256'] = sha(path)
    result = repair(tmp_path, proof, [record])
    assert 'slice orientation' in result['unresolved']['200']


def test_recorded_repair_cannot_be_dropped_or_reassigned(tmp_path):
    proof = source_tables(tmp_path, {'raw': [nfq_row()]})
    _, record = epi(tmp_path)
    audit = repair(tmp_path, proof, [record])
    with pytest.raises(ValueError, match='backup and recorded repairs'):
        repair(tmp_path, proof, [record], recorded={**audit, 'repairs': {}})
    audit['repairs']['200']['nfq_row'] = 3
    with pytest.raises(ValueError, match='repair evidence changed'):
        repair(tmp_path, proof, [record], recorded=audit)


def test_missing_optional_table_leaves_timing_unresolved(tmp_path):
    proof = source_tables(tmp_path, {'raw': [nfq_row()]})
    _, record = epi(tmp_path)
    (tmp_path / 'raw.csv').rename(tmp_path / 'unavailable.csv')
    result = repair(tmp_path, proof, [record])
    assert not result['repairs'] and 'No available' in result['unresolved']['200']
    assert repair(tmp_path, proof, [record], result['path'], result) == result


def test_independent_timing_evidence_never_supplies_missing_phase_direction(tmp_path):
    proof = source_tables(tmp_path, {'raw': [nfq_row()]})
    target, record = epi(tmp_path, PhaseEncodingDirection=None)
    result = repair(tmp_path, proof, [record])
    assert set(result['repairs']) == {'200'}
    meta = json.loads(target.read_text())
    assert meta['PhaseEncodingDirection'] is None and meta['SliceTiming'] == [0, 1, .5, 1.5]
    binder = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.bids_identity._02_26_bind_pairs')
    with pytest.raises(ValueError, match='Phase encoding direction unverified'):
        binder.inspect_header(tmp_path / 'bids' / record['BIDS_NIFTI'], meta, 'EPI')
