"""Synthetic participant ZIPs, multi-site merges, and review of relocated evidence."""
import fcntl
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import runpy
import subprocess
import sys
import zipfile

from openpyxl import load_workbook
import pytest

from test_study_commands import cli, make_existing_original, study_inputs
from test_xcpd_integrated import finalrow
from support.pipeline import _xcpd_review as xcpd
from support.pipeline._shared import read, sha, write
from support.start._study import PIPELINE, STEP2_DIR, STEP3_DIR, template
from support.workflow._archive_files import Bundle, FORMAT, SUBJECT_FORMAT

SCRIPT = Path(__file__).resolve().parents[2] / '🔴06-archive-merge/code/06_00_archive.py'


def archive(*args, fail=False):
    p = subprocess.run([sys.executable, SCRIPT, *args], text=True, capture_output=True)
    assert (p.returncode != 0) == fail, p.stdout + p.stderr
    return p.stderr if fail else p.stdout


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value) if not isinstance(value, str) else value)
    return path


def sample(root, number='9999', epi='200', t1='100', legacy=False):
    person = '999_S_' + number
    tag = ('ADNI' if legacy else '') + person.replace('_', '')
    sub = 'sub-' + tag
    session = 'ses-20200101' if legacy else f'ses-EPII{epi}T1I{t1}'
    bids = root / 'sources' / tag / 'bids' if legacy else root / 'bids'
    put(bids / 'dataset_description.json', dict(Name='Synthetic', BIDSVersion='1.10.0'))
    for kind, suffix, iid in [('anat', 'T1w', t1), ('func', 'task-rest_bold', epi)]:
        stem = bids / sub / session / kind / (sub + '_' + session + '_' + suffix)
        put(stem.with_suffix('.json'), dict(ImageID=iid, PhaseEncodingDirection='j'))
        put(stem.with_suffix('.nii.gz'), 'synthetic ' + iid)
    if legacy:
        put(root / 'inputs/raw' / person / 'EPI' / f'{person}_EPI_2020-01-01_I{epi}.json', {})
        put(root / 'inputs/raw/999_S_9998/T1/held.json', {})
        put(root / 'status.json', dict(subjects={tag: dict(status='completed_QC_pending'),
            'ADNI999S9998': dict(status='held_source_metadata', blocker='Missing metadata')}))
        put(root / 'runs' / tag / 'work/skip.log', 'temporary')
        put(root / 'config' / (tag + '.yaml'), 'seed: 1123')
        pair = root / 'results' / person / 'EPI_20200101_MT1_20200101'
        put(pair / 'pair_metadata.json', dict(ptid=person, subject=tag, execution_session_label='20200101',
            epi_image_id=epi, mt1_image_id=t1, epi_date='20200101', mt1_date='20200101'))
        put(pair / 'fmriprep' / (sub + '.html'), 'example')
        put(root / 'runs' / tag / 'derivatives/fmriprep' / (sub + '.html'), 'example')
        attempt = pair / 's10/config/runs/one/attempt-001'
        put(attempt / 'execution.json', dict(exit_code=0))
        put(attempt / 'output_validation.json', dict(xcpd_status='success'))
        put(attempt / 'derivatives' / sub / 'test.tsv', 'FC')
    else:
        (root / 'metadata').mkdir()
        write(root / 'metadata/bids_session_mapping.tsv', [dict(subject_id=person, bids_subject_id=sub,
              bids_session_id=session, epi_image_id='I'+epi, t1_image_id='I'+t1, epi_date='2020-01-01', t1_date='2020-01-01')])
        put(root / 'derivatives/fmriprep' / sub / session / 'test.txt', number)
        put(root / 'derivatives/fmriprep/dataset_description.json',
            dict(Name='synthetic', DatasetType='derivative', BIDSVersion='1.10.0'))
        put(root / '03-imaging/analysis/demo/tsv' / person / 'test.tsv', 'matrix')
    return person


def test_step6_terminal_reports_archives_and_verified_outputs(tmp_path, monkeypatch, capsys):
    pytest.importorskip('rich')
    monkeypatch.setattr(sys.stdout, 'isatty', lambda: True)
    monkeypatch.setenv('TERM', 'xterm-256color')

    def run(*args, fail=False):
        monkeypatch.setattr(sys, 'argv', [str(SCRIPT), *map(str, args)])
        if fail:
            with pytest.raises(SystemExit) as exc:
                runpy.run_path(str(SCRIPT), run_name='__main__')
            assert exc.value.code == 1
        else:
            runpy.run_path(str(SCRIPT), run_name='__main__')
        text = capsys.readouterr().out
        assert 'ADNI Pipeline | Step 06' in text
        return text

    step = tmp_path / 'Custom archive step'
    first, second = step / 'archives/A', step / 'archives/B'
    study = tmp_path / 'Study [A]'
    person = sample(study)
    preview = run('pack', study, '--dry-run')
    assert 'Dry run' in preview and person in preview and 'Success' not in preview
    assert not step.exists()
    packed = run('pack', study, '--output', first)
    assert packed.index('1/1 ZIPs (100%)') < packed.index('Participant ZIPs saved') < packed.index('Success')
    assert 'Saved to' in packed
    assert person in packed and str(first / (person + '.zip')) in packed
    assert 'Creating participant ZIP' in packed and 'Writing manifest' in packed
    assert 'Computing ZIP checksum' in packed and 'ZIP elapsed' in packed
    assert 'Publishing participant ZIPs' in packed
    assert [path.name for path in first.iterdir()] == [person + '.zip']
    with zipfile.ZipFile(first / (person + '.zip')) as package:
        manifest = json.loads(package.read('manifest.json'))
        assert manifest['format'] == SUBJECT_FORMAT and manifest['subject'] == person
        assert 'processing' in manifest and 'pairs' in manifest
    assert not any((first / name).exists() for name in ('cohort_metadata.zip', 'archive-index.json',
                                                         'processing_master.xlsx'))
    checked = run('verify', first)
    assert '1/1 ZIPs (100%)' in checked and 'Success' in checked and 'Saved to' not in checked
    assert str(first / (person + '.zip')) in checked
    assert 'Checking ZIP manifest' in checked and 'SHA-256' in checked
    assert 'Output       ' not in checked
    study_b = tmp_path / 'Study B'
    sample(study_b, '9998', '201', '101')
    run('pack', study_b, '--output', second)
    merged = run('merge', first, second, '--step-dir', step)
    assert person in merged and '999_S_9998' in merged
    assert 'Checking and restoring' in merged and 'Rebuilding BIDS' in merged
    assert merged.index('Writing session mappings') < merged.index('Publishing merged cohort')
    assert '2/2 ZIPs (100%)' in merged and 'Mapped pairs 2' in merged
    assert str(step / 'cohort/archive-merge.json') in merged and 'Success' in merged
    assert (step / 'cohort/processing_master.xlsx').is_file()
    (first / (person + '.zip')).write_bytes(b'damaged')
    failed = run('verify', first, fail=True)
    assert 'Failed' in failed and 'Success' not in failed and 'Saved to' not in failed


