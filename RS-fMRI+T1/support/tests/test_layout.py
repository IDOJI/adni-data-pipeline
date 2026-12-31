"""Guard a unified owned pipeline with preserved provenance and optional pins."""
import ast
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

from support.start._step_paths import STEP_DEFAULTS

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT.parent
STAGES = {
    '🔴01-selection': '01_00_select_scans.py', '🔴02-dicom-to-nifti': '02_00_convert_dicom.py',
    '🔴03-bids': '02_00_prepare_bids.py',
    '🔴04-preprocessing-fMRIPrep/a-preparation': '03_00_prepare.py',
    '🔴04-preprocessing-fMRIPrep/b-preprocessing': '03_00_preprocess.py',
    '🔴05-postprocessing-XCP-D': '04_00_postprocess.py', '🔴06-archive-merge': '06_00_archive.py',
    '🔴07-quality-control': '06_00_review_cohort.py', '🔴08-export': '05_00_export.py',
    '🔴09-harmonization': '07_00_harmonize.py',
}
ALL_STAGES = ('🔴00-installation', *STAGES)
STEP_LABELS = dict(zip(ALL_STAGES, ('0', '1', '2', '3', '4A', '4B', '5', '6', '7', '8', '9')))
STEP4A = '🔴04-preprocessing-fMRIPrep/a-preparation'
STEP4B = '🔴04-preprocessing-fMRIPrep/b-preprocessing'
STEP5 = '🔴05-postprocessing-XCP-D'
STEP6 = '🔴06-archive-merge'
STEP7 = '🔴07-quality-control'
SPLIT_INDEX_STAGES = {'🔴03-bids', STEP4A, STEP4B, STEP5, STEP6, STEP7}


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
    assert 'RS-fMRI+T1/🔴00-installation/README.md' in readme
    assert 'SNP/07_toy/README.md' in readme
    validation = readme.split('## 🟩 Validation and Benchmarks', 1)[1].split('\n## ', 1)[0]
    assert 'RS-fMRI' not in validation and 'SNP/06_docs/validation.md' in validation
    overview = (ROOT / 'README.md').read_text()
    steps = overview.split('## 🟩 Pipeline steps\n\n', 1)[1].split('\n\n', 1)[0]
    expected = []
    for stage, label in STEP_LABELS.items():
        if label == '4A':
            expected.append(('', '4', '🔴04-preprocessing-fMRIPrep/README.md'))
        indent = '  ' if label in ('4A', '4B') else ''
        expected.append((indent, label, f'{stage}/README.md'))
    links = re.findall(r'^( *)- \[(\d+[AB]?) · [^\]\n]+\]\(([^)\n]+)\)$', steps, re.M)
    assert len(steps.splitlines()) == len(expected)
    assert links == expected
    assert '[4 · Preprocess fMRI with fMRIPrep]' in steps
    assert '[5 · Denoise and compute connectivity with XCP-D]' in steps
    assert '](CITATION.cff)' in readme and '](RS-fMRI+T1/support/pipeline/CITATION.cff)' in readme
    assert yaml.safe_load((REPO / 'CITATION.cff').read_text())['title'] == 'ADNI Data Pipeline'
    diagram = REPO / '.github/diagrams/00_pipeline_glance.mmd'
    assert diagram.is_file() and diagram.with_suffix('.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n')


def test_step4_hub_links_to_both_parts():
    hub = ROOT / '🔴04-preprocessing-fMRIPrep/README.md'
    page = hub.read_text()
    assert page.startswith('# 🟥 Step 4 · ')
    assert re.findall(r'^## 🟩 \[(4[AB]) · ', page, re.M) == ['4A', '4B']
    assert list(local_links(hub)) == [
        ROOT / '🔴04-preprocessing-fMRIPrep/a-preparation/README.md',
        ROOT / '🔴04-preprocessing-fMRIPrep/b-preprocessing/README.md']


