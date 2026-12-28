"""Guard a unified owned pipeline with preserved provenance and optional pins."""
import configparser
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT.parent
STAGES = {
    '01-selection': '01_00_select_scans.py', '02-dicom-to-nifti': '02_00_convert_dicom.py',
    '03-bids': '02_00_prepare_bids.py',
    '04-preprocessing': '03_00_preprocess.py', '05-postprocessing': '04_00_postprocess.py',
    '06-export': '05_00_export.py', '07-quality-control': '06_00_review_cohort.py',
    '08-harmonization': '07_00_harmonize.py',
}


def tracked_paths(root):
    names = subprocess.check_output(['git', '-C', str(root), 'ls-files', '-z', '--', '.'], text=True)
    return {root / name for name in names.split('\0') if name}


def local_links(markdown):
    for target in re.findall(r'\]\(([^)]+)\)', markdown.read_text()):
        relative = target.partition('#')[0].strip('<>')
        if relative and '://' not in relative and not relative.startswith('mailto:'):
            # GitHub links resolve lexically, independently of local setup aliases.
            yield Path(os.path.normpath(markdown.parent / relative))


def test_reader_links_reach_the_target_section():
    """Catch dropped anchors even when the referenced Markdown file still exists."""
    files = {REPO / 'README.md', REPO / 'CHANGELOG.md', REPO / 'SNP/README.md',
             REPO / 'SNP/07_toy/README.md', REPO / 'SNP/06_docs/installation.md'}
    files.update(p for p in tracked_paths(ROOT) if p.suffix == '.md')
    for source in files:
        for link in re.findall(r'\]\(([^)]+)\)', source.read_text()):
            path, _, fragment = link.strip('<>').partition('#')
            if not fragment or '://' in path or (path and not path.endswith('.md')):
                continue
            target = source.parent / path if path else source
            document = target.read_text()
            if fragment in re.findall(r'<a (?:id|name)="([^"]+)"', document):
                continue
            headings = re.findall(r'^#+ (.+)', document, re.MULTILINE)
            slugs = {re.sub(r'[^\w -]', '', title.lower()).replace(' ', '-') for title in headings}
            assert fragment in slugs, (source, link)


