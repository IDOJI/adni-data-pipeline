"""Create private blinded registration panels and score repeated within-rater reviews."""
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
import secrets
import shutil

import nibabel as nib
from nibabel.processing import resample_from_to
import numpy as np

from support.start._step_paths import derivative_root, processing_path, processing_subject, processing_subjects
from support.pipeline._shared import read, sha, snapshot, write


ARMS = ('reference', 'alternative')
SPACES = ('MNI152NLin6Asym_res-2', 'MNI152NLin2009cAsym')
KEY = ('ptid', 'arm', 'epi_image_id', 't1_image_id', 'space', 'status', 'blind_id', 'round', 'panel_sha256')
RATINGS = ('blind_id', 'round', 'reviewer', 'review_date', 'decision', 'reason')
DECISIONS = ('pass', 'fail', 'uncertain')


def _shared_anatomy(study, root, sub, ses, suffix, inputs):
    """Accept a subject-level T1w only when its hash belongs to this exact pair."""
    handoff = processing_path(study, 'Step04B') / 'preprocessed-pairs.json'
    candidates = [p for p in (root / sub / 'anat').glob('*.nii.gz')
                  if re.fullmatch(sub + suffix + r'\.nii\.gz', p.name)]
    if not candidates or not handoff.is_file():
        return []
    inputs.setdefault(str(handoff.resolve()), sha(handoff))
    cases = [c for c in json.loads(handoff.read_text())['acquisitions']
             if c['status'] == 'published' and 'sub-' + c['subject'] == sub and 'ses-' + c['session'] == ses
             and f"ses-EPII{c['epi_image_id']}T1I{c['t1_image_id']}" == ses]
    if len(cases) != 1:
        return []
    expected = cases[0]['artifacts_sha256']
    return [p for p in candidates if expected.get('fmriprep/' + p.relative_to(root).as_posix()) == sha(p)]


def _images(study, row, arm, inputs):
    """Match only images from the exact planned session and the Step 4B publication."""
    if processing_subjects(study, 'Step04B'):
        with processing_subject(row['ptid']):
            return _participant_images(study, row, arm, inputs)
    return _participant_images(study, row, arm, inputs)


def _participant_images(study, row, arm, inputs):
    sub = 'sub-' + row['ptid'].replace('_', '')
    ses = 'ses-EPII' + row['epi_image_id'] + 'T1I' + row[arm]
    folder = processing_path(study, 'Step04B')
    root = derivative_root(folder) / 'fmriprep'
    receipt = folder / 'fmriprep-publication.json'
    if not receipt.is_file():
        return {}, 'missing_publication'
    inputs.setdefault(str(receipt.resolve()), sha(receipt))
    publication = json.loads(receipt.read_text())
    if publication.get('schema') != 1 or Path(publication['root']) != root.resolve():
        raise ValueError('Unexpected Step 4B publication root or version.')
    folder = root / sub / ses
    prefix = sub + '_' + ses
    choices = {}
    for space in SPACES:
        template = space if space == SPACES[0] else space + r'(?:_res-[a-zA-Z0-9]+)?'
        paths = []
        anatomical = r'MNI152NLin6Asym(?:_res-2)?' if space == SPACES[0] else template
        for modality, suffix in [('anat', r'_space-' + anatomical + '_desc-preproc_T1w'),
                                 ('func', r'_task-rest(?:_(?:acq|dir|run|echo|rec)-[a-zA-Z0-9]+)*_space-'
                                  + template + '_boldref')]:
            matches = [p for p in (folder / modality).glob('*.nii.gz')
                       if re.fullmatch(prefix + suffix + r'\.nii\.gz', p.name)]
            if not matches and modality == 'anat':
                matches = _shared_anatomy(study, root, sub, ses, suffix, inputs)
            if len(matches) > 1:
                raise ValueError('Ambiguous session-specific T1w or BOLD reference.')
            if not matches:
                break
            path = matches[0]
            digest = sha(path)
            if (path.resolve() != path or publication['files_sha256'].get(path.relative_to(root).as_posix()) != digest):
                raise ValueError('A review image differs from its Step 4B publication.')
            inputs[str(path)] = digest
            paths.append(path)
        if len(paths) == 2:
            choices[space] = paths
    return choices, 'missing_matched_images'