@pytest.mark.parametrize('stage', ALL_STAGES)
def test_stage_readme_is_a_complete_default_route(stage):
    number = ALL_STAGES.index(stage)
    step = STEP_LABELS[stage]
    page = (ROOT / stage / 'README.md').read_text()
    body, heading, references = page.partition('\n\n# 🟥 References\n\n')
    guide_target = '#installation' if step == '0' else 'docs/'
    links = [f'[Guides]({guide_target})', '[Code](code/)']
    if number == 1:
        links.append('[Mermaid source](../../.github/diagrams/01_selection.mmd)')
    assert heading and references.strip() == ' · '.join(links)
    assert all(link not in body for link in links)
    if step == '0':
        environment, heading, rest = body.partition('\n# 🟥 Installation\n')
        installation, next_heading, after = rest.partition('\n## 🟩 Next\n')
        assert environment.startswith('# 🟥 Set up the environment\n')
        assert heading and next_heading and '<a id="installation"></a>' in environment
        assert '```' not in body
        assert '<a id="stage-guides"></a>' in environment
        setup = ROOT / stage / 'docs/00_01_environment.md'
        assert next(local_links(ROOT / stage / 'README.md')) == setup
        assert '- [🟩 Step 0 · Set up the environment](docs/00_01_environment.md)' in environment
        assert '](docs/00_02_manual_setup.md) (optional)' in environment
        assert 'Step 0 ·' not in installation
        page = body = setup.read_text()
    assert page.startswith(f'# 🟥 Step {step} · ')
    intro, *sections = body.split('\n## ')
    assert intro.strip() == page.splitlines()[0]
    labels = ['Purpose', 'Input', 'Run 💝', 'Output', 'Next']
    assert re.findall(r'^## (.+)', body, re.MULTILINE) == [f'🟩 {label}' for label in labels]
    assert all(line.startswith('### 🟨 ') for line in re.findall(r'^###.*', page, re.MULTILINE))
    for anchor, label in (('run', 'Run 💝'), ('output', 'Output')):
        assert f'<a id="{anchor}"></a>\n\n## 🟩 {label}\n' in page
    purpose, inputs, run, output, next_step = [s.partition('\n')[2].strip() for s in sections]
    if step == '0':
        assert '](../README.md#stage-guides)' in next_step
        next_step = after.strip()
    if stage == '🔴04-preprocessing-fMRIPrep/a-preparation':
        purpose, separator, tree = purpose.partition('\n\n```text\n')
        assert separator and tree.endswith('\n```')
        assert '├── Scanner details' in tree and '└── BOLD slice timing' in tree
    assert purpose.endswith('.') and '\n' not in purpose and '. ' not in purpose
    assert inputs and output and '`' in output
    if stage == ALL_STAGES[-1]:
        expected_next = '[Pipeline overview](../README.md#steps-and-commands)'
    else:
        next_stage = ALL_STAGES[number + 1]
        target = ROOT / next_stage / 'README.md'
        relative = Path(os.path.relpath(target, ROOT / stage)).as_posix()
        expected_next = f'[Step {STEP_LABELS[next_stage]}]({relative})'
    if step == '3':
        expected_next += ' (optional metadata recovery) · [Step 4B](../🔴04-preprocessing-fMRIPrep/b-preprocessing/README.md) (direct preprocessing)'
    if step == '6':
        expected_next += ' · [Step 4A](../🔴04-preprocessing-fMRIPrep/a-preparation/README.md)'
    assert next_step == expected_next

    # Copying the sequence must retain both paths even in the next stage.
    blocks = re.findall(r'```sh\n(.*?)\n```', run, re.S)
    assert len(blocks) == 1
    assert page.count('```sh') == len(blocks)
    assert 'BASE_DIR' not in run
    default = STEP_DEFAULTS[f'Step0{step}']
    for command in blocks[:1]:
        assert command.splitlines()[:3] == [
            'REPO="/path/to/adni-data-pipeline"',
            'ADNI_WORK_DIR="/path/to/adni-work"',
            f'STEP_NAME="{default}"',
        ]
    if step in ('2', '3'):
        assert blocks[0].count('/.venv/bin/python') == 1
        assert f'/{stage}/code/{STAGES[stage]}"' in blocks[0]
        if step == '3':
            assert f'PREVIOUS_STEP="{STEP_DEFAULTS["Step02"]}"' in blocks[0].splitlines()
            assert blocks[0].endswith('"$ADNI_WORK_DIR" "$ADNI_WORK_DIR/$PREVIOUS_STEP" \\\n'
                                      '  --bids "$ADNI_WORK_DIR/$STEP_NAME"')
        else:
            assert blocks[0].endswith('"$ADNI_WORK_DIR" "$ADNI_WORK_DIR/$STEP_NAME"')
    elif step == '6':
        command = blocks[0]
        assert f'PREVIOUS_STEP="{STEP_DEFAULTS["Step05"]}"' in command.splitlines()
        assert 'SOURCE_STUDY="/path/to/processing-study"' in command
        assert '"$SOURCE_STUDY/$PREVIOUS_STEP"' in command
        assert 'ARCHIVE_DIR="$ADNI_WORK_DIR/$STEP_NAME/archives"' in command
        assert all(word not in command for word in ('BATCH_', 'pack_batch', 'processed-pairs.json'))
        active = '\n'.join(line for line in command.splitlines() if not line.lstrip().startswith('#'))
        assert not re.search(r'--[a-z]', active)
        assert 'pack_study --output "$ARCHIVE_DIR" "$@" || exit 1' in command
        assert 'verify "$ARCHIVE_DIR" || exit 1' in command
        assert 'merge "$ARCHIVE_DIR" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"' in command
        assert command.index('pack_study --output') < command.index('verify "$ARCHIVE_DIR"') < command.index('merge "$ARCHIVE_DIR"')
        assert 'merge "$ARCHIVE_DIR/999_S_0001.zip" "$ARCHIVE_DIR/999_S_0002.zip" --output' in command
        assert '--reprocess --output "$ADNI_WORK_DIR/Reprocess"' in command
        assert '--include-clinical' in command
        subprocess.run(['sh', '-n'], input=command, text=True, check=True)
        assert 'docs/06_00_archive.md#run-options' in run
        assert not re.search(r'^- .*?`--', run, re.M)
        options = set()
        for action in ('pack', 'verify', 'merge'):
            help_text = subprocess.check_output([sys.executable, '-B', ROOT / stage / 'code' / STAGES[stage],
                                                 action, '--help'], text=True)
            options.update(re.findall(r'--[a-z][a-z-]*', help_text))
        assert options == set(re.findall(r'--[a-z][a-z-]*', command))
        guide = (ROOT / stage / 'docs/06_00_archive.md').read_text()
        option_table = guide.split('## 🟩 Run options')[1].split('## 🟩 Pack one study')[0]
        assert options == set(re.findall(r'--[a-z][a-z-]*', option_table))
    else:
        for command in blocks:
            assert command.count('--step-dir "$ADNI_WORK_DIR/$STEP_NAME"') == 1
    for command in blocks:
        subprocess.run(['sh', '-n'], input=command, text=True, check=True)

    if number == 0:
        for command in ('00_00_check_layout.py', 'pip install -r requirements.txt', '00_03_inspect_pipeline.py doctor'):
            assert command in run
        for guide, option in (('step4b_mriqc_fmriprep.md', 'step4'), ('step5_xcpd.md', 'step5')):
            image_guide = ROOT / stage / 'docs' / guide
            assert image_guide in set(local_links(ROOT / stage / 'README.md'))
            assert f'00_01_load_images.py --stage {option}' in image_guide.read_text()
        assert not re.search(r'^## ', installation, re.M)
        sections = re.split(r'^( *)- \[([🟩🟨]) Step (\d[AB]?) · \w[^\]\n]*\]\(\.\./(.+)/README\.md\)\n',
                            installation, flags=re.M)
        assert sections[3::5] == ['1', '2', '3', '4', '4A', '4B', '5', '6', '7', '8', '9']
        targets = {STEP_LABELS[path]: path for path in STAGES}
        targets['4'] = '🔴04-preprocessing-fMRIPrep'
        for index in range(1, len(sections), 5):
            indent, marker, label, path, guides = sections[index:index + 5]
            assert path == targets[label]
            if label in ('4A', '4B'):
                assert indent == '  ' and marker == '🟨'
            else:
                assert indent == '' and marker == '🟩'
            if label == '4':
                assert not guides
                continue
            assert guides.strip()
            for line in guides.strip('\n').splitlines():
                assert re.fullmatch(rf'{indent}  - \[.+\]\(docs/step{label.lower()}_\w+\.md\)', line)
    elif stage == '🔴01-selection':
        assert 'Step01_selection/3.downloaded-dcm/' in output and '*.dcm' in output
    elif stage == '🔴02-dicom-to-nifti':
        assert 'Step01_selection/3.downloaded-dcm/' in inputs and '07.run-manifest.json' in inputs
        assert all(value in output for value in ('Step02_dicom-to-nifti/<PTID>/', '`EPI/`', '`T1/`', 'matching JSON'))
        assert all(label in inputs for label in ('ADNI_raw_dcm/', 'Subject ID', 'Scan name', 'Acquisition date and time',
                                                  'Image ID', 'DICOM file'))
        assert 'dcm2niix' in output and 'unchanged' in output
    elif stage == '🔴03-bids':
        assert 'Step 2 Results' in inputs and 'Step 1' not in inputs
        assert 'Step02_dicom-to-nifti/' in inputs and 'Step03_BIDS/' in output
        assert 'participants.tsv' not in output and '── task-rest_bold.json' not in output
        assert 'sub-999S0001_mapping.json' in output and 'sub-999S0002_mapping.json' in output
        assert '<PTID>_conversion.json' in inputs
        assert all(x not in page for x in ('sourcedata/', 'metadata/current.json'))
        assert not re.search(r'(?<![\w-])conversion\.json\b', page)
        assert output.startswith('[File names, JSON fields, participant mappings and missing scans](docs/02_03_bids_output.md)')
        assert re.findall(r'^### 🟨 (.+)$', output, re.M) == ['Folder Tree', 'JSON']
        source = json.loads(re.search(r'```json\n(.*?)\n```', inputs, re.S)[1])
        sidecar = json.loads(re.search(r'```json\n(.*?)\n```', output, re.S)[1])
        assert sidecar == dict(source, ADNISubjectID='999_S_0001', ImageID='801449',
                               StudyDate='2020-01-01', TaskName='rest', MatchedT1ImageID='902451')
        assert 'sub-999S0001_ses-EPII801449T1I902451_task-rest_bold.json' in output
        assert 'bids_path_mapping.json' not in output
        assert 'MatchedFMRIImageID' in output and 'MatchedT1ImageID' in output
        assert all(key in output for key in ('ADNISubjectID', 'ImageID', 'StudyDate', 'TaskName'))
        assert 'binding' not in page.lower() and 'conversion-audit.tsv' not in output
    elif step in ('4B', '5'):
        command = blocks[0]
        assert command.count('/.venv/bin/python') == 1
        assert f'/{stage}/code/{STAGES[stage]}"' in command
        docs = ROOT / stage / 'docs'
        if step == '4B':
            assert 'MRIQC' in purpose and 'fMRIPrep' in purpose and 'Step 3' in inputs
            assert 'docs/03_11_run_options.md' in run and 'docs/03_00_preprocess.md#cleanup-work' in run
            assert 'docs/03_00_preprocess.md#correction-table' in run
            corrections = (docs / '03_00_preprocess.md').read_text()
            assert all(term in corrections for term in ('--epi-correction on', '--epi-correction off', 'SliceTiming',
                                                         'Preprocessing Skipped', 'EPI Correction Skipped'))
            guide = (docs / '03_11_run_options.md').read_text()
            previous, input_option = 'Step03', '--bids'
        else:
            assert 'docs/04_00_postprocess.md#cleanup-work' in run
            guide = (docs / '04_00_postprocess.md').read_text()
            previous, input_option = 'Step04B', '--preprocessing-dir'
        assert run.index('permanently deletes') < run.index(command)
        assert f'PREVIOUS_STEP="{STEP_DEFAULTS[previous]}"' in command.splitlines()
        help_text = subprocess.check_output([sys.executable, '-B', ROOT / stage / 'code' / STAGES[stage],
                                             '--help'], text=True)
        options = set(re.findall(r'--[a-z][a-z-]*', help_text))
        if step == '4B':
            # The standard run selects inputs automatically.
            options -= {'--binding', '--pairs'}
            assert all(value not in run for value in ('--binding', '--pairs', 'keys.txt'))
        assert options == set(re.findall(r'--[a-z][a-z-]*', command))
        assert options == set(re.findall(r'--[a-z][a-z-]*', guide))
        optional = set(re.findall(r'^  # set -- "\$@" (--[a-z][a-z-]*)', command, re.M))
        active = '\n'.join(line for line in command.splitlines() if not line.lstrip().startswith('#'))
        if step == '4B':
            assert "  /bin/sh -c '" in active.splitlines()
            assert '<<' not in command
            assert active.splitlines()[-6:] == [
                '    "$ADNI_WORK_DIR" \\',
                '    --bids "$ADNI_WORK_DIR/$PREVIOUS_STEP" \\',
                '    --step-dir "$ADNI_WORK_DIR/$STEP_NAME" \\',
                '    "$@"',
                "  '",
                ')',
            ]
            assert optional == options - {'--bids', '--step-dir'}
            assert set(re.findall(r'^- `(--[a-z][a-z-]*)', run, re.M)) == options
        else:
            assert f'  # set -- "$@" {input_option} "$ADNI_WORK_DIR/$PREVIOUS_STEP"' in command.splitlines()
            assert '  # set -- "$@" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"' in command.splitlines()
            assert "  /bin/sh -c '" in active.splitlines()
            assert '<<' not in command
            assert active.splitlines()[-3:] == ['    "$ADNI_WORK_DIR" "$@"', "  '", ')']
            assert not re.search(r'^- .*?`--', run, re.M)
            assert optional == options
            assert not re.search(r'--[a-z]', active)
    elif stage == '🔴04-preprocessing-fMRIPrep/a-preparation':
        assert blocks[0].count('/.venv/bin/python') == 1
        assert f'/{stage}/code/{STAGES[stage]}"' in blocks[0]
        assert f'PREVIOUS_STEP="{STEP_DEFAULTS["Step03"]}"' in blocks[0].splitlines()
        assert blocks[0].endswith('"$ADNI_WORK_DIR" \\\n'
                                  '  --bids "$ADNI_WORK_DIR/$PREVIOUS_STEP" \\\n'
                                  '  --step-dir "$ADNI_WORK_DIR/$STEP_NAME"')
        assert 'PREPROCESSING_READY=True' in output and '07.binding-receipt.json' in output
        assert '### 🟨 ' in output
    elif stage == '🔴07-quality-control':
        command = blocks[0]
        assert f'PREVIOUS_STEP="{STEP_DEFAULTS["Step06"]}"' in command.splitlines()
        assert 'INPUT_DIR="$ADNI_WORK_DIR/$PREVIOUS_STEP/cohort"' in command
        assert f'INPUT_DIR="$ADNI_WORK_DIR/{STEP_DEFAULTS["Step05"]}"' in command
        assert '  # set -- "$@" --input-dir "$INPUT_DIR"' in command.splitlines()
        assert '  # set -- "$@" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"' in command.splitlines()
        assert '"$ADNI_WORK_DIR" "$@"' in command
        assert 'docs/06_00_review_cohort.md#run-options' in run
        assert 'docs/06_00_review_cohort.md#clinical-inputs' in run
        assert re.findall(r'^review_cohort (.+)$', command, re.M) == ['iqms && review_cohort preview']
        assert run.index('cannot be undone') < run.index(command)
        assert command.index('visual_review.tsv') < command.index('# review_cohort preview')
        assert command.index('# review_cohort preview') < command.index('# review_cohort finalize --cohort-complete')
        assert command.index('# review_cohort finalize --cohort-complete') < command.index('final_qc_status=include')
        assert command.index('final_qc_status=include') < command.index('# review_cohort clinical')
        help_text = subprocess.check_output([sys.executable, '-B', ROOT / stage / 'code' / STAGES[stage],
                                             '--help'], text=True)
        options = set(re.findall(r'--[a-z][a-z-]*', help_text))
        assert options == set(re.findall(r'--[a-z][a-z-]*', command))
        guide = (ROOT / stage / 'docs/06_00_review_cohort.md').read_text()
        assert options == set(re.findall(r'--[a-z][a-z-]*', guide))
        assert not re.search(r'^- .*?`--', run, re.M)
        active = '\n'.join(line for line in command.splitlines() if not line.lstrip().startswith('#'))
        assert not re.search(r'--[a-z]', active)
    elif step == '8':
        command = blocks[0]
        assert f'PREVIOUS_STEP="{STEP_DEFAULTS["Step07"]}"' in command.splitlines()
        assert '  # set -- "$@" --review-dir "$ADNI_WORK_DIR/$PREVIOUS_STEP"' in command.splitlines()
        assert '  # set -- "$@" --step-dir "$ADNI_WORK_DIR/$STEP_NAME"' in command.splitlines()
        assert '"$ADNI_WORK_DIR" "$@"' in command.splitlines()[-2]
        assert 'docs/05_01_load_analysis_outputs.md#run-options' in run
        active = '\n'.join(line for line in command.splitlines() if not line.lstrip().startswith('#'))
        assert not re.search(r'--[a-z]', active)
        assert not re.search(r'^- .*?`--', run, re.M)
        help_text = subprocess.check_output([sys.executable, '-B', ROOT / stage / 'code' / STAGES[stage],
                                             '--help'], text=True)
        options = set(re.findall(r'--[a-z][a-z-]*', help_text))
        assert options == set(re.findall(r'--[a-z][a-z-]*', command))
        guide = (ROOT / stage / 'docs/05_01_load_analysis_outputs.md').read_text()
        run_options = guide.split('### Run options')[1].split('## Find a successful run')[0]
        assert options == set(re.findall(r'--[a-z][a-z-]*', run_options))
        formats = set(re.search(r'--format \{([^}]+)\}', help_text)[1].split(','))
        assert formats == set(re.findall(r'^  # set -- "\$@" --format (\w+)$', command, re.M))
        assert formats == set(re.findall(r'--format (\w+)', run_options))
    elif stage == '🔴09-harmonization':
        command = blocks[0]
        assert f'PREVIOUS_STEP="{STEP_DEFAULTS["Step08"]}"' in command.splitlines()
        assert '--export-dir "$ADNI_WORK_DIR/$PREVIOUS_STEP"' in command
        assert '--step-dir "$ADNI_WORK_DIR/$STEP_NAME" "$@"' in command
        assert re.findall(r'^harmonize_fc (.+)$', command, re.M) == ['audit']
        assert command.index('harmonize_fc audit') < command.index('audit_passed') < command.index('# harmonize_fc fit')
        assert 'decisions.tsv' in command and 'batch_design.tsv' in command
        help_text = subprocess.check_output([sys.executable, '-B', ROOT / stage / 'code' / STAGES[stage],
                                             '--help'], text=True)
        options = set(re.findall(r'--[a-z][a-z-]*', help_text))
        assert options == set(re.findall(r'--[a-z][a-z-]*', command))
        assert options == set(re.findall(r'^- .*?`(--[a-z][a-z-]*)` — .+', run, re.M))


