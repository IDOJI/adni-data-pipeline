"""Exercise the aggregate figures without Docker, data access or a display server."""
import importlib.util
from pathlib import Path

from PIL import Image
import pytest


MODULE = Path(__file__).resolve().parents[1] / 'workflow/_pairing_figures.py'
SPEC = importlib.util.spec_from_file_location('pairing_figures', MODULE)
figures = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(figures)


COUNTS = [dict(policy=p, participants=i, longitudinal=i // 2, epis=i * 2, observed_completed=i)
          for i, p in enumerate(figures.POLICIES)]


def test_empty_comparison_keeps_only_retention_and_preserves_prior_results(tmp_path):
    assert figures.render(tmp_path, COUNTS, []) == ['cohort_retention.png']
    assert not (tmp_path / 'paired_sensitivity.png').exists()
    with pytest.raises(FileExistsError):
        figures.render(tmp_path, COUNTS, [])


def test_paired_summaries_use_signed_windows_and_complete_dice_pairs():
    rows = [dict(signed_gap_days=d, mae='0.2', correlation='0.9', reference_dice=.91,
                 alternative_dice=.89 if d < 0 else '')
            for d in (-366, -365, -181, -180, -91, -90, -1, 0, 1, 90, 91, 180, 181, 365, 366)]
    metrics = figures._metrics(rows)
    assert [len(metrics[k]['mae']) for k in sorted(metrics)] == [1, 2, 2, 2, 1, 2, 2, 2, 1]
    assert metrics[3]['dice'] == pytest.approx([-.02, -.02])
    assert 'dice' not in metrics[5] and metrics[5]['correlation'] == [.9, .9]


@pytest.mark.parametrize('dice', ['', .9])
def test_aggregate_pngs_ignore_identifiers_and_allow_missing_dice(tmp_path, dice):
    pairs = [dict(signed_gap_days=d, mae=.002, correlation=.91, reference_dice=.92, alternative_dice=dice,
                  id='synthetic-id') for d in (-45, 17)]
    names = figures.render(tmp_path / 'images', COUNTS, pairs)
    assert names == ['cohort_retention.png', 'paired_sensitivity.png']
    for name in names:
        path = tmp_path / 'images' / name
        with Image.open(path) as img:
            assert img.format == 'PNG' and img.info['dpi'][0] == pytest.approx(300, abs=.1)
            assert 'synthetic-id' not in str(img.info)
            img.verify()
