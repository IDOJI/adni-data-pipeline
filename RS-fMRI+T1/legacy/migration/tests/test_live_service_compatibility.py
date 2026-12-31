"""Live cutover contracts using synthetic state and no imaging containers."""
from importlib import import_module
import importlib.util
import json
from pathlib import Path
import sys
import pytest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
live = import_module('legacy.migration.code._00_18_live_services')

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def test_compatibility_deployment_rejects_changed_scientific_config(tmp_path):
    cfg=tmp_path/'config.json';cfg.write_text('{}');dep=tmp_path/'deployment.json';dep.write_text(json.dumps({'xcpd_config_sha256':'different'}))
    with pytest.raises(ValueError,match='configuration changed'):live.verify_deployment(dep,cfg)


def compatibility_fixture(tmp_path):
    p=load('fixture_pipeline',ROOT/'🔴05-postprocessing-XCP-D/code/internal/xcpd_integrated_qc/_04_02_run_xcpd.py')
    cfg=p.load(ROOT/'🔴05-postprocessing-XCP-D/code/xcpd_linc.example.json');cfg.update(root=str(tmp_path),repo=str(p.DEFAULT_UPSTREAM))
    cp=tmp_path/'cfg.json';p.save(cp,cfg);cid=cfg['run_id']+'-'+p.digest(cfg)[:12]
    hub=tmp_path/'postprocessing'/cid;p.save(hub/'configuration.json',{**cfg,'_config_id':cid})
    (tmp_path/'continuous5').mkdir();p.save(tmp_path/'continuous5/settings.json',{'target_concurrency':5,'global_compute_limit':5})
    dep={'root':str(tmp_path),'xcpd_config_sha256':live.sha(cp),'legacy_sources_sha256':{},'xcpd_config_id':cid,'active_xcpd':{}}
    dp=tmp_path/'deployment.json';p.save(dp,dep)
    return live.pipeline(cp,dp),cp,dp


def test_live_deployment_preserves_configuration_and_result_identity(tmp_path):
    app,cp,dp=compatibility_fixture(tmp_path);before=cp.read_bytes()
    assert app.config_id==json.loads((app.hub/'configuration.json').read_text())['_config_id']
    assert cp.read_bytes()==before
    row=dict(sub='sub-ADNI999S9999',ses='ses-M000',task='task-rest',run='',acq='',dir='',echo='',rec='',source_pair=str(tmp_path/'pair'))
    attempt=app.attempt_root(row)/'attempt-001';attempt.mkdir(parents=True)
    (attempt/'execution.json').write_text(json.dumps({'status':'success'}))
    (attempt/'output_manifest.json').write_text('{}')
    (attempt/'output_validation.json').write_text(json.dumps({'xcpd_status':'success','functional_outputs_valid':True}))
    execution=(attempt/'execution.json').read_bytes()
    app.run_one(row)
    assert (attempt/'execution.json').read_bytes()==execution
    assert len(list(app.attempt_root(row).glob('attempt-*')))==1


def test_running_legacy_attempt_delegates_only_to_frozen_completion_source(tmp_path):
    from types import SimpleNamespace
    app,cp,dp=compatibility_fixture(tmp_path)
    row=dict(sub='sub-ADNI999S9999',ses='ses-M000',task='task-rest',run='',acq='',dir='',echo='',rec='',source_pair=str(tmp_path/'pair'))
    attempt=app.attempt_root(row)/'attempt-001';attempt.mkdir(parents=True)
    record={'status':'running','container':'existing-container','pipeline_sha256':'original-code'}
    (attempt/'execution.json').write_text(json.dumps(record));before=(attempt/'execution.json').read_bytes()
    app.deployment.update(active_xcpd={'existing-container':{'pipeline_sha256':'original-code','container_id':'same-id'}},legacy_xcpd=str(tmp_path/'frozen'))
    calls=[];app.legacy=SimpleNamespace(run_one=lambda r,force_retry:calls.append((r,force_retry)))
    app.run_one(row)
    assert calls==[(row,False)] and (attempt/'execution.json').read_bytes()==before
    record['pipeline_sha256']='wrong-code';(attempt/'execution.json').write_text(json.dumps(record))
    with pytest.raises(ValueError,match='identity changed'):app.run_one(row)


def test_override_changes_only_execution_resources_and_records_provenance(tmp_path):
    p=load('recovery_pipeline',ROOT/'🔴05-postprocessing-XCP-D/code/internal/xcpd_integrated_qc/_04_02_run_xcpd.py')
    cfg=p.load(ROOT/'🔴05-postprocessing-XCP-D/code/xcpd_linc.example.json');cfg.update(root=str(tmp_path),_config_id='unchanged')
    before=json.loads(json.dumps(cfg));attempt=tmp_path/'attempt';attempt.mkdir()
    row={'sub':'sub-ADNI999S9999','ses':'ses-M000','task':'task-rest','run':'','acq':'','dir':'','echo':'','rec':'','source_pair':str(tmp_path/'pair')}
    override={'resources':{'cpus':2,'omp_nthreads':1,'mem_mb':12000,'docker_memory':'16g'}}
    original=p.command(cfg,row,attempt,'synthetic');wrapped=live.execution_command_builder(p.command,override,'unchanged');new=wrapped(cfg,row,attempt,'synthetic')
    assert new[new.index('--memory')+1]=='16g' and new[new.index('--nprocs')+1]=='2'
    assert new[new.index('--mem-mb')+1]=='12000' and new[new.index('--omp-nthreads')+1]=='1'
    # Replacing only the resource tokens restores the exact original command.
    for flag in ['--memory','--nprocs','--mem-mb','--omp-nthreads','--cpus']:
        new[new.index(flag)+1]=original[original.index(flag)+1]
    for prefix in ['OMP_NUM_THREADS=','ITK_GLOBAL_DEFAULT_NUMBER_OF_THREADS=']:
        i=next(i for i,x in enumerate(new) if x.startswith(prefix));new[i]=next(x for x in original if x.startswith(prefix))
    assert new==original and cfg==before
    evidence=json.loads((attempt/'execution_environment.json').read_text())
    assert evidence['effective_resources']==override['resources'] and evidence['config_id']=='unchanged'


def test_scientific_override_is_rejected():
    with pytest.raises(ValueError,match='Only execution'):
        live.execution_command_builder(None,{'fd_threshold':.5},'id')


@pytest.mark.parametrize('memory,count,expected',[('8g',1,[False,True]),('8g',2,[False]),('16g',1,[False])])
def test_resource_revision_retry_is_bounded(tmp_path,monkeypatch,memory,count,expected):
    app,cp,dp=compatibility_fixture(tmp_path)
    app.deployment['xcpd_execution_override']={'resources':{'docker_memory':'16g'}}
    row={'sub':'sub-ADNI999S9999','ses':'ses-M000','task':'task-rest','run':'','acq':'','dir':'','echo':'','rec':'','source_pair':str(tmp_path/'pair')}
    for number in range(1,count+1):
        directory=app.attempt_root(row)/f'attempt-{number:03}';directory.mkdir(parents=True)
        (directory/'execution.json').write_text(json.dumps({'status':'failed','command':['docker','--memory',memory]}))
    calls=[]
    monkeypatch.setattr(type(app).__mro__[1],'run_one',lambda self,row,force_retry=False:calls.append(force_retry))
    app.run_one(row)
    assert calls==expected