def script_guide(stage):
    name = '03_12_script_reference.md' if stage == '🔴04-preprocessing-fMRIPrep/b-preprocessing' else Path(STAGES[stage]).with_suffix('.md').name
    return ROOT / stage / 'docs' / name


def assert_index_table(index, header, files):
    _, found, table = index.read_text().partition(header + '\n')
    assert found, index
    rows = table.split('\n\n', 1)[0].splitlines()[1:]
    assert len(rows) == len(files), index
    for row, target in zip(rows, sorted(files, key=lambda p: p.name.lstrip('_'))):
        link, description = [cell.strip() for cell in row.strip('|').split('|')]
        assert link == f'[{target.name}]({target.relative_to(index.parent).as_posix()})' and description, row


def test_reader_guides_have_visible_github_outlines():
    support = ROOT / 'support'
    guides = {REPO / 'README.md', ROOT / 'README.md', support / 'README.md',
              support / 'start/README.md', support / 'tests/README.md', support / 'pipeline/README.md'}
    stage_roots = {'🔴00-installation', *(stage.split('/')[0] for stage in STAGES)}
    for path in tracked_paths(ROOT):
        if path.suffix == '.md' and (
            path.relative_to(ROOT).parts[0] in stage_roots or path.is_relative_to(support / 'docs')
            or (path.parent in {support, support / 'config', support / 'pipeline'} and path.name.startswith('00_'))
            or path.is_relative_to(support / 'reproducibility')
        ):
            guides.add(path)

    stage_readmes = {ROOT / stage / 'README.md' for stage in ALL_STAGES}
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
        if guide == ROOT / 'README.md' or guide in stage_readmes:
            assert last_heading == '# 🟥 References', guide
            headings.pop()
        if guide == ROOT / '🔴00-installation/README.md':
            assert headings == [1, 1, 2]
            continue
        if (len(headings) < 2 or headings[0] != 1 or headings.count(1) != 1
                or any(b > a + 1 for a, b in zip(headings, headings[1:]))):
            problems.append(f'{guide.relative_to(REPO)}: heading levels {headings}')
    assert not problems, '\n' + '\n'.join(problems)