def test_step6_live_transfer_timer_and_counters(monkeypatch):
    pytest.importorskip('rich')
    from io import BytesIO
    from types import SimpleNamespace
    from support.start import _console
    from support.workflow._archive_files import stream

    clock = [100]
    monkeypatch.setattr(_console, 'time', SimpleNamespace(monotonic=lambda: clock[0]))
    display = _console.ArchiveDisplay(1, 3)
    display.stage('Creating participant ZIP')
    clock[0] += 2
    block = b'x' * (1024 * 1024)
    display.file('Writing ZIP member', 'scan [A].nii', 2, 5, len(block) + 1)

    class Source(BytesIO):
        def read(self, size):
            if self.tell() == len(block):
                clock[0] += 9
                text = display.render().plain
                assert '1/3 ZIPs (33%)' in text and 'ZIP elapsed 00:00:11' in text
                assert '00:00:09  Writing ZIP member' in text and 'scan [A].nii' in text
                assert '2/5 · 1,048,576/1,048,577 bytes' in text
            return super().read(size)

    target = BytesIO()
    assert stream(Source(block + b'y'), target, progress=display) == sha256(block + b'y').hexdigest()
    assert target.getvalue() == block + b'y'
    display.stage('Writing manifest')
    clock[0] += 3
    text = display.render().plain
    assert '00:00:11  Creating' in text and '00:00:03  Writing manifest' in text
    assert 'scan [A]' not in text


def test_legacy_pack_keeps_holds_and_deduplicates(tmp_path):
    root, out, target = (tmp_path / x for x in ['legacy runtime', 'archive', 'combined'])
    person = sample(root, legacy=True)
    assert 'held_source_metadata' in archive('pack', root, '--dry-run')
    assert not out.exists()
    archive('pack', root, '--output', out)
    assert 'Verified ' + person + '.zip' in archive('verify', out)
    assert 'Verified ' + person + '.zip' in archive('verify', out / (person + '.zip'))
    assert sorted(path.name for path in out.iterdir()) == ['999_S_9998.zip', person + '.zip']
    assert not (out / 'processing_master.xlsx').exists()
    with zipfile.ZipFile(out / (person + '.zip')) as zip_file:
        meta = json.loads(zip_file.read('manifest.json'))
        files = meta['files']
        assert not any('skip.log' in p for p in files)
        assert 'evidence/config/ADNI999S9999.yaml' in files
        assert len({r['member'] for p, r in files.items() if p.endswith('.html')}) == 1
        assert meta['pairs'][0]['epi_image_id'] == 'I200'
    archive('merge', out, '--output', target)
    assert (target / 'processing_master.xlsx').is_file()
    sheet = load_workbook(target / 'processing_master.xlsx').active
    assert sheet.max_row == 3
    assert any(r[6] == 'held_source_metadata' for r in list(sheet.values)[1:])
    assert (target / 'original/999_S_9998/T1/held.json').exists()
    assert (target / 'derivatives/xcp_d/sub-ADNI999S9999/test.tsv').read_text() == 'FC'
    assert (target / 'derivatives/fmriprep/sub-ADNI999S9999.html').is_file()
    assert not (target / 'bids/participants.tsv').exists()
    receipt = json.loads((target / 'archive-merge.json').read_text())
    assert receipt['bids_participants'] == 1
    assert receipt['imaging_review'] == 'storage_only'
    assert 'Storage-only' in cli('🔴07-quality-control/code/06_00_review_cohort.py', target, 'iqms', success=False).stderr
    assert (root / 'runs/ADNI999S9999/work/skip.log').exists()
    assert (target / 'archive-records' / person / 'source-0001/evidence/config/ADNI999S9999.yaml').is_file()


def test_independent_batches_and_collisions(tmp_path):
    a, b, merged = tmp_path / 'a', tmp_path / 'b', tmp_path / 'cohort'
    for index, dest in enumerate((a, b)):
        root = tmp_path / f'host {index}'
        person = sample(root, str(9999-index), str(200+index), str(100+index))
        put(root / STEP2_DIR / person / 'EPI' / f'{person}_EPI_2020-01-01_I{200+index}.json', {})
        write(root / STEP2_DIR / 'conversion-audit.tsv', [dict(IMAGE_ID=str(200+index), status='converted')])
        bids = root / 'bids'
        if index:
            bids = bids.rename(root / STEP3_DIR)
            (bids / 'participants.tsv').write_bytes(b'\xff')
            put(bids / 'task-rest_bold.json', 'invalid')
        else:
            write(bids / 'participants.tsv', [dict(participant_id='sub-999S9999', site='999')])
            put(bids / 'task-rest_bold.json', {'TaskName': 'rest'})
        archive('pack', root, '--output', dest)
        error = archive('pack', root, '--output', dest, fail=True).lower()
        assert 'already exists' in error or 'new output' in error
    archive('merge', a, b, '--output', merged)
    assert json.loads((merged / 'archive-merge.json').read_text())['bids_participants'] == 2
    for index in range(2):
        original = tmp_path / f'host {index}' / STEP2_DIR / 'conversion-audit.tsv'
        record = merged / 'archive-records' / f'999_S_{9999-index}' / f'source-{index+1:04d}'
        assert (record / 'evidence/original/conversion-audit.tsv').read_bytes() == original.read_bytes()
    for name in ('participants.tsv', 'task-rest_bold.json'):
        assert not (merged / 'bids' / name).exists()
        for index, directory in enumerate(('bids', STEP3_DIR)):
            original = tmp_path / f'host {index}' / directory / name
            assert not (merged / 'archive-records' / f'999_S_{9999-index}' / f'source-{index+1:04d}' /
                        'evidence/bids' / name).exists()
    assert len(read(merged / 'bids_session_mapping.tsv')) == 2
    assert len(list((merged / 'derivatives/fmriprep').glob('sub-*'))) == 2
    assert len(list((merged / '03-imaging/analysis').rglob('test.tsv'))) == 2
    assert any(message in archive('merge', a, '--output', merged, fail=True).lower()
               for message in ('already exists', 'new output'))
    bad = tmp_path / 'rejected'
    assert 'Duplicate participant' in archive('merge', a, a, '--output', bad, fail=True)
    assert not bad.exists()
    damaged = b / '999_S_9998.zip'
    saved = damaged.read_bytes()
    damaged.write_bytes(saved[:-8])
    assert 'checksum' in archive('verify', b, fail=True)
    assert 'checksum' in archive('merge', a, b, '--output', bad, fail=True)
    assert not bad.exists()
    damaged.unlink()
    assert 'Missing' in archive('verify', b, fail=True)


