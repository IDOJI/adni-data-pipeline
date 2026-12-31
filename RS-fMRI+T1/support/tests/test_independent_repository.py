"""Check the CPU quota and the repository-owned session environment."""
from importlib import import_module
import importlib.util
import json
from pathlib import Path
import sys

LAB = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(LAB))
cpu_budget = import_module('support.workflow._00_10_cpu_budget')


def test_cpu_quota_targets_only_known_imaging_names():
    calls = []
    def runner(args, **kwargs):
        calls.append(args)
        if args[1]=='ps':return 'one two'
        if args[1]=='inspect':return json.dumps([
            {'Id':'one', 'Name':'/statmind-fmriprep-ADNI999S9999-M000', 'HostConfig':{'NanoCpus':4_000_000_000}, 'State':{'StartedAt':'fixed'}},
            {'Id':'two', 'Name':'/unrelated-web-service', 'HostConfig':{'NanoCpus':0}, 'State':{'StartedAt':'fixed'}}])
        return 'one'
    rows = cpu_budget.reconcile(1.5, runner)
    assert len(rows)==1 and rows[0]['cpus']==1.5
    assert [x for x in calls if x[1]=='update']==[['docker','update','--cpus','1.5','one']]
    assert not any('stop' in c or 'restart' in c for c in calls)


def test_adapter_uses_environment_inside_owned_repository():
    path = LAB/'🔴04-preprocessing-fMRIPrep/b-preprocessing/code/internal/sessionwise_preprocessing/_03_04_run_session.py'
    spec = importlib.util.spec_from_file_location('independent_adapter',path)
    adapter = importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter)
    env = adapter.environment()
    assert env['PATH'].split(':')[0]==str(LAB/'.venv/bin')
    assert env['R_LIBS_USER']==str(LAB/'.R-library')