def test_slurm_task_parses_arguments_before_opening_a_study(tmp_path):
    script = ROOT / STEP5 / 'code/slurm/04_04_slurm_task.py'
    command = [sys.executable, '-I', '-B', script]
    help_text = subprocess.check_output([*command, '--help'], text=True, cwd=tmp_path)
    assert 'SLURM_ARRAY_TASK_ID' in help_text
    invalid = subprocess.run([*command, 'missing.json', '-1'], cwd=tmp_path, text=True, capture_output=True)
    assert invalid.returncode == 2
    assert 'index must be non-negative' in invalid.stderr
    assert not list(tmp_path.iterdir())


def test_stage_commands_never_load_another_stage():
    """Trace imports and literal script paths through support without importing study commands."""
    extensions = {'.py', '.R', '.sh', '.slurm'}
    owners = {ROOT / stage / 'code': stage for stage in ALL_STAGES}
    sources = {p for p in tracked_paths(ROOT) if p.suffix in extensions and p.is_file()
               and not p.is_relative_to(ROOT / 'legacy') and 'tests' not in p.parts}
    modules = {'.'.join(p.relative_to(ROOT).with_suffix('').parts): p for p in sources if p.suffix == '.py'}
    script_paths = {p.relative_to(ROOT).as_posix(): p for p in sources}
    graph = {}
    for path in sources:
        text = path.read_text()
        edges = {p for key, p in script_paths.items() if key in text}
        if path.suffix == '.py':
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, ast.ImportFrom):
                    base = node.module or ''
                    if node.level:
                        parent = path.parents[node.level - 1].relative_to(ROOT)
                        base = '.'.join((*parent.parts, base)).rstrip('.')
                    names = [base, *(f'{base}.{alias.name}' for alias in node.names)]
                elif isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                    names = [node.value]  # import_module, runpy and python -m
                else:
                    continue
                edges.update(modules[key] for key in names if key in modules)
        graph[path] = edges

    for root, stage in owners.items():
        pending = [p for p in sources if p.is_relative_to(root)]
        visited = set()
        while pending:
            path = pending.pop()
            if path in visited:
                continue
            visited.add(path)
            for target in graph[path]:
                if target.relative_to(ROOT).parts[0].startswith('🔴'):
                    assert target.is_relative_to(ROOT / stage), (stage, path, target)
                pending.append(target)



def test_bids_commands_use_only_numbered_sources(tmp_path, monkeypatch, scan_inputs):
    # Exercise source files with no installed aliases or inherited search paths.
    root = tmp_path / 'checkout with spaces/RS-fMRI+T1'
    for source in tracked_paths(ROOT):
        relative = source.relative_to(ROOT)
        if relative.parts[0] not in {'🔴01-selection', '🔴02-dicom-to-nifti', '🔴03-bids', '🔴04-preprocessing-fMRIPrep', 'support'}:
            continue
        if source.suffix != '.py':
            continue
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

    monkeypatch.delenv('PYTHONPATH', raising=False)
    monkeypatch.setattr(sys, 'path', sys.path.copy())
    study = tmp_path / 'study'
    scan_inputs(study)
    # Load each original file first in a fresh interpreter, before any study command.
    probe = '''
from importlib import import_module
from pathlib import Path
import sys

root = Path(sys.argv[1])
sys.path.insert(0, str(root))
module = import_module(sys.argv[2])
assert Path(module.__file__).resolve() == root.joinpath(*sys.argv[2].split('.')).with_suffix('.py')
'''
    for module in ('🔴04-preprocessing-fMRIPrep.a-preparation.code.internal.metadata._02_27_restore_phase_encoding', '🔴02-dicom-to-nifti.code._02_03_convert_dicom',
                   '🔴03-bids.code.internal._02_25_original_to_bids', '🔴01-selection.code.image_selection._01_06_series_evidence'):
        subprocess.run([sys.executable, '-I', '-B', '-c', probe, root, module], cwd=tmp_path, check=True)
    # Neither selection nor BIDS conversion may import the preparation stage.
    detached = tmp_path / 'preparation'
    (root / '🔴04-preprocessing-fMRIPrep/a-preparation').rename(detached)
    subprocess.run([sys.executable, '-I', root / '🔴01-selection/code/01_00_select_scans.py', study],
                   cwd=tmp_path, check=True)
    command = [sys.executable, '-I', root / '🔴03-bids/code/02_00_prepare_bids.py', study]
    subprocess.run(command, check=True)
    assert list((study / 'Step03_BIDS').glob('sub-*/sub-*_mapping.json'))
    assert not (study / 'Step03_BIDS/sourcedata').exists()
    assert not (study / 'metadata/current.json').exists()
    assert not (study / 'Step04A_preparation/binding').exists()
    detached.rename(root / '🔴04-preprocessing-fMRIPrep/a-preparation')
    prepare = [sys.executable, '-I', root / '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py', study]
    subprocess.run(prepare, check=True)
    assert (study / 'Step04A_preparation/binding/07.binding-receipt.json').is_file()
    assert not (root / '🔴03-bids/dcm2niix').exists()
    assert not any(p.is_symlink() for p in root.rglob('*'))


def test_installation_loads_only_pinned_images(monkeypatch):
    loader = runpy.run_path(str(ROOT / '🔴00-installation/code/00_01_load_images.py'))
    batch = json.loads((ROOT / '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/config/local_batch.seeded.example.json').read_text())
    tags = batch['preprocessing_template']['images']
    pins = batch['pinned_images']
    assert pins == json.loads((ROOT / 'support/config/preprocessing_images.json').read_text())
    xcpd = json.loads((ROOT / STEP5 / 'code/config/xcpd_linc.seeded.example.json').read_text())['image']
    images = {tags['mriqc']: pins['mriqc']}
    pulled = []

    def run(argv, **kwargs):
        if argv[1] == 'pull':
            assert argv[2:4] == ['--platform', 'linux/amd64']
            pulled.append(argv[-1])
            images[argv[-1]] = argv[-1]
        elif argv[1] == 'tag':
            assert argv[-1] not in images
            images[argv[-1]] = argv[-2]
        else:
            assert argv[:3] == ['docker', 'image', 'inspect']
            return subprocess.CompletedProcess(argv, int(argv[-1] not in images))

    def inspect(argv, **kwargs):
        reference = images[argv[-1]]
        other = reference.split('@')[0] + '@sha256:' + '0' * 64
        return json.dumps([dict(RepoDigests=[other, reference], Os='linux', Architecture='amd64')])

    monkeypatch.setattr(subprocess, 'run', run)
    monkeypatch.setattr(subprocess, 'check_output', inspect)
    loader['load_step4']()
    loader['load_step5']()
    assert pulled == [*pins.values(), xcpd]
    assert images[tags['fmriprep']] == pins['fmriprep']
    images[tags['mriqc']] = 'unrelated@sha256:old'
    with pytest.raises(SystemExit, match='expected'):
        loader['load_step4']()
    assert images[tags['mriqc']] == 'unrelated@sha256:old'