def test_old_archive_keeps_optional_metadata_only_as_evidence(tmp_path):
    root = tmp_path / 'source'
    subject = sample(root)
    bids = root / 'bids'
    sub = 'sub-999S9999'
    row = dict(participant_id='other', site='999')
    person = Bundle(subject, bids_subject=sub, participant=row, status='BIDS', pairs=[], images=[], review=[])
    person.add('bids/dataset_description.json', bids / 'dataset_description.json')
    for path in (bids / sub).rglob('*.*'):
        person.add(path.relative_to(root), path)
    shared = Bundle('cohort_metadata', subjects=[subject])
    task = put(bids / 'task-rest_bold.json', {'TaskName': 'rest'})
    shared.add('bids/task-rest_bold.json', task)
    packages = tmp_path / 'packages'
    packages.mkdir()
    archives = dict(bundle.write(packages) for bundle in (person, shared))
    workbook = put(packages / 'processing_master.xlsx', 'synthetic')
    put(packages / 'archive-index.json', dict(format=FORMAT, archives=archives, workbook_sha256=sha(workbook)))
    dest = tmp_path / 'restored'
    archive('merge', packages, '--output', dest)
    records = dest / 'archive-records'
    manifest = records / 'batch-0001' / subject / 'manifest.json'
    assert json.loads(manifest.read_text())['participant'] == row
    assert (records / 'batch-0001/cohort_metadata/evidence/bids/task-rest_bold.json').read_bytes() == task.read_bytes()
    assert not (dest / 'bids/participants.tsv').exists()
    assert not (dest / 'bids/task-rest_bold.json').exists()


@pytest.mark.parametrize('folder, state', [(STEP2_DIR, STEP2_DIR), ('nifti_from_dicom', '02-bids')])
def test_pack_original_only_honors_active_lock(tmp_path, folder, state):
    root = tmp_path / 'study'
    original = put(root / folder / '999_S_9999/EPI/999_S_9999_EPI_2020-01-01_I200.json', {})
    lock = put(root / state / '.running.lock', '')
    output = tmp_path / 'packages'
    with lock.open('a') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        archive('pack', root, '--output', output, fail=True)
        assert not output.exists()
    archive('pack', root, '--output', output)
    with zipfile.ZipFile(output / '999_S_9999.zip') as package:
        assert package.read('original/' + str(original.relative_to(root / folder))) == original.read_bytes()


@pytest.mark.parametrize('member', ['../escape', '/outside', 'bids/../evil', 'bids/other/foreign', 'C:\\unsafe'])
def test_unsafe_archive_members_never_written(tmp_path, member):
    path = tmp_path / '999_S_9999.zip'
    meta = dict(format='adni-rsfmri-archive-v1', subject=path.stem, bids_subject='sub-999S9999',
                files={member: dict(member=member, sha256=sha256(b'x').hexdigest(), size=1)})
    raw = (json.dumps(meta, indent=2, sort_keys=True) + '\n').encode()
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr(member, b'x')
        z.writestr('manifest.json', raw)
        z.comment = sha256(raw).hexdigest().encode()
    target = tmp_path / 'bad'
    archive('merge', path, '--output', target, fail=True)
    assert not target.exists() and not (tmp_path / 'escape').exists()


def test_conflicting_image_and_external_link(tmp_path):
    root = tmp_path / 'source'
    sample(root)
    f = root / 'bids/sub-999S9999/outside'
    f.symlink_to(put(tmp_path / 'private.txt', 'private'))
    assert 'External link' in archive('pack', root, '--output', tmp_path / 'a', fail=True)
    f.unlink()
    archive('pack', root, '--output', tmp_path / 'a')
    sample(tmp_path / 'second', '9997')
    archive('pack', tmp_path / 'second', '--output', tmp_path / 'b')
    assert 'Image ID' in archive('verify', tmp_path / 'a', tmp_path / 'b', fail=True)


def test_multiple_visits_share_one_t1_and_restore_report_links(tmp_path):
    root, archive_dir, dest = (tmp_path / name for name in ('visits', 'archive', 'restored'))
    person = sample(root)
    base = root / 'bids/sub-999S9999'
    first, second = 'ses-EPII200T1I100', 'ses-EPII201T1I100'
    for original in (base / first).glob('*/*'):
        contents = original.read_text().replace('200', '201')
        put(base / second / original.parent.name / original.name.replace(first, second), contents)
    mapping = root / 'metadata/bids_session_mapping.tsv'
    row, = read(mapping)
    write(mapping, [row, dict(row, bids_session_id=second, epi_image_id='I201')])
    derivatives = root / 'derivatives/fmriprep'
    rel = Path('logs/reports/sub-999S9999') / first / 'sub-999S9999' / first
    (derivatives / rel.parent).mkdir(parents=True)
    (derivatives / rel).symlink_to(derivatives / 'sub-999S9999' / first, target_is_directory=True)
    archive('pack', root, '--output', archive_dir)
    with zipfile.ZipFile(archive_dir / (person + '.zip')) as z:
        meta = json.loads(z.read('manifest.json'))
        assert len(meta['pairs']) == 2
        assert not any(str(rel) in name for name in meta['files'])
    archive('merge', archive_dir, '--output', dest)
    assert not (dest / 'bids/participants.tsv').exists()
    assert not (dest / 'bids/task-rest_bold.json').exists()
    assert len(read(dest / 'bids_session_mapping.tsv')) == 2
    assert len(list((dest / 'bids/sub-999S9999').glob('*/anat/*.nii.gz'))) == 2
    link = dest / 'derivatives/fmriprep' / rel
    assert link.is_symlink() and link.resolve().is_relative_to(dest)
    assert (link / 'test.txt').read_text() == '9999'


def test_step4b_image_decisions_follow_each_participant_across_batches(tmp_path):
    packages, originals = [], {}
    for iid in ('200', '201'):
        study = tmp_path / ('batch ' + iid)
        original = study / STEP2_DIR
        make_existing_original(tmp_path / ('fixture' + iid), original)
        for path in original.glob('*/EPI/*'):
            path.rename(path.with_name(path.name.replace('I200', 'I' + iid)))
        bold, = original.glob('*/EPI/*.json')
        meta = json.loads(bold.read_text())
        del meta['SliceTiming']
        meta['SeriesInstanceUID'] = '1.2.' + iid
        bold.write_text(json.dumps(meta))
        cli('🔴03-bids/code/02_00_prepare_bids.py', study)
        cli('🔴04-preprocessing-fMRIPrep/b-preprocessing/code/03_00_preprocess.py', study)
        name = f'I{iid}.json'
        decision = study / 'Step04B_preprocessing-fMRIPrep/999_S_9999/images' / name
        originals[name] = decision.read_bytes()
        assert not (study / STEP3_DIR / 'dataset_description.json').exists()
        package = tmp_path / ('zip' + iid)
        archive('pack', study, '--output', package)
        archive('verify', package)
        with zipfile.ZipFile(package / '999_S_9999.zip') as z:
            assert z.read('03-imaging/images/' + name) == originals[name]
        packages.append(package)

    merged = tmp_path / 'merged'
    archive('merge', *packages, '--output', merged)
    receipt = json.loads((merged / 'archive-merge.json').read_text())
    for name, content in originals.items():
        path = merged / '03-imaging/images' / name
        assert path.read_bytes() == content
        assert receipt['files'][path.relative_to(merged).as_posix()] == sha(path)
    assert len(list((merged / '03-imaging/images').glob('*.json'))) == 2
    decision.write_text('{}')
    changed = archive('pack', study, '--output', tmp_path / 'invalid', fail=True).lower()
    assert 'image record changed' in changed or 'participant output changed' in changed


