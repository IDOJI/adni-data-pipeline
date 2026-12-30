"""Numerical differences and execution identity checks."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
from importlib import import_module

import yaml

import nibabel as nib
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
KIT=ROOT/'support/reproducibility'


def mod(name):
    spec=importlib.util.spec_from_file_location('repro_test_'+name,KIT/(name+'.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def test_manual_publication_requires_completed_pair(tmp_path, scan_inputs):
    study = tmp_path / 'study'
    scan_inputs(study)
    for stage in ('🔴01-selection/code/01_00_select_scans.py',
                  '🔴03-bids/code/02_00_prepare_bids.py',
                  '🔴04-preprocessing-fMRIPrep/a-preparation/code/03_00_prepare.py'):
        subprocess.run([sys.executable, ROOT / stage, study], check=True)
    binding = study / 'Step04A_preparation/binding'
    plan = json.loads((binding / '05.execution-plans.json').read_text())[0]
    template = json.loads((ROOT / '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/local_batch.seeded.example.json').read_text())['preprocessing_template']
    (tmp_path / 'license.txt').write_text('Synthetic fixture')
    template['freesurfer_license'] = str(tmp_path / 'license.txt')
    config = tmp_path / 'template.yaml'
    config.write_text(yaml.safe_dump(template))
    guard = import_module('🔴04-preprocessing-fMRIPrep.b-preprocessing.code.bids_identity._02_22_prepare_seeded_pair')
    guard.prepare(binding / '07.binding-receipt.json', plan['epi_key'], tmp_path / 'pair', config)
    publisher = ROOT / '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_06_publish_pairs.py'
    result = subprocess.run([sys.executable, str(publisher), '--root', str(tmp_path)], capture_output=True, text=True)
    assert result.returncode != 0 and 'Complete mriqc successfully' in result.stderr
    assert not (tmp_path / 'runs').exists()
    assert not (tmp_path / 'results').exists()


def test_voxel_tolerances_grid_masks_and_missingness(tmp_path):
    compare=mod('00_23_compare_outputs');a=tmp_path/'a.nii.gz';b=tmp_path/'b.nii.gz'
    nib.save(nib.Nifti1Image(np.ones((2,2,2),np.float32),np.eye(4)),a)
    nib.save(nib.Nifti1Image(np.ones((2,2,2),np.float32)+1e-6,np.eye(4)),b)
    assert compare.compare_image(a,b,1e-5,0)['status']=='within_tolerance'
    assert compare.compare_image(a,b,0,0)['status']=='fail'
    shifted=np.eye(4);shifted[0,3]=1
    nib.save(nib.Nifti1Image(np.ones((2,2,2),np.float32),shifted),b)
    assert compare.compare_image(a,b,1,1)['status']=='fail'
    assert compare.numeric(np.array([np.nan,1]),np.array([1,np.nan]),1,1)['status']=='fail'
    a=tmp_path/'a_mask.nii.gz';b=tmp_path/'b_mask.nii.gz'
    nib.save(nib.Nifti1Image(np.ones((2,2,2),np.float32),np.eye(4)),a)
    nib.save(nib.Nifti1Image(np.zeros((2,2,2),np.float32),np.eye(4)),b)
    assert compare.compare_image(a,b,10,10)['status']=='fail'


def test_text_identity_and_row_order_are_not_normalized(tmp_path):
    compare=mod('00_23_compare_outputs');a=tmp_path/'a.tsv';b=tmp_path/'b.tsv'
    a.write_text('participant_id\tvalue\n001\t1\n002\t2\n')
    b.write_text('participant_id\tvalue\n1\t1\n2\t2\n')
    assert compare.compare_table(a,b,1,1)['status']=='fail'
    b.write_text('participant_id\tvalue\n002\t2\n001\t1\n')
    assert compare.compare_table(a,b,1,1)['status']=='fail'


def test_comparison_cannot_pass_without_products_or_matching_identity(tmp_path):
    compare=mod('00_23_compare_outputs');a=tmp_path/'a';b=tmp_path/'b';a.mkdir();b.mkdir()
    assert compare.compare(a,b)['status']=='FAIL'
    for p in [a,b]:(p/'comparison_identity.json').write_text('{}')
    assert compare.compare(a,b)['status']=='FAIL'
    for p in [a,b]:(p/'values.tsv').write_text('v\n1\n')
    assert compare.compare(a,b,patterns=['values.tsv'])['status']=='FAIL'  # Incomplete executions cannot pass
    (b/'comparison_identity.json').write_text('{"image":"different"}')
    assert compare.compare(a,b,patterns=['values.tsv'])['status']=='FAIL'


def test_public_comparison_checks_completion_input_hashes_and_actual_argv(tmp_path):
    # Unit-test evidence only, not an imaging execution record.
    compare=mod('00_23_compare_outputs');roots=[tmp_path/'a',tmp_path/'b']
    images={name:name+'@sha256:synthetic-test' for name in ('mriqc','fmriprep','xcpd')}
    for root in roots:
        root.mkdir();(root/'input.txt').write_text('synthetic-input')
        compare.write_json(root/'comparison_identity.json',dict(images=images))
        compare.write_json(root/'input_manifest.json',{'sha256':{'input.txt':compare.sha(root/'input.txt')}})
        for stage,image in images.items():
            compare.write_json(root/'logs'/(stage+'_execution.json'),dict(status='success',returncode=0,repo_digests=[image],command=['docker','run',image,'/input','/out','participant']))
        compare.write_json(root/'xcpd/output_validation.json',dict(functional_outputs_valid=True))
        (root/'values.tsv').write_text('v\n1\n')
    a,b=roots
    assert compare.compare(a,b,patterns=['values.tsv'])['status']=='PASS'
    p=b/'logs/xcpd_execution.json';record=json.loads(p.read_text());record['command']+=['--nuisance-regressors','different'];compare.write_json(p,record)
    assert compare.compare(a,b,patterns=['values.tsv'])['status']=='FAIL'
    shutil.copyfile(a/'logs/xcpd_execution.json',p)
    (b/'input.txt').write_text('mutated')
    assert compare.compare(a,b,patterns=['values.tsv'])['status']=='FAIL'