def test_setup_never_writes_legacy_paths(tmp_path):
    root = tmp_path / 'checkout'
    for stage in ('🔴00-installation', *STAGES):
        for folder in ('code', 'docs'):
            (root / stage / folder).mkdir(parents=True)
        (root / stage / 'README.md').write_text('test')
    (root / '🔴04-preprocessing-fMRIPrep/README.md').write_text('test')
    setup = runpy.run_path(str(ROOT / '🔴00-installation/code/00_00_check_layout.py'))['setup']
    before = set(root.rglob('*'))
    assert setup(root) == setup(root) == 0
    assert set(root.rglob('*')) == before
    docs = root / '🔴03-bids/docs'
    docs.rmdir()
    docs.touch()
    with pytest.raises(ValueError, match='docs'):
        setup(root)
    docs.unlink()
    docs.mkdir()
    (root / '🔴03-bids/code').rename(root / 'elsewhere')
    (root / '🔴03-bids/code').symlink_to(root / 'elsewhere')
    with pytest.raises(ValueError, match='redirected'):
        setup(root)


def test_numbered_layout_and_current_paths():
    tracked = tracked_paths(ROOT)
    numbered = {f'🔴{number:02d}-{name}' for number, name in enumerate((
        'installation', 'selection', 'dicom-to-nifti', 'bids', 'preprocessing-fMRIPrep',
        'postprocessing-XCP-D', 'archive-merge', 'quality-control', 'export', 'harmonization'))}
    top_level = {p.relative_to(ROOT).parts[0] for p in tracked if p.parent != ROOT}
    assert top_level == numbered | {'support', 'legacy'}
    hub = ROOT / '🔴04-preprocessing-fMRIPrep'
    assert {p.relative_to(hub).parts[0] for p in tracked if p.is_relative_to(hub)} == {
        'README.md', 'a-preparation', 'b-preprocessing'}
    # Dedicated directories are reserved for multi-file implementations and dependencies.
    method_directories = {
        '🔴01-selection': {'image_selection', 'source_qc'},
        '🔴02-dicom-to-nifti': set(), '🔴03-bids': {'optional', 'internal'},
        STEP4A: {'optional', 'internal'},
        STEP4B: {'config', 'optional', 'internal'},
        STEP5: {'config', 'optional', 'internal', 'atlas_bold', 'slurm'},
        STEP6: {'internal'}, STEP7: {'optional', 'internal'}, '🔴08-export': set(),
        '🔴09-harmonization': {'fc_harmonization'},
    }
    for name, script in STAGES.items():
        directory = ROOT / name
        members = {p for p in tracked if p.is_relative_to(directory)}
        stage_items = {'code', 'docs', 'README.md'}
        if name == STEP4B:
            stage_items.add('slurm')
        assert {p.relative_to(directory).parts[0] for p in members} == stage_items
        code, docs = directory / 'code', directory / 'docs'
        assert {p.relative_to(code).parts[0] for p in members
                if p.is_relative_to(code) and p.parent != code} == method_directories[name]
        entry = code / script
        assert entry in members and entry.is_file() and not entry.is_symlink()
        code_guides = {p for p in members if p.is_relative_to(code) and p.suffix == '.md'}
        indexes = {code / 'README.md'}
        if name in SPLIT_INDEX_STAGES:
            indexes.add(code / 'internal/README.md')
            assert {p for p in members if p.parent == code} == {entry, code / 'README.md'}
        assert code_guides == indexes
        assert all(p.parent == docs and p.suffix == '.md' for p in members if p.is_relative_to(docs))
        # Check the committed study sources; optional atlas repositories have
        # their own numbering and are outside the study script inventory.
        guide = docs / entry.with_suffix('.md').name
        assert guide in tracked
        assert '<!-- scripts -->' not in guide.read_text()
        if name == '🔴03-bids':
            assert {p for p in members if p.is_relative_to(code / 'optional')} == {
                code / 'optional/02_01_create_dicom_dir_csv.sh'}
            assert {p for p in members if p.is_relative_to(code / 'internal')} == {
                code / 'internal/README.md', code / 'internal/_02_25_original_to_bids.py'}
        if name == STEP4A:
            assert {p for p in members if p.is_relative_to(code / 'optional')} == {
                code / 'optional/02_19_validate_handoff.py'}
            assert {p for p in members if p.is_relative_to(code / 'internal')} == {
                code / 'internal/README.md',
                code / 'internal/bids_identity/_02_20_bind_images.py',
                code / 'internal/bids_identity/_02_26_bind_pairs.py',
                code / 'internal/metadata/_02_04_insert_philips_slicetiming.py',
                code / 'internal/metadata/_02_27_restore_phase_encoding.py',
                code / 'internal/metadata/_02_28_recover_timing.py',
                code / 'internal/metadata/_02_29_prepare_metadata.py'}
        if name == STEP6:
            assert {p for p in members if p.is_relative_to(code / 'internal')} == {
                code / 'internal/README.md',
                code / 'internal/_06_01_pack.py', code / 'internal/_06_02_merge.py',
                code / 'internal/_06_03_batch.py', code / 'internal/_06_04_subjects.py'}
        if name == STEP7:
            assert {p for p in members if p.is_relative_to(code / 'internal')} == {
                code / 'internal/README.md', code / 'internal/_06_11_cohort_review.py',
                code / 'internal/06_08_mriqc_outliers.R'}
            assert {p for p in members if p.is_relative_to(code / 'optional')} == {
                code / 'optional/imaging/06_01_motion_duration.py',
                code / 'optional/imaging/06_02_summarize_motion_from_confounds.py',
                code / 'optional/imaging/06_03_extract_euler_from_freesurfer.py',
                code / 'optional/imaging/06_04_finalize_inclusion.py',
                code / 'optional/clinical_review/06_05_build_imaging_input.py',
                code / 'optional/clinical_review/06_06_validate_clinical.py',
                code / 'optional/clinical_review/06_07_validate_inclusion.py',
                code / 'optional/clinical_review/06_10_plot_clinical_visits.py',
                code / 'optional/cohort_reports/06_09_make_sample_size_table.py'}
        if name == STEP5:
            assert {p for p in members if p.is_relative_to(code / 'slurm')} == {
                code / 'slurm/04_04_slurm_task.py'}
            assert {p for p in members if p.is_relative_to(code / 'config')} == {
                code / 'config/xcpd_linc.example.json', code / 'config/xcpd_linc.seeded.example.json'}
            assert {p for p in members if p.is_relative_to(code / 'optional')} == {
                code / 'optional/xcpd_integrated_qc/04_01_seeded_xcpd.py',
                code / 'optional/xcpd_integrated_qc/04_06_offload_completed.py',
                code / 'optional/atlas_bold/04_07_atlas_sources.py',
                code / 'optional/atlas_bold/04_08_atlas_catalog.py',
                code / 'optional/atlas_bold/04_09_atlas_inputs.py',
                code / 'optional/atlas_bold/04_11_extract_atlas_signals.py',
                code / 'optional/atlas_bold/04_12_diagnose_coverage.py'}
            assert {p for p in members if p.is_relative_to(code / 'internal')} == {
                code / 'internal/README.md', code / 'internal/atlas_bold/_04_10_atlas_contracts.py',
                code / 'internal/xcpd_integrated_qc/_04_02_run_xcpd.py',
                code / 'internal/xcpd_integrated_qc/_04_03_container_entry.py',
                code / 'internal/xcpd_integrated_qc/_04_05_qc_report.py',
                code / 'internal/xcpd_integrated_qc/_04_17_postprocessing.py'}
        if name == STEP4B:
            assert {p.relative_to(code / 'internal').parts[0] for p in members
                    if p.is_relative_to(code / 'internal')} == {
                        'README.md', 'bids_identity', 'diagnostics', 'sessionwise_preprocessing', 'session_qc'}
            assert {p.relative_to(code / 'optional').parts[0] for p in members
                    if p.is_relative_to(code / 'optional')} == {'diagnostics', 'sessionwise'}
            assert {p.name for p in members if p.parent == directory / 'slurm'} == {
                '03_07_mriqc_participant.slurm', '03_08_mriqc_group.slurm', '03_10_make_bids_filters.py',
                '03_11_run_fmriprep_bids_filter_array_all.sh', '03_13_rerun_fmriprep_bold_create_job_array.sh',
                '03_14_fmriprep_rerun_synflag_array.slurm', '03_15_fmriprep_rerun_nosynflag_array.slurm'}
            landing = directory / 'README.md'
            assert landing in set(local_links(guide))
            for document in (directory / 'README.md', guide):
                # The Step 5 link points to the XCP-D folder, but Step 4B does not run XCP-D.
                text = document.read_text().replace('](../../🔴05-postprocessing-XCP-D/README.md)', ']')
                assert not re.search(r'xcp[\W_]*d', text, re.IGNORECASE), document
        for source in members:
            if source.suffix in {'.py', '.R', '.sh', '.slurm'} or source.name.endswith('_ants_registration'):
                prefixes = ('02', '03') if name.startswith('🔴04-preprocessing-fMRIPrep/') else (script[:2],)
                assert re.match(rf'_?(?:{"|".join(prefixes)})_\d{{2}}_', source.name), source
                if name != STEP4B or source.is_relative_to(code):
                    target_index = code / 'README.md'
                    if name in SPLIT_INDEX_STAGES and source.is_relative_to(code / 'internal'):
                        target_index = code / 'internal/README.md'
                    assert source in set(local_links(target_index)), (source, target_index)
    assert not (ROOT / '01_upstream').exists()
    assert not (ROOT / '02_custom').exists()
    assert not any(p.is_symlink() for p in tracked if p.suffix in {'.py', '.sh', '.slurm', '.R'})
    for removed in ('support/config/legacy-paths.json', 'support/config/stage-paths.json',
                    'support/docs/00_03_installation.md', '🔴01-selection/code/image_selection.example.json',
                    '🔴03-bids/code/post_clinica_qc', '🔴03-bids/docs/02_09_review_historical_clinica.md'):
        assert not (ROOT / removed).exists(), removed
    assert (ROOT / 'legacy/clinica/docs/02_09_review_historical_clinica.md').is_file()
    assert not any(p.is_relative_to(REPO / 'RS-fMRI') for p in tracked_paths(REPO))
    for old in ('00-installation', '01-selection', '02-dicom-to-nifti', '03-bids', '04a-preparation',
                '04b-preprocessing', '05-postprocessing', '06-export', '07-quality-control',
                '08-harmonization', '02-bids', '03-imaging', '03-preprocessing', '04-postprocessing',
                'pipeline', 'stages'):
        assert not (ROOT / old).exists(), old
    assert not any(p.is_symlink() for p in tracked), 'Tracked paths must not provide layout aliases.'
    lock = json.loads((ROOT / 'support/config/upstream.lock.json').read_text())
    module = configparser.ConfigParser()
    module.read(REPO / '.gitmodules')
    assert 'submodule "upstream/ADNI_fMRI_protocol"' not in module
    assert lock['distribution'] == 'integrated-source'
    entries = subprocess.check_output(['git', '-C', str(REPO), 'ls-files', '--stage', '--',
                                      'RS-fMRI+T1/support/' + lock['path'], 'RS-fMRI+T1/🔴05-postprocessing-XCP-D/code/atlas_bold'], text=True).splitlines()
    assert len(entries) > 1
    gitlinks = [entry for entry in entries if entry.startswith('160000 ')]
    assert len(gitlinks) == 4
    assert all('/atlas_bold/01_sources/' in entry for entry in gitlinks)
    assert len(module.sections()) == 5  # SNP and the four optional atlas sources remain submodules.
    cache = ROOT / '🔴05-postprocessing-XCP-D/code/atlas_bold/02_atlases'
    assert all(not path.is_relative_to(cache) for path in tracked)
    subprocess.run(['git', '-C', str(REPO), 'check-ignore', '-q', '--no-index',
                    str(cache / 'templateflow/example.nii.gz')], check=True)