@pytest.mark.parametrize('legacy', [False, True])
def test_pack_uses_verified_participant_evidence_without_step1_inputs(tmp_path, legacy_step3, legacy):
    study = tmp_path / 'study'
    study_inputs(study)
    make_existing_original(tmp_path, study / STEP2_DIR)
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    if legacy:
        legacy_step3(study / STEP3_DIR / 'sub-999S9999')
    (study / 'collections/EPI.csv').unlink()
    target = tmp_path / 'packed'
    archive('pack', study, '--output', target)
    archive('verify', target)
    with zipfile.ZipFile(target / '999_S_9999.zip') as package:
        saved = json.loads(package.read('manifest.json'))['step4a']
        assert saved['ages'][0]['Age'] == '70'
        assert saved['quality'][0]['SOURCE_QC_STATUS'] == 'pass'

    # An updated manifest checksum cannot legitimize a changed age that
    # disagrees with the source participant's independently stored selection.
    from support.workflow._archive_files import encoded
    altered = tmp_path / 'altered/999_S_9999.zip'
    altered.parent.mkdir()
    with zipfile.ZipFile(target / altered.name) as source, zipfile.ZipFile(altered, 'w') as dest:
        for name in source.namelist():
            content = source.read(name)
            if name == 'manifest.json':
                manifest = json.loads(content)
                manifest['step4a']['ages'][0]['Age'] = '71'
                content = encoded(manifest)
                dest.comment = sha256(content).hexdigest().encode()
            dest.writestr(name, content)
    assert 'differs from the Step 3 participant record' in archive('verify', altered, fail=True)

    subject = study / STEP3_DIR / 'sub-999S9999'
    for path in subject.glob('*.json'):
        content = path.read_bytes()
        if legacy:
            path.write_bytes(content + b' ' if path.name.endswith('_mapping.json') else b'{}')
        else:
            path.write_text(json.dumps(dict(json.loads(content), selection=None)))
        assert 'changed' in archive('pack', study, '--output', tmp_path / 'invalid', fail=True).lower()
        path.write_bytes(content)

    original = study / STEP2_DIR
    original.rename(tmp_path / 'offline')
    (study / 'Step01_selection/2.selected-data/bids_session_mapping.tsv').write_text('stale')
    target = tmp_path / 'bids-only'
    archive('pack', study, '--output', target)
    archive('verify', target)
    with zipfile.ZipFile(target / '999_S_9999.zip') as package:
        manifest = json.loads(package.read('manifest.json'))
        assert manifest['bids_only'] and manifest['step4a'] == saved
        assert not any(name.startswith('original/') for name in manifest['files'])
    assert 'Missing input directory' in archive('pack', study, '--original', original,
                                                '--output', tmp_path / 'missing', fail=True)


def test_real_study_entrypoints_archive(tmp_path):
    study = tmp_path / 'study'
    study_inputs(study)
    make_existing_original(tmp_path, study / STEP2_DIR)
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    # Simulate a legacy dataset whose root description was pinned before removal.
    description = study / STEP3_DIR / 'dataset_description.json'
    record, = description.parent.glob('sub-*/sub-*_mapping.json')
    put(description, json.loads(record.read_text())['dataset_description'])
    cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study)
    description.unlink()
    put(study / 'metadata/binding-2/unrelated.json', {})
    put(study / 'metadata/nifti.json', {})
    put(study / STEP2_DIR / 'sourcedata/conversion/conversion.json', {'source': 'Step 2'})
    assert '1 participants' in archive('pack', study / STEP3_DIR, '--dry-run')
    archive('pack', study / STEP2_DIR, '--output', tmp_path / 'packed')
    archive('verify', tmp_path / 'packed')
    mapping = study / STEP3_DIR / 'sub-999S9999/sub-999S9999_mapping.json'
    session, = json.loads(mapping.read_text())['Sessions']
    paths = [(session[role]['OriginalStem'] + ext, session[role]['BIDSStem'] + ext)
             for role in ('FMRI', 'T1') for ext in ('.nii.gz', '.json')]
    with zipfile.ZipFile(tmp_path / 'packed/999_S_9999.zip') as package:
        manifest = json.loads(package.read('manifest.json'))
        files = manifest['files']
        assert manifest['format'] == SUBJECT_FORMAT
        assert manifest['subject'] == '999_S_9999' and 'processing' in manifest
        assert manifest['status'] == 'BIDS'
        assert len(manifest['pairs']) == 1 and manifest['pairs'][0]['epi_image_id'] == 'I200'
        assert not any(name.startswith(('metadata/batch_metadata.json', 'evidence/batch_metadata.json'))
                       for name in files)
        receipt_name = 'evidence/02-bids/binding/07.binding-receipt.json'
        assert files[receipt_name]['sha256'] == sha(study / 'Step04A_preparation/binding/07.binding-receipt.json')
        assert files['bids/sub-999S9999/sub-999S9999_mapping.json']['sha256'] == sha(mapping)
        for src, dst in paths:
            record = files['original/' + src]
            assert record['sha256'] == sha(study / STEP2_DIR / src)
            if src.endswith('.nii.gz'):
                assert record['member'] == files['bids/' + dst]['member']
    restored = tmp_path / 'restored'
    archive('merge', tmp_path / 'packed', '--output', restored)
    for src, dst in paths:
        original = restored / 'original' / src
        assert sha(original) == sha(study / STEP2_DIR / src) and not original.samefile(restored / 'bids' / dst)
    record = restored / 'archive-records/999_S_9999/source-0001'
    saved_manifest = json.loads((record / 'manifest.json').read_text())
    assert saved_manifest['status'] == manifest['status']
    assert saved_manifest['pairs'] == manifest['pairs']
    assert saved_manifest['step4a'] == manifest['step4a']
    assert (record / 'evidence/02-bids/binding/07.binding-receipt.json').is_file()
    assert json.loads((record / 'evidence/original/sourcedata/conversion/conversion.json').read_text()) == {'source': 'Step 2'}
    assert json.loads((restored / 'bids/sub-999S9999/sub-999S9999_mapping.json').read_text()) == json.loads(mapping.read_text())
    assert (restored / 'processing_master.xlsx').is_file()
    assert not (study / STEP3_DIR / 'sourcedata').exists()
    assert (record / 'bids/sub-999S9999/sub-999S9999_mapping.json').is_file()
    for path in (study / STEP3_DIR).glob('sub-*/ses-*/*/*'):
        assert sha(path) == sha(tmp_path / 'restored/bids' / path.relative_to(study / STEP3_DIR))


