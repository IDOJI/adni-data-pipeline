"""Streaming, content-checked ZIP64 storage for private study files."""
from contextlib import contextmanager
from hashlib import sha256
import errno
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tempfile
import unicodedata
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

FORMAT = 'adni-rsfmri-archive-v1'
SUBJECT_FORMAT = 'adni-rsfmri-subject-v3'
SUBJECT_FORMATS = ('adni-rsfmri-subject-v2', SUBJECT_FORMAT)
INDEX = 'archive-index.json'
SHARED = 'cohort_metadata'
PTID = re.compile(r'\d{3}_S_\d{4,}')
ROOT = Path(__file__).resolve().parents[3]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encoded(data):
    return (json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode()


def checked(name):
    path = PurePosixPath(name)
    require(name and not path.is_absolute() and str(path) == name and path.parts
            and '..' not in path.parts and not re.search(r'[:\\\x00-\x1f]', name), f'Unsafe archive path: {name!r}')
    return name


def key(name):
    return unicodedata.normalize('NFC', checked(name)).casefold()


def distinct(names):
    lookup = set()
    for name in names:
        normalized = key(name)
        require(normalized not in lookup, f'Duplicate archive path: {name}')
        lookup.add(normalized)


def append_zip(source, target):
    """Protect existing names even on destinations that lack hard link support."""
    try:
        os.link(source, target)
    except OSError as exc:
        if exc.errno not in (errno.EXDEV, errno.EPERM, errno.EACCES, errno.ENOTSUP, errno.EMLINK, errno.ENOSYS):
            raise
        with source.open('rb') as src, target.open('xb') as out:
            identity = os.fstat(out.fileno())
            try:
                expected = stream(src, out)
                out.flush()
                require(digest(target) == expected, f'ZIP changed during transfer: {target}')
            except BaseException:
                if target.exists() and os.path.samestat(identity, target.lstat()):
                    target.unlink()
                raise


@contextmanager
def destination(path, sources, *, participants=()):
    path = path.expanduser().absolute()
    require(not path.is_symlink(), 'Choose a new output directory.')
    path = path.resolve()
    append = bool(participants) and path.is_dir()
    require(not path.is_relative_to(ROOT) and (append or not path.exists()),
            'Use a new output folder outside the repository.')
    for root in sources:
        require(not path.is_relative_to(root.resolve()), 'The output must be outside the input.')
    if append:
        for entry in path.iterdir():
            if entry.name == '.DS_Store' or entry.name.startswith('._'):
                continue
            require(entry.is_file() and not entry.is_symlink() and entry.suffix == '.zip'
                    and PTID.fullmatch(entry.stem), 'Use a new output folder or a participant ZIP directory.')
            require(entry.stem not in participants, f'{entry.name} already exists. Use a new output folder.')
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent, prefix='.archive-') as temp:
        stage = Path(temp) / 'new'
        stage.mkdir(mode=0o700)
        yield stage
        if append:
            # The staging directory contains only verified, complete ZIPs.
            require(path.resolve() == path and path.is_dir(), 'Archive directory changed during publication.')
            for subject in sorted(participants):
                name = subject + '.zip'
                append_zip(stage / name, path / name)
        else:
            require(not path.exists() and not path.is_symlink(), 'Output appeared during publication.')
            stage.rename(path)


def stream(source, target=None, *, progress=None):
    digest = sha256()
    while block := source.read(1024 * 1024):
        digest.update(block)
        if target is not None:
            target.write(block)
        if progress:
            progress.advance(len(block))
    return digest.hexdigest()


def digest(path, *, progress=None):
    with path.open('rb') as source:
        return stream(source, progress=progress)


def fingerprint(path):
    status = path.stat()
    return status.st_dev, status.st_ino, status.st_size, status.st_mtime_ns