@pytest.fixture(scope='module')
def script_origins():
    config = ROOT / 'support/config'
    baseline = json.loads((config / 'protocol_sources.json').read_text())
    source_layout = runpy.run_path(str(ROOT / 'support/workflow/_protocol_source.py'))['source_layout']
    names = source_layout(ROOT)
    return {p: '🟢' if names.get(p) in baseline['files'] else '🟡' for p in tracked_paths(ROOT)
            if re.match(r'^_?\d\d_\d\d_', p.name) and p.suffix in {'.py', '.R', '.sh', '.slurm', ''}}


def assert_simple_script_tables(index, expected, *, column="Script"):
    """Check each relative filename once across the two-column index tables."""
    text = index.read_text()
    header = rf'^\| {re.escape(column)} \| Description \|\n'
    tables = re.findall(header + r'(\|[^\n]+\|\n(?:\|[^\n]+\|\n?)*)', text, re.M)
    assert tables, index
    found = []
    for table in tables:
        separator, *rows = table.strip().splitlines()
        assert re.fullmatch(r'\|(?:\s*:?-{3,}:?\s*\|){2}', separator), index
        for row in rows:
            match = re.fullmatch(r'\|\s*\[([^]]+)\]\(([^)]+)\)\s*\|\s*([^|]+?)\s*\|', row)
            assert match, (index, row)
            label, target, description = match.groups()
            path = Path(os.path.normpath(index.parent / target))
            assert target == path.relative_to(index.parent).as_posix() and label == path.name and description.strip(), row
            found.append(path)
    assert len(found) == len(set(found)) and set(found) == expected, (index, set(found) ^ expected)
    assert not re.search(r'^#{1,6} .*\[[^]]+\]\([^)]*\.(?:py|sh|slurm)\)', text, re.M), index
    assert '🟢' not in text and '🟡' not in text and 'Origin<br>' not in text, index


def test_step4_relocated_sources_keep_protocol_identity():
    source_layout = runpy.run_path(str(ROOT / 'support/workflow/_protocol_source.py'))['source_layout']
    names = source_layout(ROOT)
    preparation = ROOT / STEP4A / 'code'
    slurm = ROOT / STEP4B / 'slurm'
    volume = ROOT / 'legacy/volume_workflow'
    expected = {
        preparation / 'optional/02_19_validate_handoff.py': 's5c_validate_handoff/run.py',
        preparation / 'internal/bids_identity/_02_20_bind_images.py': 's5d_bids_identity/02_20_bind_images.py',
        preparation / 'internal/bids_identity/_02_26_bind_pairs.py': 's5d_bids_identity/binding.py',
        preparation / 'internal/metadata/_02_04_insert_philips_slicetiming.py': 's4b_slice_timing/insert_philips_slicetiming.py',
        preparation / 'internal/metadata/_02_27_restore_phase_encoding.py': 's4_dcm2niix/phase_encoding.py',
        slurm / '03_07_mriqc_participant.slurm': 's6_mriqc/adni_mriqc.slurm',
        slurm / '03_08_mriqc_group.slurm': 's6_mriqc/mriqc_group.slurm',
        slurm / '03_10_make_bids_filters.py': 's7_fmriprep/make_bids_filters.py',
        slurm / '03_11_run_fmriprep_bids_filter_array_all.sh': 's7_fmriprep/run_fmriprep_bids_filter_array_all.sh',
        slurm / '03_13_rerun_fmriprep_bold_create_job_array.sh': 's7_fmriprep/rerun_fmriprep_bold_create_job_array.sh',
        slurm / '03_14_fmriprep_rerun_synflag_array.slurm': 's7_fmriprep/fmriprep_rerun_synflag_array.slurm',
        slurm / '03_15_fmriprep_rerun_nosynflag_array.slurm': 's7_fmriprep/fmriprep_rerun_nosynflag_array.slurm',
        volume / 'code/03_20_seeded_volume_workflow.py': 's7a_volume_workflow/pipeline_seeded.py',
        volume / 'code/_03_21_volume_workflow.py': 's7a_volume_workflow/pipeline.py',
        volume / 'code/03_22_qc_images.py': 's7a_volume_workflow/qc_images.py',
        volume / 'code/_03_23_audit_outputs.py': 's7a_volume_workflow/audit_outputs.py',
        volume / 'code/_03_24_repair_xcpd_metadata.py': 's7a_volume_workflow/repair_xcpd_metadata.py',
        volume / 'code/config.example.json': 's7a_volume_workflow/config.example.json',
        volume / 'code/config.seeded.example.json': 's7a_volume_workflow/config.seeded.example.json',
        volume / 'docs/03_06_run_volume_profile.md': 's7a_volume_workflow/README.md',
        volume / 'docs/03_07_volume_profile_methods.md': 's7a_volume_workflow/METHODS.md',
        volume / 'docs/03_08_volume_profile_evidence.md': 's7a_volume_workflow/literature.md',
    }
    assert all(path.is_file() and names.get(path) == original for path, original in expected.items())