@pytest.mark.parametrize('repaired', [False, True])
def test_relocated_review_checks_original_execution_and_phase(tmp_path, repaired):
    from test_study_commands import mayo_phase_row

    study = tmp_path / 'study'
    tables = study_inputs(study)
    write(tables / 'MAYO_GO2.csv', [mayo_phase_row('200', 'AP')])
    make_existing_original(tmp_path, study / STEP2_DIR)
    if repaired:
        original, = (study / STEP2_DIR).glob('*/EPI/*.json')
        meta = json.loads(original.read_text())
        del meta['PhaseEncodingDirection']
        put(original, meta)
    cli('🔴01-selection/code/01_00_select_scans.py', study)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study)
    receipt = study / 'Step04A_preparation/binding/07.binding-receipt.json'
    if repaired:
        revised = tmp_path / 'revised binding'
        cli('🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study, '--binding-dir', revised)
        put(revised / 'unrelated.json', {})
        receipt = revised / receipt.name
        raw, = (study / STEP3_DIR).glob('sub-*/ses-*/func/*.json')
        assert 'PhaseEncodingDirection' not in json.loads(raw.read_text())
        fixed = revised / 'metadata' / raw.relative_to(study / STEP3_DIR)
        assert json.loads(fixed.read_text())['PhaseEncodingDirection'] == 'j-'
        digest = sha(raw)
    plan, = json.loads((receipt.parent / '05.execution-plans.json').read_text())
    folder = study / '03-imaging'
    put(folder / 'cohort.json', dict(receipt=str(receipt), sha256=sha(receipt), epi_keys=[plan['epi_key']]))
    config = template('xcpd_linc.seeded.example.json')
    config.update(root=str(folder), verified_case_archives=True)
    put(folder / 'xcpd.json', config)
    identity = dict(config, repo=str(PIPELINE))
    cid = identity['run_id'] + '-' + xcpd.digest(identity)[:12]
    put(folder / 'postprocessing' / cid / 'configuration.json', dict(identity, _config_id=cid))
    sub, ses = 'sub-' + plan['subject'], 'ses-' + plan['session']
    case = folder / 'cases/I200'
    pair = folder / 'results' / plan['ptid'] / plan['session']
    target = case / 'results' / plan['ptid'] / plan['session']
    pair.parent.mkdir(parents=True)
    pair.symlink_to(target, target_is_directory=True)
    put(folder / 'processed-pairs.json', dict(config_id=cid, pairs=[str(pair)]))
    put(target / 'pair_metadata.json', dict(ptid=plan['ptid'], subject=plan['subject'], pair_id=plan['session'],
        execution_session_label=plan['session'], session_scheme='image_ids', epi_image_id='200', mt1_image_id='100',
        epi_date=plan['date'], mt1_date=plan['t1_date'], delivery_status='processing_complete_QC_pending',
        execution_identity=dict(mriqc={}, fmriprep={})))
    for tool in ['mriqc', 'fmriprep']:
        put(case / 'runs' / plan['subject'] / 'logs' / f'job_{tool}_{sub}_{ses}/run.json',
            dict(status='execution_completed_QC_required', exit_code=0, input_unchanged=True))
    stage = target / 's10' / cid
    row = dict(finalrow(), config_id=cid, sub=sub, ses=ses, ptid=plan['ptid'], site='999', source_pair=str(pair),
               pair_id=plan['session'], epi_image_id='200', mt1_image_id='100', epi_date=plan['date'], mt1_date=plan['t1_date'])
    run = 'runs/' + xcpd.run_key(row) + '/attempt-001'
    attempt = stage / run
    artifact = put(attempt / 'derivatives/data.tsv', 'synthetic')
    evidence = [put(stage / 'pre_qc.json', dict(config_id=cid, rows=[row])),
                put(attempt / 'execution.json', dict(exit_code=0, config_id=cid, input_unchanged=True)),
                put(attempt / 'output_validation.json', dict(config_id=cid, xcpd_status='success')),
                put(attempt / 'output_manifest.json', {'data.tsv': sha(artifact)})]
    run_row = {k: row[k] for k in (*xcpd.KEYS, 'pre_xcpd_qc_status', 'xcpd_status', 'functional_outputs_valid')}
    run_row['xcpd_attempt'] = str(pair / 's10' / cid / run)
    put(stage / 'archive_ready.json', dict(config_id=cid, subject=plan['subject'],
        status='postprocessing_complete_final_QC_pending', evidence={str(f.relative_to(target)): sha(f) for f in evidence},
        runs=[run_row]))
    dest = tmp_path / 'merged'
    archive('pack', study, '--output', tmp_path / 'packages')
    if repaired:
        with zipfile.ZipFile(tmp_path / 'packages/999_S_9999.zip') as z:
            manifest = json.loads(z.read('manifest.json'))
            assert manifest['format'] == SUBJECT_FORMAT
            assert manifest['step4a']['pairs'][0]['epi_image_id'] == 'I200'
            assert manifest['step4a']['mapping_sha256'] == sha(study / STEP3_DIR / 'sub-999S9999/sub-999S9999_mapping.json')
            receipt_name = 'evidence/02-bids/binding/07.binding-receipt.json'
            assert manifest['files'][receipt_name]['sha256'] == sha(receipt)
            assert not any('unrelated.json' in name for name in manifest['files'])
        saved = raw.rename(tmp_path / 'outside.json')
        raw.symlink_to(saved)
        assert 'redirected' in archive('pack', study, '--output', tmp_path / 'redirected', fail=True).lower()
        raw.unlink()
        saved.rename(raw)
    t1, = (study / STEP3_DIR).glob('sub-*/ses-*/anat/*.json')
    original = t1.read_bytes()
    t1.write_bytes(original + b'\n')
    assert 'changed' in archive('pack', study, '--output', tmp_path / 'changed', fail=True)
    assert not (tmp_path / 'changed').exists()
    t1.write_bytes(original)
    study.rename(tmp_path / 'offline')
    archive('merge', tmp_path / 'packages', '--output', dest)
    out = dest / '03-imaging'
    flags = out / 'cohort-iqms/all_IQMs_with_QC_flags_clean.tsv'
    flags.parent.mkdir()
    write(flags, [dict(sub=sub, ses=ses, exclude_mriqc=0)])
    cli('🔴07-quality-control/code/06_00_review_cohort.py', dest, 'preview')
    report, = out.glob('postprocessing/*/review-preview.tsv')
    assert read(report)[0]['phase_qc_status'] == ('restored' if repaired else 'mismatch')
    if repaired:
        assert load_workbook(dest / 'processing_master.xlsx').active['H2'].value == 'j-'
        raw_copy = dest / 'bids' / raw.relative_to(study / STEP3_DIR)
        assert sha(raw_copy) == digest
        archived = dest / 'archive-records/999_S_9999/source-0001/evidence/02-bids/binding/metadata'
        archived = archived / raw.relative_to(study / STEP3_DIR)
        assert sha(archived) == sha(fixed)
        archived.write_bytes(archived.read_bytes() + b' ')
        assert 'Archived preparation evidence changed' in cli(
            '🔴07-quality-control/code/06_00_review_cohort.py', dest, 'preview', success=False).stderr
        archived.write_bytes(fixed.read_bytes())
        saved = raw_copy.read_bytes()
        raw_copy.write_bytes(saved + b'\n')
        assert 'changed' in cli('🔴07-quality-control/code/06_00_review_cohort.py',
                                dest, 'preview', success=False).stderr
        raw_copy.write_bytes(saved)
    assert read(report)[0]['provisional_status'] == 'pending_review'
    changed, = out.glob('results/*/*/s10/*/runs/*/*/derivatives/data.tsv')
    changed.write_text('edited')
    assert 'changed' in cli('🔴07-quality-control/code/06_00_review_cohort.py', dest, 'finalize', '--cohort-complete', '--allow-pending', success=False).stderr
    assert not (out / 'finalization.json').exists()
    changed.write_text('synthetic')
    cli('🔴07-quality-control/code/06_00_review_cohort.py', dest, 'finalize', '--cohort-complete', '--allow-pending')
    final = Path(json.loads((out / 'finalization.json').read_text())['final_qc'])
    assert read(final)[0]['source_config_id'] == cid
    assert read(final.with_name('final_included_runs.tsv')) == []


def test_pack_uses_explicit_bids_when_two_conversions_exist(tmp_path):
    import shutil
    study = tmp_path / 'revisions'
    first, second = study / STEP2_DIR, study / 'new inputs'
    make_existing_original(tmp_path, first)
    cmd = '🔴03-bids/code/02_00_prepare_bids.py'
    cli(cmd, study)
    shutil.copytree(first, second)
    epi, = second.glob('*/EPI/*.json')
    epi.write_bytes(epi.read_bytes() + b'\n')
    revised = study / 'new BIDS'
    cli(cmd, study, second, '--bids', revised)
    packed = tmp_path / 'archives'
    assert '--bids' in archive('pack', study, '--dry-run', fail=True)
    archive('pack', study, '--bids', revised, '--output', packed)
    with zipfile.ZipFile(packed / '999_S_9999.zip') as z:
        manifest = json.loads(z.read('manifest.json'))
        assert manifest['files']['original/' + epi.relative_to(second).as_posix()]['sha256'] == sha(epi)
    with zipfile.ZipFile(packed / '999_S_9999.zip') as package:
        manifest = json.loads(package.read('manifest.json'))
        assert manifest['format'] == SUBJECT_FORMAT and 'processing' in manifest
        assert not any(name.endswith('batch_metadata.json') for name in manifest['files'])
    assert sorted(path.name for path in packed.iterdir()) == ['999_S_9999.zip']
    assert '1 participants' in archive('pack', study / STEP3_DIR, '--dry-run')
    assert '1 participants' in archive('pack', study, '--bids', study / STEP3_DIR, '--dry-run')


def test_collect_disjoint_participants_without_study_names_or_sidecars(tmp_path):
    collection = tmp_path / 'backups'
    collection.mkdir()
    backups = {}
    for index in range(2):
        study = tmp_path / f'computer-{index}' / 'identical-name'
        ptid = sample(study, str(9999-index), str(200+index), str(100+index))
        archive('pack', study, '--output', collection)
        path = collection / (ptid + '.zip')
        backups[path] = sha(path)
        assert set(collection.iterdir()) == set(backups)
        assert 'already exists' in archive('pack', study, '--output', collection, fail=True)
        assert {file: sha(file) for file in backups} == backups
        study.rename(study.with_name('offline'))
    assert 'Verified 2 participants' in archive('verify', collection)
    selected = tmp_path / 'selected'
    archive('merge', next(iter(backups)), '--output', selected)
    assert [p.name for p in (selected / 'bids').glob('sub-*')] == ['sub-999S9999']
    assert not list(selected.rglob('*999S9998*'))
    archive('merge', *backups, '--output', tmp_path / 'both')
    assert len(read(tmp_path / 'both/bids_session_mapping.tsv')) == 2


def test_archive_append_without_volume_hardlinks_never_replaces_a_backup(tmp_path, monkeypatch):
    import errno
    from support.workflow import _archive_files as storage

    def no_link(*args):
        raise OSError(errno.ENOTSUP, 'Synthetic storage volume')

    monkeypatch.setattr(storage.os, 'link', no_link)
    source = put(tmp_path / 'completed.zip', 'standalone')
    target = tmp_path / 'copied.zip'
    storage.append_zip(source, target)
    assert sha(target) == sha(source)
    source.write_bytes(b'changed')
    with pytest.raises(FileExistsError):
        storage.append_zip(source, target)
    assert target.read_bytes() == b'standalone'


@pytest.mark.parametrize('kind', ['file', 'folder', 'path'])
def test_archive_refuses_a_derivative_from_another_participant(tmp_path, kind):
    study = tmp_path / 'source'
    sample(study)
    root = study / 'derivatives/fmriprep'
    folder = root / 'sub-999S9999'
    other = put(root / 'sub-999S9998/data/private.tsv', 'unrelated')
    if kind == 'file':
        (folder / 'bad.tsv').symlink_to(other)
    elif kind == 'folder':
        (folder / 'bad').symlink_to(other.parent, target_is_directory=True)
    else:
        put(folder / 'sub-999S9998/private.tsv', 'unrelated')
    assert 'participant' in archive('pack', study, '--output', tmp_path / 'backup', fail=True).lower()
    assert not (tmp_path / 'backup').exists()


@pytest.mark.parametrize('location', ['', 'sourcedata/conversion'])
def test_conversion_audit_is_scoped_to_one_ptid(tmp_path, location):
    root = tmp_path / 'private'
    rows = []
    for n, iid in [('9999', '200'), ('9998', '201')]:
        subject = '999_S_' + n
        put(root / STEP2_DIR / subject / 'EPI' / f'{subject}_EPI_2020-01-01_I{iid}.json', {})
        rows.append(dict(PTID=subject, IMAGE_ID=iid, status='converted'))
    audit = root / STEP2_DIR / location / 'conversion-audit.tsv'
    audit.parent.mkdir(parents=True, exist_ok=True)
    write(audit, rows)
    target = tmp_path / 'packed'
    archive('pack', root, '--output', target)
    for ptid, foreign in (('999_S_9999', '999_S_9998'), ('999_S_9998', '999_S_9999')):
        with zipfile.ZipFile(target / (ptid + '.zip')) as packed:
            assert ptid in packed.read('evidence/original/conversion-audit.tsv').decode()
            assert all(foreign.encode() not in packed.read(name) for name in packed.namelist())
        restored = tmp_path / ptid
        archive('merge', target / (ptid + '.zip'), '--output', restored)
        record = restored / 'archive-records' / ptid / 'source-0001/evidence/original/conversion-audit.tsv'
        assert read(record) == [row for row in rows if row['PTID'] == ptid]


def test_selected_legacy_zip_excludes_cohort_tables(tmp_path):
    study, target = tmp_path / 'legacy', tmp_path / 'archives'
    first = sample(study, legacy=True)
    for parent in ('sources', 'runs'):
        put(study / parent / 'ADNI999S9999/bids/participants.tsv',
            'participant_id\nsub-ADNI999S9999\nsub-ADNI999S9998\n')
    archive('pack', study, '--subject', first, '--output', target)
    with zipfile.ZipFile(target / (first + '.zip')) as packed:
        assert not any(name.endswith('participants.tsv') for name in packed.namelist())
        assert all(b'sub-ADNI999S9998' not in packed.read(name) for name in packed.namelist())
    archive('verify', target)


def test_pack_selected_ptids_from_one_study_then_append(tmp_path):
    study = tmp_path / 'study'
    first = sample(study, legacy=True)
    second = '999_S_9998'
    target = tmp_path / 'my-zips'
    assert 'Unknown participant' in archive('pack', study, '--subject', '999_S_0001', '--output', target, fail=True)
    assert not target.exists()
    preview = archive('pack', study, '--subject', first, '--dry-run')
    assert first in preview and second not in preview
    archive('pack', study, '--subject', first, '--output', target)
    assert [p.name for p in target.iterdir()] == [first + '.zip']
    old = sha(target / (first + '.zip'))
    assert 'already exists' in archive('pack', study, '--output', target, fail=True)
    assert not (target / (second + '.zip')).exists()
    archive('pack', study, '--subject', second, '--output', target)
    assert sha(target / (first + '.zip')) == old
    assert 'Verified 2 participants' in archive('verify', target)



def test_merge_accepts_installation_scaffold_and_rejects_selection(tmp_path):
    import shutil

    study = tmp_path / 'study'
    sample(study)
    archives = tmp_path / 'archives'
    archive('pack', study, '--output', archives)
    workspace = tmp_path / 'analysis'
    step = workspace / 'Step06_archive-merge'
    selection = workspace / 'Step01_selection'
    (selection / '1.clinical-data').mkdir(parents=True)
    (selection / '3.downloaded-dcm').mkdir()
    archive('merge', archives, '--step-dir', step)
    assert (step / 'cohort/archive-merge.json').is_file()
    assert not (workspace / 'shared-metadata').exists()
    shutil.rmtree(step)
    archive('merge', archives, '--step-dir', step)
    shutil.rmtree(step)
    (selection / '2.selected-data').mkdir()
    assert 'separate workspace' in archive('merge', archives, '--step-dir', step, fail=True)
    assert not step.exists()


def test_step3_participant_only_archives_merge_offline_and_reprocess(tmp_path, legacy_step3):
    import shutil

    studies = [tmp_path / 'study A', tmp_path / 'study B']
    participants = [('9999', '200', '100', 0), ('9998', '201', '101', 0),
                    ('9997', '202', '102', 1)]
    expected, descriptions = {}, {}
    for number, epi, t1, index in participants:
        build = tmp_path / ('build-' + number)
        study_inputs(build)
        original = build / STEP2_DIR
        make_existing_original(tmp_path / ('fixture-' + number), original)
        replacements = [('9999', number), ('200', epi), ('100', t1)]
        for path in [*build.rglob('*.csv'), *original.rglob('*.json')]:
            content = path.read_text()
            for before, after in replacements:
                content = content.replace(before, after)
            path.write_text(content)
        for path in sorted(original.rglob('*'), key=lambda p: len(p.parts), reverse=True):
            name = path.name
            for before, after in replacements:
                name = name.replace(before, after)
            if name != path.name:
                path.rename(path.with_name(name))
        cli('🔴01-selection/code/01_00_select_scans.py', build)
        cli('🔴03-bids/code/02_00_prepare_bids.py', build)
        sub = 'sub-999S' + number
        source = build / STEP3_DIR / sub
        descriptions[sub] = json.loads((source / (sub + '_mapping.json')).read_text())['dataset_description']
        if number == '9998':
            legacy_step3(source)
        destination = studies[index] / STEP3_DIR / sub
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, destination)
        expected[sub] = {p.relative_to(destination).as_posix(): sha(p)
                         for p in destination.glob('ses-*/*/*') if p.is_file()}
        build.rename(tmp_path / ('offline-build-' + number))

    packages = tmp_path / 'packages'
    first, second, third = ('999_S_' + number for number, *_ in participants)
    for study in studies:
        assert [p.name for p in study.iterdir()] == [STEP3_DIR]
        assert not (study / STEP3_DIR / 'dataset_description.json').exists()
    inputs = studies[0] / STEP3_DIR
    standalone = tmp_path / 'standalone'
    # This explicit participant backup must not inspect another folder or
    # a stale study-wide mapping layout beside it.
    invalid = put(inputs / 'sub-abandoned/sub-abandoned_mapping.json', '{')
    stale = put(inputs / 'sourcedata/sub-000S0001.json', '{')
    archive('pack', inputs / 'sub-999S9999', '--output', standalone)
    invalid.unlink()
    invalid.parent.rmdir()
    stale.unlink()
    assert [path.name for path in standalone.iterdir()] == [first + '.zip']
    assert 'Verified 1 participants' in archive('verify', standalone)
    archive('pack', inputs, '--output', tmp_path / 'mixed-sources')
    assert 'Verified 2 participants' in archive('verify', tmp_path / 'mixed-sources')
    archive('pack', studies[0], '--subject', first, '--output', packages)
    assert sorted(p.name for p in packages.iterdir()) == [first + '.zip']
    archive('pack', studies[0], '--subject', second, '--output', packages)
    archive('pack', studies[1], '--output', packages)
    assert 'Verified 3 participants' in archive('verify', packages)
    zips = [packages / (ptid + '.zip') for ptid in (first, second, third)]
    for path in zips:
        with zipfile.ZipFile(path) as package:
            manifest = json.loads(package.read('manifest.json'))
            assert 'bids/dataset_description.json' not in manifest['files']
            assert not any(name.endswith('dataset_description.json') for name in package.namelist())
            sub = manifest['bids_subject']
            legacy = sub == 'sub-999S9998'
            assert ('evidence/Step03/subject.json' in manifest['files']) == legacy
            name = 'evidence/Step03/subject.json' if legacy else f'bids/{sub}/{sub}_mapping.json'
            entry = manifest['files'][name]
            snapshot = json.loads(package.read(entry['member']))
            assert snapshot['dataset_description'] == descriptions[manifest['bids_subject']]
            for record in manifest['files'].values():
                assert sha256(package.read(record['member'])).hexdigest() == record['sha256']
    for index, study in enumerate(studies):
        study.rename(tmp_path / ('offline-study-' + str(index)))

    for reprocess in (False, True):
        output = tmp_path / ('reprocess' if reprocess else 'cohort')
        options = ['--reprocess'] if reprocess else []
        archive('merge', *zips, *options, '--output', output)
        bids = output / 'bids'
        description = json.loads((bids / 'dataset_description.json').read_text())
        assert description['Name']
        assert description['BIDSVersion'] == '1.10.0'
        assert description['DatasetType'] == 'raw'
        assert set(description) <= {'Name', 'BIDSVersion', 'DatasetType', 'GeneratedBy', 'ADNIVerificationSHA256'}
        verification = bids / 'adni_verification.json'
        assert description['ADNIVerificationSHA256'] == sha(verification)
        assert not (bids / 'participants.tsv').exists()
        assert not (bids / 'task-rest_bold.json').exists()
        for sub, files in expected.items():
            assert not (bids / sub / 'subject.json').exists()
            snapshot = json.loads((bids / sub / (sub + '_mapping.json')).read_text())
            assert snapshot['dataset_description'] == descriptions[sub]
            assert json.loads(verification.read_text())['mappings'][sub] == sha(bids / sub / (sub + '_mapping.json'))
            for rel, digest in files.items():
                assert sha(bids / sub / rel) == digest
        if not reprocess:
            receipt = json.loads((output / 'archive-merge.json').read_text())
            assert receipt['files']['bids/dataset_description.json'] == sha(bids / 'dataset_description.json')
        repacked = tmp_path / ('repacked-' + output.name)
        archive('pack', output, '--output', repacked)
        assert 'Verified 3 participants' in archive('verify', repacked)
        for path in repacked.glob('*.zip'):
            with zipfile.ZipFile(path) as package:
                assert 'bids/dataset_description.json' not in json.loads(package.read('manifest.json'))['files']