def _panel(paths, output):
    """Display anatomical contours over the functional reference in physical coordinates."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    anatomy, bold = [nib.as_closest_canonical(nib.load(path)) for path in paths]
    for image in (anatomy, bold):
        if (image.ndim != 3 or min(image.shape) < 4 or not np.isfinite(image.affine).all()
                or not np.isfinite(image.get_fdata(dtype=np.float32)).all()):
            raise ValueError('A registration panel requires two finite 3D images.')
    if anatomy.shape != bold.shape or not np.allclose(anatomy.affine, bold.affine, rtol=0, atol=1e-5):
        # Reslice the display only. Never estimate a new registration to improve the overlay.
        anatomy = resample_from_to(anatomy, bold, order=1)
    layers = []
    for image in (anatomy, bold):
        values = image.get_fdata(dtype=np.float32)
        if not np.any(values > 0) or np.ptp(values) == 0:
            raise ValueError('No usable image contrast for the registration panel.')
        layers.append(np.clip(values / np.percentile(values[values > 0], 99), 0, 1))
    t1, epi = layers
    fig = Figure(figsize=(12, 9.2), dpi=140, facecolor='#0b1220')
    FigureCanvasAgg(fig)
    fig.text(.02, .963, 'Registration review', color='white', size=15)
    fig.text(.98, .963, 'T1w contours on BOLD reference', color='#4ce7dd', ha='right', size=11)
    grid = fig.subplots(3, 4)
    fig.subplots_adjust(left=.065, bottom=.02, right=.99, top=.94, wspace=.025, hspace=.035)
    zooms = bold.header.get_zooms()
    for axes, axis, title in zip(grid, (2, 1, 0), ('Axial', 'Coronal', 'Sagittal')):
        keep = [i for i in range(3) if i != axis]
        for ax, f in zip(axes, (.32, .44, .56, .68)):
            index = round((epi.shape[axis] - 1) * f)
            ax.imshow(epi.take(index, axis=axis).T, origin='lower', cmap='gray', vmin=0, vmax=1,
                      aspect=zooms[keep[1]] / zooms[keep[0]], interpolation='nearest')
            ax.contour(t1.take(index, axis=axis).T, levels=[.35, .65], colors=['#4ce7dd', '#fbc55e'],
                       linewidths=.45, alpha=.8)
            ax.set_axis_off()
        axes[0].text(-.08, .5, title, color='white', size=11, rotation=90,
                     va='center', ha='right', transform=axes[0].transAxes)
    fig.savefig(output, format='png')
    fig.clear()


def prepare(args, out: Path, inputs: dict, plan: list[dict]):
    """Issue opaque IDs. Only the coordinator may inspect the key or source receipts."""
    root = Path(args.plan).resolve()
    panels = out / 'panels'
    panels.mkdir(mode=0o700)
    key, available = [], []
    people = set()
    for row in plan:
        if (row['ptid'] in people or not re.fullmatch(r'\d{3}_S_\d{4,}', row['ptid'])
                or not all(re.fullmatch(r'\d+', row[k]) for k in ('epi_image_id', *ARMS))
                or row['reference'] == row['alternative']):
            raise ValueError('Invalid or repeated paired review identity.')
        people.add(row['ptid'])
        choices = {arm: _images(root / arm, row, arm, inputs) for arm in ARMS}
        common = next((space for space in SPACES if all(space in choices[a][0] for a in ARMS)), None)
        for arm, (matches, missing) in choices.items():
            entry = dict(ptid=row['ptid'], arm=arm, epi_image_id=row['epi_image_id'], t1_image_id=row[arm])
            if not matches:
                key.append(dict(entry, status=missing))
                continue
            space = common or next(iter(matches))
            blind_id = secrets.token_hex(12)
            path = panels / (blind_id + '.png')
            _panel(matches[space], path)
            available.append(dict(entry, space=space, status='rendered', blind_id=blind_id,
                                  round='1', panel_sha256=sha(path)))
    rng = secrets.SystemRandom()
    rng.shuffle(available)
    repeats = rng.sample(available, (len(available) + 4) // 5)
    key.extend(available)
    for first in repeats:
        blind_id = secrets.token_hex(12)
        shutil.copyfile(panels / (first['blind_id'] + '.png'), panels / (blind_id + '.png'))
        key.append(dict(first, blind_id=blind_id, round='2'))
    write(out / 'key.tsv', key, KEY)
    write(out / 'ratings.tsv', [dict(blind_id=r['blind_id'], round=r['round']) for r in key if r.get('blind_id')], RATINGS)
    return dict(planned_arms=2*len(plan), rendered=len(available), unverified=2*len(plan)-len(available),
                repeats=len(repeats), minimum_repeat_days=14, panel_status=dict(Counter(
                    item['status'] for item in key if item.get('round') != '2')))


def load_reviews(directory: Path, ratings: Path, inputs: dict):
    """Link a separately completed blind worksheet to packets after receipt validation."""
    key_path = directory / 'key.tsv'
    inputs.update(snapshot([key_path, ratings]))
    key = read(key_path, KEY)
    roster = {r['blind_id']: r for r in key if r['blind_id']}
    if len(roster) != sum(bool(r['blind_id']) for r in key):
        raise ValueError('Duplicate blind ID in the packet key.')
    scored = {}
    for row in read(ratings, RATINGS):
        blind_id = row['blind_id']
        if (set(row) != set(RATINGS) or blind_id not in roster or blind_id in scored
                or row['round'] != roster[blind_id]['round']):
            raise ValueError('Use only the supplied blind IDs, rounds and columns, once per panel.')
        if (not row['reviewer'].strip() or row['decision'] not in DECISIONS
                or (row['decision'] != 'pass' and not row['reason'].strip())):
            raise ValueError('Specify the reviewer, decision and reason for failed or uncertain panels.')
        scored[blind_id] = (row['reviewer'].strip(), date.fromisoformat(row['review_date']), row['decision'])
    if scored.keys() != roster.keys():
        raise ValueError('The ratings must cover every blinded panel.')
    if len({reviewer for reviewer, _, _ in scored.values()}) > 1:
        raise ValueError('Use the same reviewer for this single-reviewer pilot.')
    results, first, repeats = {}, {}, []
    for item in key:
        pair = (item['ptid'], item['arm'])
        blind_id = item['blind_id']
        if not blind_id:
            results[pair] = 'unverified'
            continue
        if not re.fullmatch(r'[0-9a-f]{24}', blind_id):
            raise ValueError('Invalid panel ID.')
        path = directory / 'panels' / (blind_id + '.png')
        if path.is_symlink() or sha(path) != item['panel_sha256']:
            raise ValueError('Blinded panel changed after preparation.')
        inputs[str(path.resolve())] = item['panel_sha256']
        if item['round'] == '1':
            first[pair] = scored[blind_id]
            results[pair] = scored[blind_id][2]
        elif item['round'] == '2':
            reviewer, day, decision = first[pair]
            second, later, repeat = scored[blind_id]
            if reviewer != second or (later - day).days < 14:
                raise ValueError('Repeat ratings require the same reviewer at least 14 days later.')
            repeats.append((decision, repeat))
        else:
            raise ValueError('Invalid review round.')
    n = len(repeats)
    agree = sum(a == b for a, b in repeats)
    left, right = Counter(a for a, _ in repeats), Counter(b for _, b in repeats)
    expected = sum(left[k] * right[k] for k in DECISIONS)
    return results, dict(rated=len(first), unverified=len(results)-len(first), repeats=n, agreements=agree,
                         agreement=agree/n if n else None,
                         kappa=(n*agree-expected)/(n*n-expected) if n*n != expected else None)
