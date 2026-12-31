"""Temporary scan inputs for selection, path and pairing tests."""
import csv
import gzip
import json
from pathlib import Path

import nibabel as nib
import numpy as np
import pytest

from support.start._study import STEP2_DIR


def write_json(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def table(path, rows, fields=None):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]), delimiter='\t' if path.suffix == '.tsv' else ',')
        writer.writeheader(); writer.writerows(rows)


def image(path, data, tr=3.):
    path.parent.mkdir(parents=True, exist_ok=True)
    im = nib.Nifti1Image(data, np.eye(4))
    im.header.set_xyzt_units('mm', 'sec'); im.header.set_dim_info(slice=2)
    if data.ndim == 4: im.header.set_zooms((1, 1, 1, tr))
    # Fixed gzip mtime and no embedded filename: input hashes do not depend on path/time.
    path.write_bytes(gzip.compress(im.to_bytes(), mtime=0))


SUBJECT = '999_S_9999'
SCANS = (
    ('100', 'T1', '2020-01-01'),
    ('101', 'T1', '2020-01-11'),
    ('200', 'EPI', '2020-01-01'),
    ('201', 'EPI', '2020-01-09'),
    ('202', 'EPI', '2020-01-06'),
)


@pytest.fixture(scope="module")
def scan_inputs():
    return _make_inputs


def _make_inputs(root, ids=None):
    if ids is None:
        root.mkdir(parents=True, mode=0o700)
    tables = root / 'LONI_download/clindata'
    collections = {'T1': [], 'EPI': []}
    scans, grades, nfq = [], [], []
    scanner = dict(Manufacturer='Siemens', ManufacturersModelName='Synthetic', MagneticFieldStrength=3.0)
    for iid, modality, day in SCANS:
        epi = modality == 'EPI'
        label, description = ('BOLD', 'Resting State fMRI') if epi else ('T1w', 'MPRAGE')
        uid = '1.2.' + iid
        study = day.replace('-', '')
        # Keep the same visit label across acquisitions. Actual dates decide the pairs.
        collections[modality].append({'Image Data ID': 'I' + iid, 'Subject': SUBJECT, 'Acq Date': day,
                                      'Visit': 'bl', 'Phase': 'ADNI3', 'Description': description, **scanner})
        scans.append(dict(image_id=iid, ParticipantID=SUBJECT, StudyDate=day, SeriesType=label,
                          SeriesDescription=description, SeriesInstanceUID=uid, StudyInstanceUID='1.3.' + study,
                          LONIStudy='S' + study, LONISeries='S' + iid, SeriesNumber=iid,
                          MRIProtocolPhase='ADNI3', SeriesTime='12:00:00'))
        grades.append(dict(LONI_IMAGE='I' + iid, PTID=SUBJECT, RID='9999', SERIES_DATE=day,
                           SERIES_TYPE=label, SERIESINSTANCEUID=uid, STUDYINSTANCEUID='1.3.' + study,
                           LONI_STUDY='S' + study, LONI_SERIES='S' + iid, SERIES_QUALITY='2',
                           SERIES_SELECTED='TRUE', STUDY_OVERALLPASS='1', PROTOCOL_STATUS='1',
                           STUDY_PROTOCOL_STATUS='1', SERIES_COMMENTS='', PROTOCOL_COMMENTS='',
                           STUDY_COMMENTS='', STUDY_PROTOCOL_COMMENT=''))
        if epi:
            nfq.append(dict(LONIImage='I' + iid, RID='9999', StudyDate=day, SeriesInstanceUID=uid,
                            OVERALLQC='2', SLICETIMING=''))

        if iid == '202' or (ids is not None and iid not in ids):
            continue
        stem = root / STEP2_DIR / SUBJECT / modality / f'{SUBJECT}_{modality}_{day}_I{iid}'
        shape = (4, 4, 4, 8) if epi else (4, 4, 4)
        image(stem.with_suffix('.nii.gz'), np.full(shape, int(iid), dtype=np.int16), tr=2.0)
        metadata = dict(**scanner, SeriesInstanceUID=uid, AcquisitionDateTime=day + 'T12:00:00')
        if epi:
            metadata.update(RepetitionTime=2.0, SliceTiming=[0.0, .5, 1.0, 1.5], PhaseEncodingDirection='j')
        write_json(stem.with_suffix('.json'), metadata)

    if ids is not None:
        return
    for modality, rows in collections.items():
        table(root / 'collections' / (modality + '.csv'), rows)
    table(tables / 'MRIQC.csv', scans)
    table(tables / 'MAYO_ADNI3.csv', grades)
    table(tables / 'MAYO_GO2.csv', [], ['LONI_IMAGE', 'PTID'])
    table(tables / 'DELMRSCANS.csv', [], ['IMAGEID', 'SUBJECTID', 'SCANDATE', 'DELETEDATE'])
    table(tables / 'NFQ.csv', nfq)


@pytest.fixture
def legacy_step3():
    """Recreate earlier on-disk formats from a synthetic current conversion."""
    from support.pipeline._participant_metadata import step3_inventory, write_subject
    from support.pipeline._shared import sha

    def convert(folder, *, separate=True):
        path = folder / (folder.name + '_mapping.json')
        current = json.loads(path.read_text())
        mapping = {k: current[k] for k in ('SubjectID', 'BIDSSubjectID', 'Sessions')}
        write_json(path, mapping)
        if separate:
            write_subject(folder, 'Step03', mapping['SubjectID'], selection=current['selection'],
                          dataset_description=current['dataset_description'], sessions=mapping['Sessions'],
                          files_sha256=step3_inventory(mapping, sha(path)), mapping_sha256=sha(path))

    return convert