def test_step3_legacy_mapping_alone_is_an_independent_backup(tmp_path, legacy_step3):
    study = tmp_path / 'study'
    make_existing_original(tmp_path, study / STEP2_DIR)
    cli('🔴03-bids/code/02_00_prepare_bids.py', study)
    bids = study / STEP3_DIR
    subject = bids / 'sub-999S9999'
    legacy_step3(subject, separate=False)
    (bids / 'dataset_description.json').write_text('invalid shared file')
    (study / STEP2_DIR).rename(tmp_path / 'offline')
    packages = tmp_path / 'packages'
    archive('pack', study, '--output', packages)
    path = packages / '999_S_9999.zip'
    archive('verify', path)
    with zipfile.ZipFile(path) as package:
        manifest = json.loads(package.read('manifest.json'))
        assert manifest['bids_only'] and 'step4a' not in manifest
        assert 'bids/dataset_description.json' not in manifest['files']
    archive('merge', path, '--output', tmp_path / 'restored')
    assert (tmp_path / 'restored/bids/dataset_description.json').is_file()
    assert 'Missing Step 4A evidence' in archive('merge', path, '--reprocess', '--output', tmp_path / 'bad', fail=True)
    scan, = subject.glob('ses-*/func/*.nii.gz')
    scan.write_bytes(b'changed')
    archive('pack', subject, '--output', tmp_path / 'damaged', fail=True)
    assert not (tmp_path / 'damaged').exists()


