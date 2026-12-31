"""Check portable participant mappings against the actual archive inventory."""
from datetime import date
from pathlib import Path

from support.pipeline._participant_metadata import validate_participant
from support.workflow._archive_files import SUBJECT_FORMATS, require


def validate_archive_participant(data, participant, batch, hashes):
    """Use the same identity and file checks at pack time and after ZIP verification."""
    validate_participant(participant)
    subject, sub = data['subject'], data['bids_subject']
    require((participant['SubjectID'], participant['BIDSSubjectID']) == (subject, sub),
            'Participant mapping differs from the archive identity.')
    if data['format'] not in SUBJECT_FORMATS:
        require(isinstance(batch, dict) and batch.get('BatchID'), 'Missing archive BatchID.')
    sessions = {s['SessionID']: s for s in participant['Sessions']}
    pairs = {r['bids_session_id']: r for r in data['pairs']}
    require(len(pairs) == len(data['pairs']) and pairs.keys() == sessions.keys(),
            'Participant mapping and archived sessions disagree.')
    if data.get('bids_only'):
        require(not any(name.startswith('original/') for name in hashes), 'Unexpected original in BIDS-only archive.')
    expected_bids = set()
    for ses, session in sessions.items():
        row = pairs[ses]
        if data['format'] not in SUBJECT_FORMATS:
            require(session['BatchID'] == batch['BatchID'], f'BatchID mismatch: {ses}')
        require((row['subject_id'], row['bids_subject_id']) == (subject, sub), 'Mapping participant conflict.')
        for role, field in [('FMRI', 'epi'), ('T1', 't1')]:
            scan = session[role]
            require(row[field + '_image_id'] == 'I' + scan['ImageID']
                    and row[field + '_date'] == scan['StudyDate'], f'Image ID or acquisition date conflict: {ses}')
            original = 'original/' + scan['OriginalStem']
            bids = 'bids/' + scan['BIDSStem']
            for stem, sidecar in [(original, 'OriginalJSONSHA256'), (bids, 'BIDSJSONSHA256')]:
                if stem == original and data.get('bids_only'):
                    continue
                for ext, field_name in [('.nii.gz', 'NiftiSHA256'), ('.json', sidecar)]:
                    name = stem + ext
                    require(hashes.get(name) == scan[field_name], f'Missing or conflicting image hash: {name}')
            expected_bids.update((bids + '.nii.gz', bids + '.json'))
        interval = date.fromisoformat(row['t1_date']) - date.fromisoformat(row['epi_date'])
        require(row.get('interval_days', '') in ('', str(interval.days)), f'Acquisition interval conflict: {ses}')
    actual_bids = {name for name in hashes if name.startswith(f'bids/{sub}/')
                   and name != f'bids/{sub}/{sub}_mapping.json' and name.endswith(('.nii.gz', '.nii', '.json'))}
    require(actual_bids == expected_bids, 'Unexpected BIDS images or sidecars in participant ZIP.')
    for name in hashes:
        parts = Path(name).parts
        if parts[:3] == ('03-imaging', 'results', subject):
            require(len(parts) >= 5 and 'ses-' + parts[3] in sessions, 'Unmapped imaging result.')
    reviews = set()
    for record in data.get('review', []):
        ses = 'ses-' + record['pair']
        require(ses in sessions and ses not in reviews, 'Unmapped or duplicate review session.')
        reviews.add(ses)
        session = sessions[ses]
        require((record['epi'], record['t1']) == (session['FMRI']['ImageID'], session['T1']['ImageID']),
                'Review Image ID conflict.')
        names = {f"bids/{session[role]['BIDSStem']}{ext}" for role in ('FMRI', 'T1') for ext in ('.nii.gz', '.json')}
        require(record['raw'] == {name: hashes[name] for name in names}, 'Review input hash conflict.')


def validate_sidecars(participant, metadata):
    """A valid checksum alone cannot establish the identity stated by a sidecar."""
    for session in participant['Sessions']:
        for role, other in [('FMRI', 'T1'), ('T1', 'FMRI')]:
            scan = session[role]
            name = 'bids/' + scan['BIDSStem'] + '.json'
            sidecar = metadata[name]
            require(isinstance(sidecar, dict) and sidecar.get('ADNISubjectID') == participant['SubjectID']
                    and sidecar.get('ImageID') == scan['ImageID'] and sidecar.get('StudyDate') == scan['StudyDate']
                    and sidecar.get(f'Matched{other}ImageID') == session[other]['ImageID']
                    and f'Matched{role}ImageID' not in sidecar
                    and (role != 'FMRI' or sidecar.get('TaskName') == 'rest'), f'BIDS sidecar identity conflict: {name}')
        epi, t1 = session['FMRI'], session['T1']
        name = f"03-imaging/images/I{epi['ImageID']}.json"
        if name in metadata:
            from support.pipeline._preprocessing_inputs import recorded_value
            record = metadata[name]
            bold = metadata['bids/' + epi['BIDSStem'] + '.json']
            require(isinstance(record, dict) and record.get('ptid') == participant['SubjectID']
                    and record.get('batch_id') == session['BatchID']
                    and record.get('session') == session['SessionID'][4:]
                    and record.get('epi_image_id') == epi['ImageID'] and record.get('t1_image_id') == t1['ImageID']
                    and record.get('date') == epi['StudyDate'] and record.get('t1_date') == t1['StudyDate']
                    and record.get('bold_json_sha256') == epi['BIDSJSONSHA256']
                    and record.get('slice_timing') == recorded_value(bold.get('SliceTiming'))
                    and record.get('phase_encoding_direction') == recorded_value(bold.get('PhaseEncodingDirection')),
                    f'Step 4B image record differs from the BIDS session: {name}')
            require(record.get('epi_correction') in ('on', 'off'), f'Invalid EPI correction setting: {name}')
            timing = record.get('slice_timing_correction', 'on')
            require(timing in ('on', 'off'), f'Invalid slice timing correction setting: {name}')
            if record.get('decision') == 'skipped':
                require(record.get('sdc') is None and record.get('reason'), f'Invalid skip record: {name}')
            else:
                correction = record['epi_correction'] == 'on' and bold.get('PhaseEncodingDirection')
                require(record.get('decision') == 'preprocess' and (timing == 'off' or bold.get('SliceTiming'))
                        and record.get('sdc') == ('syn' if correction else 'none'),
                        f'Step 4B correction decision differs from the BOLD metadata: {name}')