def test_stage_guides_credit_the_pinned_protocol_and_identify_script_origins(script_origins):
    baseline = json.loads((ROOT / 'support/config/protocol_sources.json').read_text())
    upstream = baseline['upstream_repository'].removesuffix('.git') + '/tree/' + baseline['upstream_commit']
    credited = set()
    for stage in ALL_STAGES:
        directory = ROOT / stage
        code = directory / 'code'
        index = code / 'README.md'
        title, *sections = index.read_text().strip().split('\n\n## 🟩 ')
        assert title == f'# 🟥 Step {STEP_LABELS[stage]} · Scripts' and sections, stage
        for section in sections:
            heading, usage, table = section.split('\n\n', 2)
            assert heading.strip() and re.fullmatch(r'[^\n]+\.', usage), (index, heading)
            column = 'File' if heading == 'Configuration' else 'Script'
            assert table.startswith(f'| {column} | Description |\n'), (index, heading)
        entry = STAGES.get(stage, '00_00_check_layout.py')
        assert sections[0].startswith('Default\n') and f'[{entry}]({entry})' in sections[0], index
        tracked = {p for p in tracked_paths(code) if re.match(r'^_?\d\d_\d\d_', p.name)}
        if stage in SPLIT_INDEX_STAGES:
            internal = {p for p in tracked if p.is_relative_to(code / 'internal')}
            public = {p for p in tracked - internal if not p.is_relative_to(code / 'slurm')}
            assert_simple_script_tables(code / 'README.md', public)
            assert_simple_script_tables(code / 'internal/README.md', internal)
            if stage in (STEP4B, STEP5):
                settings = {p for p in tracked_paths(code / 'config') if p.is_file()}
                if stage == STEP5:
                    settings.update((code / 'atlas_bold').glob('*.json'))
                assert_simple_script_tables(code / 'README.md', settings, column='File')
            links = list(local_links(code / 'README.md'))
            assert code / 'internal/README.md' in links
            assert code / 'README.md' in set(local_links(code / 'internal/README.md'))
            if stage in (STEP4A, STEP6, STEP7):
                _, *groups = (code / 'internal/README.md').read_text().split('\n\n## 🟩 ')
                assert groups
                for group in groups:
                    heading, usage, table = group.split('\n\n', 2)
                    assert heading.strip() and re.fullmatch(r'[^\n]+\.', usage)
                    assert table.startswith('| Script | Description |\n')
            if stage == STEP4B:
                for folder in (directory / 'slurm', ROOT / 'legacy/volume_workflow'):
                    assert folder in links or folder / 'README.md' in links, (code, folder)
            if stage == STEP5:
                assert links.count(code / 'slurm/04_04_slurm_task.py') == 1
        else:
            assert_simple_script_tables(index, tracked)
            if stage == '🔴09-harmonization':
                settings = {code / 'fc_harmonization/requirements.txt', code / 'fc_harmonization.example.json'}
                assert_simple_script_tables(index, settings, column='File')
            for row in index.read_text().splitlines():
                match = re.match(r'^\| \[[^]]+\]\(([^)]+)\) \|', row)
                if not match or code / match[1] not in tracked:
                    continue
                path = code / match[1]
                assert ('[statMIND]' in row) == (script_origins[path] == '🟢'), path
                if stage == '🔴01-selection':
                    assert re.search(r'\[First version\]\(https://github\.com/IDOJI/adni-data-pipeline/blob/'
                                     r'[0-9a-f]{40}/RS-fMRI/[^)]+\.py\)', row), path
        if stage not in STAGES:
            continue
        guide = script_guide(stage)
        if any(script_origins[p] == '🟢' for p in tracked):
            credited.add(stage)
            assert upstream in guide.read_text(), stage
        assert '<!-- scripts -->' not in guide.read_text()
        assert '| Order | Code | Task | Input | Output |' not in guide.read_text()
    assert credited == {'🔴03-bids', '🔴04-preprocessing-fMRIPrep/a-preparation', '🔴04-preprocessing-fMRIPrep/b-preprocessing', '🔴07-quality-control'}