def test_starting_points_and_study_commands():
    readme = (REPO / 'README.md').read_text()
    assert re.findall(r'^## 🟩 (.+)', readme, re.MULTILINE) == [
        'Overview', 'Pipeline at a Glance', 'Quick Start', 'Choose Your Starting Point',
        'Run the Pipeline', 'Example Outputs', 'Validation and Benchmarks', 'Methods and Citation']
    assert '00_24_run_pairing_example.py' in readme
    assert 'SNP/07_toy/README.md' in readme
    assert 'RS-fMRI/support/docs/00_19_pairing_study.md' in readme
    assert '](CITATION.cff)' in readme and '](RS-fMRI/support/pipeline/CITATION.cff)' in readme
    assert yaml.safe_load((REPO / 'CITATION.cff').read_text())['title'] == 'ADNI Data Pipeline'
    diagram = REPO / '.github/diagrams/00_pipeline_glance.mmd'
    assert diagram.is_file() and diagram.with_suffix('.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
    for stage in STAGES:
        page = (ROOT / stage / 'README.md').read_text()
        expected_headings = [
            'Purpose', 'Required inputs', 'Run', 'Expected outputs', 'Verify', 'Next step']
        assert re.findall(r'^## 🟩 (.+)', page, re.MULTILINE) == expected_headings, stage
        _, heading, references = page.partition('\n# 🟥 References\n')
        assert heading and '[Code](code/)' in references, stage
        for anchor in ('input', 'run', 'results'):
            assert f'<a id="{anchor}"></a>' in page
        # Copying the next command must preserve paths already set in the same terminal.
        paths = re.findall(r'^(?:REPO|ADNI_WORK_DIR)=.*$', page, re.MULTILINE)
        assert paths == ['REPO="${REPO:-$HOME/adni-data-pipeline}"', 'ADNI_WORK_DIR="${ADNI_WORK_DIR:-$HOME/adni-work}"']


def script_guide(stage):
    name = '03_12_script_reference.md' if stage == '04-preprocessing' else Path(STAGES[stage]).with_suffix('.md').name
    return ROOT / stage / 'docs' / name


def assert_index_table(index, header, files, *, origins=None, guide=None):
    selection = index == ROOT / '01-selection/code/README.md'
    preceding, found, table = index.read_text().partition(header + '\n')
    assert found, index
    if origins is not None:
        assert not preceding.strip(), index
        table, _, extra = table.strip().partition('\n\n')
        if selection:
            protocol = extra.split('\n\n')[-1]
            upstream = json.loads((ROOT / 'support/config/protocol_sources.json').read_text())
            assert protocol.startswith('| Related statMIND protocol | Scope |\n')
            assert f"/blob/{upstream['upstream_commit']}/s2_download/README.md)" in protocol
        separator, *rows = table.strip().splitlines()
        assert re.fullmatch(r'\|(?:\s*:?-{3,}:?\s*\|){4}', separator), index
    else:
        rows = table.split('\n\n', 1)[0].splitlines()[1:]
    has_use = '| Use |' in header
    if has_use:
        link_column = 2 if origins is not None else 1
        uses = [row.split('|')[link_column + 1].strip() for row in rows]
        first = 'entry point' if origins is not None else 'start here'
        assert uses[0] == f'**Default** · {first}', index
        assert all(re.fullmatch(r'\*\*Default\*\*(?: · .+)?|As needed · .+', use) for use in uses), index
        optional = [use.startswith('As needed') for use in uses]
        assert optional == sorted(optional), index
        rows.sort(key=lambda row: row.split('|')[link_column])
    assert len(rows) == len(files), index
    for row, target in zip(rows, sorted(files, key=lambda p: p.name)):
        cells = [cell.strip() for cell in row.strip('|').split('|')]
        if origins is not None:
            origin = cells.pop(0)
            if selection:
                source = re.fullmatch(r'\[(🟡)\]\(https://github\.com/IDOJI/adni-data-pipeline/blob/'
                                      r'[0-9a-f]{40}/RS-fMRI/[^)]+\.py\)', origin)
                assert source, (index, origin)
                origin = source[1]
            assert origin == origins[target], (index, row)
        if has_use:
            cells.pop(1)
        link, description = cells
        assert link == f'[{target.name}]({target.relative_to(index.parent).as_posix()})' and description, row
        if guide is not None:
            anchor = 'script-' + target.name[:5].replace('_', '-')
            destination = f'../docs/{guide.name}#{anchor}'
            assert re.fullmatch(r'\[[^\]]+\]\(' + re.escape(destination) + r'\)', description), row


def test_reader_guides_have_visible_github_outlines():
    support = ROOT / 'support'
    guides = {REPO / 'README.md', ROOT / 'README.md', support / 'README.md',
              support / 'start/README.md', support / 'tests/README.md', support / 'pipeline/README.md'}
    for path in tracked_paths(ROOT):
        if path.suffix == '.md' and (
            path.relative_to(ROOT).parts[0] in STAGES or path.is_relative_to(support / 'docs')
            or (path.parent in {support, support / 'config', support / 'pipeline'} and path.name.startswith('00_'))
            or path.is_relative_to(support / 'reproducibility')
        ):
            guides.add(path)

    stage_readmes = {ROOT / stage / 'README.md' for stage in STAGES}
    table_only = {ROOT / stage / 'code/README.md' for stage in STAGES}
    table_only.add(ROOT / '01-selection/code/source_qc/README.md')
    problems = []
    for guide in sorted(guides):
        headings = []
        last_heading = ''
        fence = ''
        for number, line in enumerate(guide.read_text().splitlines(), 1):
            marker = re.match(r' {0,3}(`{3,}|~{3,})(.*)$', line)
            if fence:
                if marker and marker[1].startswith(fence) and not marker[2].strip():
                    fence = ''
                continue
            if marker:
                fence = marker[1]
                continue
            if re.search(r'</?(?:details|summary)\b', line, re.I):
                problems.append(f'{guide.relative_to(REPO)}:{number} uses a disclosure tag')
            heading = re.match(r' {0,3}(#{1,6})[ \t]+\S', line)
            if heading:
                headings.append(len(heading[1]))
                last_heading = line
        if guide in stage_readmes:
            assert last_heading == '# 🟥 References', guide
            headings.pop()
        if guide not in table_only and (len(headings) < 2 or headings[0] != 1 or headings.count(1) != 1
                or any(b > a + 1 for a, b in zip(headings, headings[1:]))):
            problems.append(f'{guide.relative_to(REPO)}: heading levels {headings}')
    assert not problems, '\n' + '\n'.join(problems)


def test_bids_commands_restore_missing_import_links(tmp_path, monkeypatch):
    # Use only tracked sources so the developer's installed aliases cannot mask a missing link.
    root = tmp_path / 'checkout/RS-fMRI'
    for source in tracked_paths(ROOT):
        relative = source.relative_to(ROOT)
        if relative.parts[0] not in {'01-selection', '03-bids', 'support'}:
            continue
        if source.suffix != '.py' and source.name not in {'legacy-paths.json', 'stage-paths.json'}:
            continue
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

    monkeypatch.delenv('PYTHONPATH', raising=False)
    monkeypatch.setattr(sys, 'path', sys.path.copy())
    study = tmp_path / 'study'
    example = runpy.run_path(str(ROOT / 'support/reproducibility/00_24_run_pairing_example.py'))
    example['make_inputs'](study)
    subprocess.run([sys.executable, ROOT / '01-selection/code/01_00_select_scans.py', study], check=True)
    command = [sys.executable, root / '03-bids/code/02_00_prepare_bids.py', study]
    subprocess.run([*command, 'convert', study / 'nifti_from_dicom'], check=True)
    phase = root / '03-bids/dcm2niix/phase_encoding.py'
    original = root / '03-bids/code/02_27_restore_phase_encoding.py'
    assert phase.is_symlink() and phase.resolve() == original
    phase.unlink()
    subprocess.run([*command, 'bind'], check=True)
    assert phase.resolve() == original
    assert (study / '02-bids/binding/07.binding-receipt.json').is_file()

    phase.unlink()
    phase.write_text('local edit')
    result = subprocess.run([*command, 'bind'], capture_output=True, text=True)
    assert result.returncode and str(phase) in result.stderr
    assert phase.read_text() == 'local edit'


def test_setup_migrates_links_from_an_existing_checkout(tmp_path):
    root = tmp_path / 'RS-fMRI'
    config = root / 'support/config'
    config.mkdir(parents=True)
    stage = root / '08-harmonization'
    stage.mkdir()
    settings = stage / 'profile.json'
    settings.write_text('{}')
    (config / 'stage-paths.json').write_text('{}')
    aliases = {'04-harmonization/config': '08-harmonization/config',
               '08-harmonization/config/profile.json': '08-harmonization/profile.json',
               'support/config/old.json': '08-harmonization/profile.json'}
    (config / 'legacy-paths.json').write_text(json.dumps(aliases))
    (config / 'old.json').symlink_to('../../04-harmonization/config/profile.json')
    setup = runpy.run_path(str(ROOT / 'support/setup.py'))['setup']
    assert setup(root) == 2
    assert setup(root) == 0
    assert (config / 'old.json').resolve() == settings


def test_setup_updates_renumbered_checkout_links(tmp_path):
    setup = runpy.run_path(str(ROOT / 'support/setup.py'))['setup']
    root = tmp_path / 'RS-fMRI'
    config = root / 'support/config'
    config.mkdir(parents=True)
    current = root / '04-preprocessing/code/03_00_preprocess.py'
    current.parent.mkdir(parents=True)
    current.write_text('pass\n')
    old = root / '03-preprocessing/code/03_00_preprocess.py'
    old.parent.mkdir(parents=True)
    notes = old.parent.parent / 'notes.txt'
    notes.write_text('private note')
    (config / 'stage-paths.json').write_text('{}')
    command = root / 'support/start/03_process.py'
    command.parent.mkdir()
    command.symlink_to(os.path.relpath(old, command.parent))
    paths = {str(path.relative_to(root)): str(current.relative_to(root)) for path in (command, old)}
    (config / 'legacy-paths.json').write_text(json.dumps(paths))

    assert setup(root) == 2
    assert setup(root) == 0
    assert command.resolve() == old.resolve() == current
    assert notes.read_text() == 'private note'


def test_setup_migrates_the_retired_source_directory(tmp_path):
    setup = runpy.run_path(str(ROOT / 'support/setup.py'))['setup']
    root = tmp_path / 'RS-fMRI'
    config = root / 'support/config'
    config.mkdir(parents=True)
    package = Path('03-bids/code/post_clinica_qc/create_report/scripts')
    target = package / '02_15_report_config.py'
    current = root / target
    current.parent.mkdir(parents=True)
    current.write_text('setting = 1\n')
    historical = Path('02-bids/post_clinica_qc/config.py')
    import_name = package / 'config.py'
    chain = Path('02-bids/old_script.py')
    links = {str(name): str(target) for name in (historical, import_name, chain)}
    (config / 'stage-paths.json').write_text('{}')
    (config / 'legacy-paths.json').write_text(json.dumps(links))
    assert setup(root) == 3
    retired = root / '03-bids/code/statmind'
    assert not retired.exists()
    old_directory = retired / 'post_clinica_qc/create_report/scripts'
    old_directory.mkdir(parents=True)
    old_target = old_directory / current.name
    old_import = old_directory / import_name.name
    old_import.symlink_to(old_target.name)
    (root / import_name).unlink()
    direct = root / historical
    direct.unlink()
    direct.symlink_to(os.path.relpath(old_target, direct.parent))
    indirect = root / chain
    indirect.unlink()
    indirect.symlink_to(os.path.relpath(direct, indirect.parent))
    # Local edits under the old path and unrelated redirects are never overwritten.
    old_target.write_text('local edit\n')
    with pytest.raises(ValueError, match='Unexpected compatibility link'):
        setup(root)
    assert old_target.read_text() == 'local edit\n'
    old_target.unlink()
    keep = old_directory / 'notes.txt'
    keep.write_text('private note\n')
    assert setup(root) == 2
    assert not old_import.is_symlink()
    assert keep.read_text() == 'private note\n'
    assert all((root / name).resolve() == current for name in links)
    old_import.symlink_to('my_config.py')
    assert setup(root) == 0 and old_import.readlink() == Path('my_config.py')
    old_import.unlink()
    keep.unlink()
    assert setup(root) == 0 and not retired.exists()


def test_stage_layout_and_compatibility_paths():
    assert (ROOT / 'pipeline').is_dir()
    assert (ROOT / 'provenance').is_dir()
    tracked = tracked_paths(ROOT)
    assert {p.relative_to(ROOT).parts[0] for p in tracked if p.parent != ROOT} == {*STAGES, 'support'}
    # Dedicated directories are reserved for multi-file implementations and dependencies.
    method_directories = {
        '01-selection': {'image_selection', 'source_qc'},
        '02-dicom-to-nifti': set(), '03-bids': {'bids_identity', 'post_clinica_qc'},
        '04-preprocessing': {'sessionwise_preprocessing', 'slurm', 'diagnostics', 'volume_workflow'},
        '05-postprocessing': {'atlas_bold', 'reproducibility', 'xcpd_integrated_qc'},
        '06-export': set(), '07-quality-control': set(),
        '08-harmonization': {'fc_harmonization'},
    }
    for name, script in STAGES.items():
        directory = ROOT / name
        members = {p for p in tracked if p.is_relative_to(directory)}
        assert {p.relative_to(directory).parts[0] for p in members} == {'code', 'docs', 'README.md'}
        code, docs = directory / 'code', directory / 'docs'
        assert {p.relative_to(code).parts[0] for p in members
                if p.is_relative_to(code) and p.parent != code} == method_directories[name]
        entry = code / script
        assert entry in members and entry.is_file() and not entry.is_symlink()
        code_guides = {p for p in members if p.is_relative_to(code) and p.suffix == '.md'}
        indexes = {code / 'README.md'}
        if name == '01-selection':
            source_qc = code / 'source_qc'
            index = source_qc / 'README.md'
            indexes.add(index)
            assert {p for p in members if p.parent == source_qc and p.suffix == '.py'} <= set(local_links(index))
        assert code_guides == indexes
        assert all(p.parent == docs and p.suffix == '.md' for p in members if p.is_relative_to(docs))
        # Check the committed study sources; optional atlas repositories have
        # their own numbering and are outside the study script inventory.
        guide = docs / entry.with_suffix('.md').name
        assert guide in tracked
        inventory = set(local_links(guide))
        if name == '04-preprocessing':
            code_index = code / 'README.md'
            assert {p for p in members if p.parent == code} == {entry, code_index}
            folders = {code / folder for folder in method_directories[name]}
            assert entry in set(local_links(code_index))
            assert folders <= set(local_links(script_guide(name)))
            reference = docs / '03_12_script_reference.md'
            landing = directory / 'README.md'
            assert landing in inventory and reference in tracked and reference in set(local_links(landing))
            inventory.update(local_links(reference))
            for document in (directory / 'README.md', guide):
                assert not re.search(r'xcp[\W_]*d', document.read_text(), re.IGNORECASE), document
        for source in members:
            if source.suffix in {'.py', '.R', '.sh', '.slurm'} or source.name.endswith('_ants_registration'):
                assert re.match(rf'{script[:2]}_\d{{2}}_', source.name), source
                assert source in inventory, (source, guide)
    assert not (ROOT / '01_upstream').exists()
    assert not (ROOT / '02_custom').exists()
    for legacy, current in json.loads((ROOT / 'support/config/legacy-paths.json').read_text()).items():
        assert (ROOT / legacy).is_symlink(), legacy
        assert (ROOT / legacy).resolve() == ROOT / current, legacy
    for legacy, current in json.loads((ROOT / 'config/stage-paths.json').read_text()).items():
        source = ROOT / current
        method_readme = source / 'README.md'
        assert not source.is_symlink() and method_readme.is_symlink()
        assert method_readme not in tracked and method_readme.resolve() in tracked
        assert (ROOT / 'pipeline' / legacy).resolve() == source
    lock = json.loads((ROOT / '03_config/upstream.lock.json').read_text())
    module = configparser.ConfigParser()
    module.read(REPO / '.gitmodules')
    assert 'submodule "upstream/ADNI_fMRI_protocol"' not in module
    assert lock['distribution'] == 'integrated-source'
    entries = subprocess.check_output(['git', '-C', str(REPO), 'ls-files', '--stage', '--',
                                      'RS-fMRI/support/' + lock['path'], 'RS-fMRI/05-postprocessing/code/atlas_bold'], text=True).splitlines()
    assert len(entries) > 1
    gitlinks = [entry for entry in entries if entry.startswith('160000 ')]
    assert len(gitlinks) == 4
    assert all('/atlas_bold/01_sources/' in entry for entry in gitlinks)
    assert len(module.sections()) == 5  # SNP and the four optional atlas sources remain submodules.
    cache = ROOT / '05-postprocessing/code/atlas_bold/02_atlases'
    assert all(not path.is_relative_to(cache) for path in tracked)
    subprocess.run(['git', '-C', str(REPO), 'check-ignore', '-q', '--no-index',
                    str(cache / 'templateflow/example.nii.gz')], check=True)


@pytest.fixture(scope='module')
def script_origins():
    config = ROOT / 'support/config'
    baseline = json.loads((config / 'protocol_sources.json').read_text())
    stages = json.loads((config / 'stage-paths.json').read_text())
    aliases = json.loads((config / 'legacy-paths.json').read_text())
    source_layout = runpy.run_path(str(ROOT / 'support/workflow/protocol_source.py'))['source_layout']
    _, _, names = source_layout(ROOT, ROOT / 'support/pipeline', stages, aliases)
    return {p: '🟢' if names.get(p) in baseline['files'] else '🟡' for p in tracked_paths(ROOT)
            if re.match(r'^\d\d_\d\d_', p.name) and p.suffix in {'.py', '.R', '.sh', '.slurm', ''}}


def test_stage_readmes_credit_the_pinned_protocol_and_identify_script_origins(script_origins):
    baseline = json.loads((ROOT / 'support/config/protocol_sources.json').read_text())
    upstream = baseline['upstream_repository'].removesuffix('.git') + '/tree/' + baseline['upstream_commit']
    credited = set()
    for stage, script in STAGES.items():
        directory = ROOT / stage
        code = directory / 'code'
        tracked = {p for p in tracked_paths(code) if re.match(r'^\d\d_\d\d_', p.name)}
        origin_header = '🟡 First project version' if stage == '01-selection' else '🟢 statMIND<br>🟡 Project'
        assert_index_table(code / 'README.md', f'| Origin<br>{origin_header} | Script | Use | Role |',
                           tracked, origins=script_origins, guide=script_guide(stage))
        if any(script_origins[path] == '🟢' for path in tracked):
            credited.add(stage)
            assert upstream in (directory / 'README.md').read_text(), stage
        guide = script_guide(stage)
        rows = guide.read_text().split('<!-- scripts -->')[1].split('<!-- /scripts -->')[0].strip().splitlines()
        expected = ['Order', 'Code', 'Task', 'Input', 'Output']
        assert [cell.strip() for cell in rows[0].strip('|').split('|')] == expected
        checked = set()
        for position, line in enumerate(rows[2:], start=1):
            cells = [cell.strip() for cell in line.strip('|').split('|')]
            assert len(cells) == len(expected) and all(cells), (guide, line)
            link = re.fullmatch(r'<a id="(script-\d\d-\d\d)"></a>\[[^\]]+\]\(([^)]+)\)', cells[1])
            assert link, cells[1]
            path = Path(os.path.normpath(guide.parent / link[2]))
            assert link[1] == 'script-' + path.name[:5].replace('_', '-'), line
            order = str(position) if stage == '04-preprocessing' else path.name[:5].replace('_', '.')
            assert path not in checked and cells[0] == order, line
            checked.add(path)
        assert checked == tracked, stage
    assert credited == {'03-bids', '04-preprocessing', '07-quality-control'}


def test_docs_folder_indexes_cover_every_guide():
    tracked = tracked_paths(REPO)
    docs_folders = [ROOT / stage / 'docs' for stage in STAGES] + [ROOT / 'support/docs', REPO / 'SNP/06_docs']
    for folder in docs_folders:
        index = folder / 'README.md'
        guides = {p for p in tracked if p.parent == folder and p.suffix == '.md' and p != index}
        assert index in tracked and not index.is_symlink(), index
        header = '| Document | Use | Contents |' if folder.is_relative_to(ROOT) else '| Document | Contents |'
        assert_index_table(index, header, guides)


def diagram_script_ids(diagram, classes_by_script):
    source = diagram.read_text()
    classes = {node: name for nodes, name in re.findall(r'^\s*class ([\w,]+) (\w+)', source, re.M)
               for node in nodes.split(',')}
    scripts = set()
    for node, label in re.findall(r'\b(\w+)\["([^"]+)"\]', source):
        for script in re.findall(r'\b\d\d_\d\d\b', label):
            assert classes[node] == classes_by_script[script], (diagram, node, script)
            scripts.add(script)
    return scripts


def test_code_relationship_diagrams_cover_the_script_index(script_origins):
    classes = {p.name[:5]: 'statmind' if origin == '🟢' else 'project' for p, origin in script_origins.items()}
    for stage in STAGES:
        guide = script_guide(stage)
        scripts = {p.name[:5] for p in script_origins if p.is_relative_to(ROOT / stage / 'code')}
        if stage == '02-dicom-to-nifti':
            # The dedicated command delegates to the shared conversion entry point.
            assert ROOT / '03-bids/docs/02_00_prepare_bids.md' in set(local_links(guide))
            continue
        _, heading, relationships = guide.read_text().partition('## 🟩 Code relationships\n')
        assert heading, guide
        seen = set()
        for section in re.split(r'(?=^### )', relationships, flags=re.M)[1:]:
            assert section.startswith('### 🟨'), guide
            image, = re.findall(r'!\[[^\]]*\]\(([^)]+\.png)\)', section)
            source, = re.findall(r'\]\(([^)]+\.mmd)\)', section)
            diagram = guide.parent / source
            assert diagram.with_suffix('.png') == guide.parent / image and (guide.parent / image).is_file(), guide
            seen.update(diagram_script_ids(diagram, classes) & scripts)
        assert seen == scripts, (guide, scripts - seen)


def test_numbered_markdown_and_github_stage_indexes():
    tracked = tracked_paths(ROOT)
    for stage, entry in STAGES.items():
        directory = ROOT / stage
        landing = directory / 'README.md'
        primary = (directory / 'docs' / entry).with_suffix('.md')
        assert landing in tracked and not landing.is_symlink()
        docs = {p for p in tracked if p.is_relative_to(directory / 'docs') and p.suffix == '.md'
                and p.name != 'README.md'}
        assert primary in docs
        numbers = []
        for doc in docs:
            match = re.fullmatch(rf'{entry[:2]}_(\d{{2}})_.+\.md', doc.name)
            assert match and doc.is_file() and not doc.is_symlink(), doc
            numbers.append(match[1])
        assert len(set(numbers)) == len(numbers), f'Duplicate document number in {stage}'
        targets = set(local_links(landing))
        assert directory / 'code' in targets, landing
        assert targets.intersection({directory / 'docs', primary}), landing
        commands = '\n'.join(re.findall(r'```sh\n(.*?)\n```', landing.read_text(), re.S))
        assert 'git clone' not in commands and 'RSFMRI=' not in commands, landing
        stage_script = f'{stage}/code/{entry}'
        invocations = [line for line in commands.replace('\\\n', '').splitlines() if stage_script in line]
        expected = ['"$REPO/RS-fMRI/.venv/bin/python"', f'"$REPO/RS-fMRI/{stage_script}"', '"$ADNI_WORK_DIR"']
        assert invocations and all(line.split()[:3] == expected for line in invocations), landing

    support = ROOT / 'support'
    common = {p for p in tracked if p.is_relative_to(support) and p.suffix == '.md'
              and ((p.is_relative_to(support / 'docs') and p.name != 'README.md')
                   or p.name.startswith('00_'))}
    aliases = json.loads((ROOT / 'support/config/legacy-paths.json').read_text())
    for previous in ('support/config/versions.md', 'support/scripts.md', 'support/pipeline/TROUBLESHOOTING.md'):
        successor = ROOT / aliases[previous]
        assert successor in tracked
        common.add(successor)
    assert support / 'reproducibility/00_07_run_examples.md' in common
    common_numbers = []
    for doc in common:
        match = re.fullmatch(r'00_(\d{2})_.+\.md', doc.name)
        assert match and doc.is_file() and not doc.is_symlink(), doc
        common_numbers.append(match[1])
    assert len(set(common_numbers)) == len(common_numbers), 'Duplicate shared guide number'


def test_document_links_resolve_and_imported_code_hash_is_preserved():
    tracked = tracked_paths(REPO)
    visible = tracked | {parent for path in tracked for parent in path.parents if parent.is_relative_to(REPO)}
    # Select actual documentation from the index. Some support/docs/*.md files
    # on disk are historic aliases for a stage's numbered guide.
    directories = [ROOT / name for name in STAGES] + [ROOT / 'support/docs']
    files = {path for path in tracked if path.suffix == '.md'
             and any(path.is_relative_to(directory) for directory in directories)}
    files.update(path for path in tracked if path.is_relative_to(ROOT / 'support') and path.suffix == '.md'
                 and path.name.startswith('00_'))
    files.update((REPO / 'README.md', ROOT / 'README.md'))
    for path in files:
        for target in local_links(path):
            assert target in visible and target.exists(), (path, target)
    imported = json.loads((ROOT / '03_config/imported_sources.json').read_text())['motion_duration_qc']
    assert hashlib.sha256((ROOT / imported['destination']).read_bytes()).hexdigest() == imported['sha256']
    # The external data hierarchy and upstream source schema keep their names.
    assert 'ADNI_DATA/config/' in (ROOT / '06_docs/protocol-index.md').read_text()
    assert (ROOT / 'pipeline/config/config_adni.yaml').is_file()


def test_local_validation_uses_synthetic_inputs_and_isolates_clinica(tmp_path):
    runner = runpy.run_path(str(REPO / 'tools/verify_local.py'))
    assert runner['MATRIX'] == {'SNP': ('3.10', '3.12'), 'RS-fMRI': ('3.11', '3.12')}
    workflows = REPO / '.github/workflows'
    assert not any(p.suffix in {'.yml', '.yaml'} for p in tracked_paths(REPO) if p.parent == workflows)

    calls = []
    runner['check_snp'](lambda *args: calls.append(args), tmp_path)
    assert calls[0] == ('python', '04_workflow/snp.py', 'doctor')
    assert calls[1][:4] == ('python', '-m', 'unittest', 'discover')
    assert [args[2] for args in calls[2:]] == [
        'setup', 'prepare', 'pre', 'imputation', 'post1', 'post2', 'deduplicate',
        'harmonize', 'merge', 'final', 'x', 'verify']
    assert all(args[3:5] == ('--run-dir', str(tmp_path)) for args in calls[2:])

    calls.clear()
    runner['check_imaging'](lambda *args: calls.append(args), tmp_path / 'python')
    assert calls[0] == ('python', 'support/00_00_setup.py')
    assert calls[1][-3:] == ('requirements.txt', '-r', '08-harmonization/code/fc_harmonization/requirements.txt')
    assert calls[2] == ('python', 'support/workflow/00_03_inspect_pipeline.py', 'doctor')
    assert calls[3] == ('python', '-m', 'pytest', '-q')
    clinica = '03-bids/code/post_clinica_qc/requirements.txt'
    assert all(clinica not in args for args in calls[:4])
    assert calls[4][-2:] == ('-r', clinica)
    assert calls[5][:5] == ('python', '-m', 'pytest', '-q', 'pipeline/utils/tests')
    assert not any('submodule' in args for args in calls)
    assert clinica not in (ROOT / 'support/docs/00_03_installation.md').read_text()


def test_pytest_and_private_configuration_paths_are_current():
    config = configparser.ConfigParser()
    config.read(ROOT / 'pytest.ini')
    assert config['pytest']['testpaths'] == 'support/tests'
    assert 'provenance' in config['pytest']['norecursedirs'].split()
    for suffix in ('yaml', 'json'):
        path = f'RS-fMRI/support/config/lab_config.local.{suffix}'
        result = subprocess.run(['git', '-C', str(REPO), 'check-ignore', '--no-index', path], capture_output=True, text=True)
        assert result.returncode == 0, path


def test_protocol_document_links_resolve_to_owned_sources():
    index = (ROOT / 'support/docs/protocol-index.md').resolve()
    linked = set(local_links(index))
    for stage in (ROOT / 'pipeline').glob('s*'):
        if (stage / 'README.md').is_file():
            assert (stage / 'README.md').resolve() in linked
