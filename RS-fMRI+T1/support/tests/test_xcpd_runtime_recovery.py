import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import pytest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'support/workflow'))
spec=importlib.util.spec_from_file_location('recovery_pipeline',ROOT/'🔴05-postprocessing-XCP-D/code/internal/xcpd_integrated_qc/_04_02_run_xcpd.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)


@pytest.mark.parametrize('oom,tail,expected',[(True,'','container_oom'),(False,'concurrent.futures.process.BrokenProcessPool: failed','broken_process_pool'),(False,'normal registration output',None)])
def test_terminal_worker_monitor_stops_only_confirmed_failures(tmp_path,monkeypatch,oom,tail,expected):
    app=p.Pipeline.__new__(p.Pipeline);app.config_id='synthetic';row={'sub':'sub-ADNI999S9999','ses':'ses-M000','task':'task-rest','run':'','acq':'','dir':'','echo':'','rec':''}
    app.latest=lambda row:(tmp_path,{});app.event=lambda *a,**k:None
    info={'Config':{'Labels':{'adni.config_id':'synthetic','adni.run_key':p.run_key(row)}},'State':{'Running':True,'OOMKilled':oom}}
    monkeypatch.setattr(p,'load_json_command',lambda argv:[info]);calls=[]
    def run(argv,**kw):calls.append(argv);return SimpleNamespace(stdout=tail,stderr='',returncode=0)
    monkeypatch.setattr(p.subprocess,'run',run)
    assert app.detect_terminal_worker_failure('synthetic',row)==expected
    assert bool([x for x in calls if x[:2]==['docker','stop']])==bool(expected)
    assert (tmp_path/'runtime_failure.json').exists()==bool(expected)


def test_monitor_refuses_another_configuration(tmp_path,monkeypatch):
    app=p.Pipeline.__new__(p.Pipeline);app.config_id='expected'
    monkeypatch.setattr(p,'load_json_command',lambda argv:[{'Config':{'Labels':{'adni.config_id':'other'}},'State':{'Running':True,'OOMKilled':True}}])
    monkeypatch.setattr(p.subprocess,'run',lambda *a,**k:pytest.fail('Wrong container must not be stopped'))
    with pytest.raises(ValueError,match='identity differs'):app.detect_terminal_worker_failure('synthetic',{})