def test_docs_folder_indexes_cover_every_guide():
    tracked = tracked_paths(REPO)
    for folder in [ROOT / stage / 'docs' for stage in (*ALL_STAGES, 'support')] + [REPO / 'SNP/06_docs']:
        index = folder / 'README.md'
        guides = {p for p in tracked if p.parent == folder and p.suffix == '.md' and p != index}
        if folder == ROOT / '🔴00-installation/docs':
            assert not index.exists()
            links = [path for path in local_links(folder.parent / 'README.md') if path.parent == folder]
            assert sorted(links) == sorted(guides)
            continue
        assert index in tracked and not index.is_symlink(), index
        if not folder.is_relative_to(ROOT):
            assert_index_table(index, '| Document | Contents |', guides)
            continue
        page = index.read_text()
        stage = folder.parent.relative_to(ROOT).as_posix()
        assert '\n## ' in page and '\n|' not in page, index
        if stage == '🔴03-bids':
            title, *sections = page.strip().split('\n\n## 🟩 ')
            assert title == '# 🟥 Step 3 · BIDS guides'
            tasks = []
            for section in sections:
                link, description = section.split('\n\n')
                assert re.fullmatch(r'[^\n]+\.', description)
                task = re.fullmatch(r'\[([^\]]+)\]\(([^)]+)\)', link)
                assert task, link
                tasks.append(task.groups())
        else:
            if stage in ALL_STAGES:
                assert f'[Run Step {STEP_LABELS[stage]}](../README.md#run)' in page and '[Scripts](../code/)' in page
            tasks = re.findall(r'^- \[([^\]]+)\]\(([^)]+)\)$', page, re.MULTILINE)
        assert all('.md' not in label for label, _ in tasks), index
        assert sorted(folder / name for _, name in tasks) == sorted(guides), index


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
    for stage in STAGES:
        guide = script_guide(stage)
        # Steps 6 and 7 reuse script numbers, so resolve each diagram against its own stage.
        code = ROOT / stage / 'code'
        scripts = {p.name.lstrip('_')[:5] for p in script_origins if p.is_relative_to(code)}
        classes = {p.name.lstrip('_')[:5]: 'statmind' if origin == '🟢' else 'project'
                   for p, origin in script_origins.items()
                   if p.is_relative_to(code) or p.is_relative_to(ROOT / 'support')}
        if stage == '🔴01-selection':
            diagram = REPO / '.github/diagrams/01_selection.mmd'
            links = set(local_links(ROOT / stage / 'README.md'))
            assert {diagram, diagram.with_suffix('.png')} <= links
            for filename in ('EPI.csv', 'T1.csv', 'MRIQC.csv', 'MAYO_GO2.csv',
                             'MAYO_ADNI3.csv', 'NFQ.csv', 'DELMRSCANS.csv'):
                assert filename in diagram.read_text()
            assert '.mmd' not in guide.read_text() and 'statmind' not in guide.read_text().lower()
            continue
        if stage == '🔴02-dicom-to-nifti':
            assert ROOT / '🔴02-dicom-to-nifti/code/_02_03_convert_dicom.py' in set(local_links(guide))
            continue
        links = set(local_links(guide))
        diagrams = {p for p in links if p.suffix == '.mmd' and '_code_' in p.name}
        if stage == STEP4B:
            for diagram in diagrams:
                png = diagram.with_suffix('.png')
                assert png in links and png.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'), guide
                assert diagram_script_ids(diagram, classes) <= scripts, diagram
            continue
        assert diagrams, guide
        if stage == STEP6:
            # The archive diagram follows the three subcommands of the public entry point.
            diagram, = diagrams
            flow = diagram.read_text()
            assert all(action in flow for action in ('Pack', 'Verify', 'Merge'))
            assert diagram_script_ids(diagram, classes) == {STAGES[stage][:5]}
            assert diagram.with_suffix('.png') in links
            assert diagram.with_suffix('.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
            continue
        if stage == '🔴04-preprocessing-fMRIPrep/a-preparation':
            diagram, = diagrams
            flow = diagram.read_text()
            assert 'BIDS dataset' in flow and 'Ready pairs' in flow and 'Hold for review' in flow
            assert 'Check identity' in flow and 'Recover missing metadata' in flow
            assert flow.count('-->') == 4 and '-.->' not in flow
            assert diagram.with_suffix('.png') in links
            assert diagram.with_suffix('.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
            continue
        if stage == '🔴03-bids':
            diagram, = diagrams
            flow = diagram.read_text()
            assert 'Input --> Convert --> Output' in flow
            assert flow.count('-->') == 2 and '-.->' not in flow
            assert diagram.with_suffix('.png') in links
            continue
        seen = set()
        for diagram in diagrams:
            png = diagram.with_suffix('.png')
            assert png in links and png.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'), guide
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
            prefixes = ('02', '03') if stage == '🔴04-preprocessing-fMRIPrep/a-preparation' else (entry[:2],)
            match = re.fullmatch(rf'(?:{"|".join(prefixes)})_(\d{{2}})_.+\.md', doc.name)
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
        expected = ['"$REPO/RS-fMRI+T1/.venv/bin/python"', f'"$REPO/RS-fMRI+T1/{stage_script}"', '"$ADNI_WORK_DIR"']
        if stage == '🔴06-archive-merge':
            assert f'PYTHON={expected[0]}' in commands.splitlines()
            assert f'ARCHIVE={expected[1]}' in commands.splitlines()
            assert '"$PYTHON" "$ARCHIVE" pack "$SOURCE_STUDY" "$@"' in commands
            actions = re.findall(r'^\s*# "\$PYTHON" "\$ARCHIVE" (\w+)', commands, re.M)
            assert set(actions) == {'pack', 'verify', 'merge'}
        else:
            assert invocations and all(line.split()[:3] == expected for line in invocations), landing

    support = ROOT / 'support'
    common = {p for p in tracked if p.is_relative_to(support) and p.suffix == '.md'
              and ((p.is_relative_to(support / 'docs') and p.name != 'README.md')
                   or p.name.startswith('00_'))}
    for guide in ('config/00_06_versions.md', '00_05_scripts.md', 'pipeline/00_11_troubleshooting.md'):
        assert support / guide in common
    common_numbers = []
    for doc in common:
        match = re.fullmatch(r'00_(\d{2})_.+\.md', doc.name)
        assert match and doc.is_file() and not doc.is_symlink(), doc
        common_numbers.append(match[1])
    assert len(set(common_numbers)) == len(common_numbers), 'Duplicate shared guide number'


def test_document_links_resolve_and_imported_code_hash_is_preserved():
    tracked = tracked_paths(REPO)
    visible = tracked | {parent for path in tracked for parent in path.parents if parent.is_relative_to(REPO)}
    # Resolve links only against tracked documentation.
    directories = [ROOT / name for name in (*STAGES, '🔴00-installation', 'legacy', 'support/docs')]
    files = {path for path in tracked if path.suffix == '.md'
             and any(path.is_relative_to(directory) for directory in directories)}
    files.update(path for path in tracked if path.is_relative_to(ROOT / 'support') and path.suffix == '.md'
                 and path.name.startswith('00_'))
    files.update((REPO / 'README.md', ROOT / 'README.md'))
    for path in files:
        for target in local_links(path):
            assert target in visible and target.exists(), (path, target)
    imported = json.loads((ROOT / 'support/config/imported_sources.json').read_text())['motion_duration_qc']
    assert hashlib.sha256((ROOT / imported['destination']).read_bytes()).hexdigest() == imported['sha256']
    # The external data hierarchy and upstream source schema keep their names.
    assert 'ADNI_DATA/config/' in (ROOT / 'support/docs/00_01_protocol_index.md').read_text()
    assert (ROOT / 'support/pipeline/config/config_adni.yaml').is_file()


def test_local_validation_uses_synthetic_inputs_and_isolates_clinica(tmp_path):
    runner = runpy.run_path(str(REPO / 'tools/verify_local.py'))
    assert runner['MATRIX'] == {'SNP': ('3.10', '3.12'), 'RS-fMRI+T1': ('3.11', '3.12')}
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
    assert calls[0] == ('python', '🔴00-installation/code/00_00_check_layout.py')
    assert calls[1][-3:] == ('requirements.txt', '-r', '🔴09-harmonization/code/fc_harmonization/requirements.txt')
    assert calls[2] == ('python', 'support/workflow/00_03_inspect_pipeline.py', 'doctor')
    assert calls[3] == ('python', '-m', 'pytest', '-q')
    assert calls[4] == ('python', '-m', 'pytest', '-q', 'support/pipeline/utils/tests')
    assert len(calls) == 5
    assert not any('submodule' in args or 'clinica' in ' '.join(args).lower() for args in calls)
    assert not re.search(r'\bclinica\b', (ROOT / '🔴00-installation/README.md').read_text(), re.I)


def test_pytest_and_private_configuration_paths_are_current():
    config = configparser.ConfigParser()
    config.read(ROOT / 'pytest.ini')
    assert config['pytest']['testpaths'] == 'support/tests'
    assert 'provenance' in config['pytest']['norecursedirs'].split()
    for path in ('RS-fMRI+T1/support/config/lab_config.local.yaml',
                 'RS-fMRI+T1/support/config/lab_config.local.json',
                 'RS-fMRI+T1/legacy/clinica/adni_subs.txt',
                 'RS-fMRI/05-postprocessing/code/atlas_bold/02_atlases/example'):
        result = subprocess.run(['git', '-C', str(REPO), 'check-ignore', '--no-index', path], capture_output=True, text=True)
        assert result.returncode == 0, path


def test_protocol_document_links_resolve_to_owned_sources():
    index = ROOT / 'support/docs/00_01_protocol_index.md'
    linked = set(local_links(index))
    for stage in STAGES:
        assert ROOT / stage / 'README.md' in linked
    assert all(path.exists() for path in linked)


@pytest.mark.parametrize('indent', ['', '  '])
def test_step4b_run_block_in_interactive_zsh(tmp_path, indent):
    zsh = shutil.which('zsh')
    if not zsh:
        pytest.skip('Interactive zsh is unavailable')
    stage = ROOT / '🔴04-preprocessing-fMRIPrep/b-preprocessing'
    block = re.search(r'```sh\n(.*?)\n```', (stage / 'README.md').read_text(), re.S)[1]
    study = tmp_path / 'study with spaces'
    study.mkdir()
    command = (block.replace('/path/to/adni-data-pipeline', str(ROOT.parent))
               .replace('/path/to/adni-work', str(study))
               .replace('"$REPO/RS-fMRI+T1/.venv/bin/python"', '"$PYTHON_FOR_TEST"')
               .replace('# set -- "$@" --dry-run', 'set -- "$@" --dry-run'))
    command = '\n'.join(indent + line for line in command.splitlines())
    result = subprocess.run([zsh, '-fic', 'unsetopt interactivecomments\n' + command],
                            env=dict(os.environ, PYTHON_FOR_TEST=sys.executable), cwd=tmp_path,
                            capture_output=True, text=True)
    message = result.stdout + result.stderr
    assert 'command not found: #' not in message
    assert result.returncode != 0 and 'Missing Step 3 input folder' in message, message
    assert str(study / STEP_DEFAULTS['Step03']) in message
    assert 'dataset_description.json' not in message