class Bundle:
    def __init__(self, subject, **metadata):
        self.meta = dict(format=FORMAT, subject=subject, **metadata)
        self.files = {}
        self.expected = {}

    def add(self, name, path):
        name = checked(str(name))
        require(path.is_file(), f'Invalid file: {path}')
        if name in self.files:
            other = self.files[name][0]
            require(other == path or digest(other) == digest(path), f'Conflicting files: {name}')
            return
        self.files[name] = path, fingerprint(path)

    def write(self, directory, *, progress=None):
        name = self.meta['subject'] + '.zip'
        target = directory / name
        distinct([*self.files, 'manifest.json'])
        require(self.expected.keys() <= self.files.keys(), 'Missing bound BIDS input.')
        files, hashes, seen = {}, {}, {}
        with ZipFile(target, 'x', allowZip64=True, compression=ZIP_DEFLATED, compresslevel=3) as z:
            for index, (rel, (path, identity)) in enumerate(sorted(self.files.items()), 1):
                require(fingerprint(path) == identity, f'File changed before packing: {path}')
                if identity not in hashes:
                    if progress:
                        progress.file('Hashing input', path, index, len(self.files), identity[2])
                    hashes[identity] = digest(path, progress=progress)
                h = hashes[identity]
                require(h == self.expected.get(rel, h), f'Bound BIDS input changed: {rel}')
                if h not in seen:
                    method = ZIP_STORED if path.suffix.lower() in ('.gz', '.zip', '.png', '.xlsx') else ZIP_DEFLATED
                    item = ZipInfo(rel)
                    item.compress_type = method
                    if progress:
                        progress.file('Writing ZIP member', path, index, len(self.files), identity[2])
                    with path.open('rb') as src, z.open(item, 'w', force_zip64=True) as output:
                        require(stream(src, output, progress=progress) == h, f'File changed while packing: {path}')
                    seen[h] = rel
                files[rel] = dict(sha256=h, size=identity[2], member=seen[h])
            if progress:
                progress.stage(f'Writing manifest · {len(files):,} paths · {len(seen):,} unique files')
            raw = encoded(dict(self.meta, files=files))
            z.writestr('manifest.json', raw)
            z.comment = sha256(raw).hexdigest().encode()
        if progress:
            progress.stage('Computing ZIP checksum')
            progress.file('SHA-256', name, 1, 1, target.stat().st_size)
        return name, dict(sha256=digest(target, progress=progress), files=len(files), unique_files=len(seen))

    def stable(self):
        for path, identity in self.files.values():
            require(fingerprint(path) == identity, f'Source changed during pack: {path}')


def unpack(path, install=None, *, progress=None, restoring=False):
    """Read each stored member exactly once. Never ask ZIP to choose a destination."""
    before = fingerprint(path)
    with ZipFile(path) as z:
        distinct(i.filename for i in z.infolist())
        for info in z.infolist():
            mode = stat.S_IFMT(info.external_attr >> 16)
            require(mode in (0, stat.S_IFREG) and not info.is_dir() and info.orig_filename == info.filename
                    and not info.flag_bits & 1, 'Unsupported ZIP entry.')
        require(z.getinfo('manifest.json').file_size <= 256 * 1024 * 1024, 'Manifest exceeds size limit.')
        raw = z.read('manifest.json')
        require(sha256(raw).hexdigest().encode() == z.comment, 'Manifest checksum mismatch.')
        manifest = json.loads(raw)
        require(raw == encoded(manifest) and manifest['format'] in (FORMAT, *SUBJECT_FORMATS), 'Unsupported archive format.')
        subject = manifest['subject']
        require(((subject == SHARED and manifest['format'] == FORMAT) or PTID.fullmatch(subject))
                and path.name == subject + '.zip',
                'Archive name and subject disagree.')
        files = manifest['files']
        distinct([*files, 'manifest.json'])
        members = {}
        for name, record in files.items():
            member = checked(record['member'])
            require(member in files and files[member] == record and record['size'] == z.getinfo(member).file_size,
                    f'Missing or conflicting manifest record: {name}')
            members.setdefault(member, []).append(name)
        require(set(z.namelist()) == {*members, 'manifest.json'}, 'Unexpected or missing ZIP members.')
        if progress:
            action = 'Checking and restoring' if restoring else 'Checking'
            progress.stage(f'{action} {len(members):,} ZIP members · SHA-256')
        for index, (member, paths) in enumerate(members.items(), 1):
            if progress:
                progress.file('Reading member', member, index, len(members), files[member]['size'])
            expected = files[member]['sha256']
            with z.open(member) as src:
                if install:
                    actual = install(manifest, paths, expected, src)
                else:
                    actual = stream(src, progress=progress)
            require(actual == expected, f'Checksum failed: {member}')
    require(before == fingerprint(path), f'Archive changed during verification: {path}')
    return manifest


def archives(source):
    if source.is_file():
        require(source.suffix == '.zip', 'Supply an archive directory or a participant ZIP.')
        return [source]
    if not (source / INDEX).exists():
        files = sorted(p for p in source.glob('*.zip') if not p.name.startswith('._'))
        require(files and all(PTID.fullmatch(p.stem) and p.is_file() and not p.is_symlink() for p in files),
                'Missing participant ZIPs or incomplete legacy archive set.')
        return files
    index = json.loads((source / INDEX).read_text())
    files = index['archives']
    require(index['format'] == FORMAT and SHARED + '.zip' in files and len(files) > 1,
            'Missing participant or shared package.')
    require(set(files) == {p.name for p in source.glob('*.zip') if not p.name.startswith('._')},
            'Missing or extra ZIPs compared with the archive index.')
    for name, row in files.items():
        path = source / checked(name)
        require(not path.is_symlink() and path.is_file() and digest(path) == row['sha256'],
                f'Archive checksum mismatch: {name}')
    require(digest(source / 'processing_master.xlsx') == index['workbook_sha256'], 'Workbook checksum mismatch.')
    if 'batch_sha256' in index:
        batch = source / 'batch_metadata.json'
        require(batch.is_file() and not batch.is_symlink() and digest(batch) == index['batch_sha256'],
                'Batch metadata checksum mismatch.')
    return [source / name for name in sorted(files)]