def test_mixed_v2_and_v3_restore_a_new_description(tmp_path):
    old = tmp_path / 'old'
    person = sample(old)
    sub = 'sub-999S9999'
    archive('pack', old, '--output', tmp_path / 'new')
    packages = tmp_path / 'mixed'
    packages.mkdir()
    with zipfile.ZipFile(tmp_path / 'new' / (person + '.zip')) as package:
        manifest = json.loads(package.read('manifest.json'))
        bundle = Bundle(person)
        entries = manifest.pop('files')
        bundle.meta = dict(manifest, format='adni-rsfmri-subject-v2')
        for name, entry in entries.items():
            path = tmp_path / 'payload' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(package.read(entry['member']))
            bundle.add(name, path)
    missing = tmp_path / 'missing'
    missing.mkdir()
    bundle.write(missing)
    assert 'Incomplete BIDS subject' in archive('verify', missing, fail=True)
    description = put(old / 'bids/dataset_description.json', dict(
        Name='Old study', BIDSVersion='1.10.0', DatasetLinks={'old': '/not/portable'}, Authors=['Source only']))
    bundle.add('bids/dataset_description.json', description)
    bundle.write(packages)
    second = tmp_path / 'second'
    sample(second, '9998', '201', '101')
    archive('pack', second, '--output', packages)
    assert 'Verified 2 participants' in archive('verify', packages)
    restored = tmp_path / 'restored'
    archive('merge', packages, '--output', restored)
    info = json.loads((restored / 'bids/dataset_description.json').read_text())
    assert info['Name'] == 'Merged ADNI study' and info['DatasetType'] == 'raw'
    assert 'DatasetLinks' not in info and 'Authors' not in info
    assert (restored / 'bids' / sub).is_dir()
    source = restored / 'archive-records' / person / 'source-0001/bids/dataset_description.json'
    assert source.read_bytes() == description.read_bytes()


def test_repack_combined_visits_from_one_folder_without_any_shared_files(tmp_path):
    from test_longitudinal_merge import package
    from support.pipeline._participant_metadata import subject_evidence, verification_record
    process = import_module('🔴06-archive-merge.code.internal._06_02_merge').process
    pack = import_module('🔴06-archive-merge.code.internal._06_01_pack').pack

    visits = [package(tmp_path / name, epi=iid, portable=True) for name, iid in [('a', '200'), ('b', '201')]]
    merged = tmp_path / 'merged'
    process(visits, merged, reprocess=True)
    original = verification_record(merged / 'bids')
    isolated = tmp_path / 'isolated'
    isolated.mkdir()
    subject = (merged / 'bids/sub-999S9999').rename(isolated / 'sub-999S9999')
    assert subject_evidence(isolated)['sources'] == original['sources']
    packages = tmp_path / 'packages'
    pack(subject, packages)
    path = packages / '999_S_9999.zip'
    process([path])
    restored = tmp_path / 'restored'
    process([path], restored, reprocess=True)
    evidence = verification_record(restored / 'bids')
    assert evidence['sources'] == original['sources']
    assert evidence['ages'] == original['ages'] and evidence['quality'] == original['quality']
