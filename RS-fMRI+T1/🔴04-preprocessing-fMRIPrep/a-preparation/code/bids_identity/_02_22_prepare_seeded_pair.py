"""Keep the exact-pair gates and use fixed seeds only in a newly prepared runtime."""
from pathlib import Path
import sys
import yaml

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from support.workflow import _seed_policy as seed_policy

base = seed_policy.load_backend(Path(__file__).with_name('_02_21_prepare_pair.py'), 'seeded_pair_gate')
original_prepare, original_dispatch = base.prepare, base.dispatch


def backend():
    return seed_policy.load_backend(Path(__file__).resolve().parents[4] / '🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/_03_03_run_seeded_session.py',
                                    'guarded_seeded_session')


def prepare(receipt, epi_key, runtime, template):
    seed_policy.require(yaml.safe_load(Path(template).read_text()))
    return original_prepare(receipt, epi_key, runtime, template)


def dispatch(config, action, stage=None):
    seed_policy.require(yaml.safe_load(Path(config).read_text()))
    return original_dispatch(config, action, stage)


base.backend, base.prepare, base.dispatch = backend, prepare, dispatch


def __getattr__(name):
    return getattr(base, name)


if __name__ == '__main__':
    base.main()
