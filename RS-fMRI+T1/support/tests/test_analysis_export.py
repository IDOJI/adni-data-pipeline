"""Verify the normal export command with signed synthetic imaging derivatives."""
from importlib import import_module
from pathlib import Path
import runpy
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "support/pipeline"))

from support.start._step_paths import postprocessing_pair, processing_path, step_path
from support.start._study import PIPELINE, template
from support.pipeline._shared import finish, sha, snapshot, write
s10 = import_module('🔴05-postprocessing-XCP-D.code.internal.xcpd_integrated_qc._04_02_run_xcpd')
from test_metrics_summary import fixture as metrics_fixture


def study_fixture(tmp, *, approved=True, study=None, plan=None, separate=False):
    labels = ('sub-' + plan['subject'], 'ses-' + plan['session']) if plan else ()
    pair, attempt = metrics_fixture(tmp, *labels)
    meta = s10.load(pair / "pair_metadata.json")
    if plan:
        meta.update(ptid=plan['ptid'], subject=plan['subject'], pair_id=plan['session'], session_scheme='image_ids',
                    epi_image_id=plan['epi_image_id'], mt1_image_id=plan['t1_image_id'],
                    epi_date=plan['date'], mt1_date=plan['t1_date'])
    study = study or tmp / "study with spaces"
    folder = processing_path(study, "Step04B") if separate else study / "03-imaging"
    post = processing_path(study, "Step05") if separate else folder
    case = folder / "cases" / ("I" + meta["epi_image_id"])
    canonical = case / "results" / meta["ptid"] / meta["pair_id"]
    identity = dict(started_at="2000-01-01T00:00:00Z", runner_sha256="0" * 64, image={"resolved": "synthetic"})
    meta.update(execution_session_label=meta["pair_id"] if plan else "M000", delivery_status="processing_complete_QC_pending",
                execution_identity=dict.fromkeys(("mriqc", "fmriprep"), identity))
    s10.save(pair / "pair_metadata.json", meta)
    for stage in ("mriqc", "fmriprep"):
        run = case / "runs" / meta["subject"] / "logs" / f"01_{stage}_sub-{meta['subject']}_ses-{meta['execution_session_label']}" / "run.json"
        s10.save(run, dict(identity, status="execution_completed_QC_required", exit_code=0, input_unchanged=True))
    config = dict(run_id="synthetic", pipeline_version="1", expected_rois={"test": 3}, atlases=["test"],
                  space="MNI", fd_threshold=0.3)
    if plan:
        config = template("xcpd_linc.seeded.example.json")
        config.update(root=str(post), verified_case_archives=True, expected_rois={"test": 3},
                      atlases=["test"], space="MNI")
        if separate:
            config["preprocessing_root"] = str(folder)
        s10.save(post / "xcpd.json", config)
        config = dict(config, repo=str(PIPELINE))
    cid = config["run_id"] + "-" + s10.digest(config)[:12]
    pre = s10.load(pair / "s10/cfg/pre_qc.json")
    row, = pre["rows"]
    if plan:
        s10.save(post / "postprocessing" / cid / "configuration.json", dict(config, _config_id=cid))
        pre['config_id'] = cid
        row.update(avg_euler=-20, site='999', fd_over_0p5_proportion=.02,
                   source_pair=str(folder / 'results' / meta['ptid'] / meta['pair_id']))
    stem = f"{row['sub']}_{row['ses']}"
    head = stem + "_" + row["task"]
    stage = pair / "s10" / cid
    path = stage / "runs" / s10.run_key(row) / "attempt-001"
    path.parent.mkdir(parents=True)
    attempt.rename(path)
    derivatives = path / "derivatives"
    func = next(derivatives.glob("sub-*/ses-*/func"))
    conf = pair / "fmriprep" / row["sub"] / row["ses"] / "func" / (head + "_desc-confounds_timeseries.tsv")
    conf.parent.mkdir(parents=True)
    conf.write_text("framewise_displacement\tdvars\tstd_dvars\n"
                    "n/a\tn/a\tn/a\n0.1\t1\t1\n0.6\t2\t2\n0.2\t1\t1\n0.1\t1\t1\n")
    row.update({k: meta[k] for k in ("ptid", "pair_id", "epi_date", "mt1_date", "epi_image_id", "mt1_image_id")})
    archived = Path("/retired/host") / conf.relative_to(pair)
    row.update(config_id=cid, freesurfer_subject=stem, source_confounds_file=str(archived),
               input_files={str(archived): sha(conf)})
    for mod, subdir, prefix in (("T1w", "anat", stem), ("bold", "func", head)):
        s10.save(pair / "mriqc" / row["sub"] / row["ses"] / subdir / (prefix + "_" + mod + ".json"), {"efc": 0.5})
    (func / (head + "_motion.tsv")).write_text("framewise_displacement\n0.1\n0.6\n0.2\n0.1\n")
    (func / (head + "_outliers.tsv")).write_text("framewise_displacement\tdenoising\n0\t0\n1\t1\n0\t0\n0\t0\n")
    (func / (head + "_desc-preproc_design.tsv")).write_text("trans_x\n0\n1\n2\n3\n")
    (func / (head + "_space-MNI_desc-linc_qc.tsv")).write_text("mean_fd\n0.25\n")
    prefix = func / (head + "_space-MNI_atlas-test_stat-")
    labels = ["ROI_B", "ROI_A", "ROI_missing"]
    ts = pd.DataFrame([[.1, 4, np.nan], [.2, -2, np.nan], [.8, .5, np.nan]], columns=labels)
    fc = Path(str(prefix) + "pearsoncorrelation_relmat.tsv")
    ts.to_csv(str(prefix) + "mean_timeseries.tsv", sep="\t", na_rep="n/a", index=False)
    ts.corr().to_csv(fc, sep="\t", index_label="Node", na_rep="n/a")
    pd.DataFrame({"coverage": [1, 0.8, 0]}, index=labels).to_csv(
        str(prefix) + "coverage_bold.tsv", sep="\t", index_label="Node")
    for metric in ("alff", "reho"):
        ts.iloc[:1].to_csv(str(prefix) + metric + "_bold.tsv", sep="\t", na_rep="n/a", index=False)
    atlas = derivatives / "sourcedata/atlases/tpl-MNI/tpl-MNI_atlas-test_dseg.tsv"
    atlas.parent.mkdir(parents=True)
    atlas.write_text("index\tname\n1\tROI_A\n2\tROI_B\n3\tROI_missing\n")
    s10.save(stage / "configuration.json", dict(config, _config_id=cid))
    s10.save(stage / "provenance.json", {"repo_commit": "a" * 40})
    s10.save(stage / "pre_qc.json", pre)
    s10.save(path / "execution.json", dict(status="success", row=row, exit_code=0, input_unchanged=True, config_id=cid))
    validation = {k: row[k] for k in s10.KEYS}
    validation.update(config_id=cid, xcpd_status="success", functional_outputs_valid=True, n_original_volumes=5,
                      n_removed_dummy_volumes=1, n_censored_volumes=1, n_remaining_volumes=3, tr=3.0,
                      remaining_duration_sec=9.0, xcpd_qc_status="review_required")
    s10.save(path / "output_validation.json", validation)
    s10.save(path / "output_manifest.json",
             {str(p.relative_to(derivatives)): sha(p) for p in derivatives.rglob("*") if p.is_file()})
    evidence = {str(p.relative_to(pair)): sha(p) for p in [stage / "pre_qc.json", *path.glob("*.json")]}
    entry = dict(validation, xcpd_attempt=str(Path("/retired/host") / path.relative_to(pair)))
    if plan:
        entry = {k: {**row, **validation}[k] for k in (*s10.KEYS, 'pre_xcpd_qc_status', 'xcpd_status',
                                                       'functional_outputs_valid')}
        entry['xcpd_attempt'] = str(postprocessing_pair(post, Path(row['source_pair'])) / path.relative_to(pair))
    s10.save(stage / "archive_ready.json", dict(status="postprocessing_complete_final_QC_pending",
             config_id=cid, subject=meta["subject"], runs=[entry], evidence=evidence))
    canonical.parent.mkdir(parents=True)
    pair.rename(canonical)
    if separate:
        target = postprocessing_pair(post, canonical)
        target.mkdir(parents=True)
        (canonical / 's10').rename(target / 's10')
    link = folder / "results" / meta["ptid"] / meta["pair_id"]
    link.parent.mkdir(parents=True)
    link.symlink_to(canonical, target_is_directory=True)
    s10.save(post / "processed-pairs.json", {"config_id": cid, "pairs": [str(link)]})
    target = study / "Step08_export/analysis" / cid / "tsv" / meta["ptid"] / meta["pair_id"]
    if approved:
        approve(study)
    return study, target, postprocessing_pair(post, canonical) / fc.relative_to(pair)


def approve(study, eligibility='eligible'):
    folder = study / '03-imaging'
    receipt, = (folder / 'cases').glob('*/results/*/*/s10/*/archive_ready.json')
    stage = receipt.parent
    pre = s10.load(stage / 'pre_qc.json')['rows'][0]
    entry = s10.load(stage / 'archive_ready.json')['runs'][0]
    row = {**pre, **entry, 'final_qc_status': 'include', 'final_include': True}
    final = folder / 'postprocessing' / stage.name / 'finalizations/synthetic'
    final.mkdir(parents=True)
    master, included = final / 'final_qc_master.tsv', final / 'final_included_runs.tsv'
    for path in (master, included):
        write(path, [row])
    s10.save(final / 'summary.json', dict(cohort_finalization_deferred=False, runs=1,
                                           counts={'final_qc_status': {'include': 1}}))
    s10.save(folder / 'finalization.json', dict(final_qc=str(master), sha256=sha(master)))
    clinical, inclusion = folder / 'clinical', folder / 'inclusion'
    clinical.mkdir()
    inclusion.mkdir()
    finish(clinical, 'clinical_validation_v2', snapshot([included]), {})
    write(inclusion / 'inclusion_audit.tsv', [dict(row, PTID=pre['ptid'], IMAGE_ID=pre['epi_image_id'],
          MRI_STUDY_DATE=pre['epi_date'], SOURCE_MODALITY='EPI', SOURCE_QC_STATUS='pass',
          CLINICAL_STATUS='pass', INCLUSION_STATUS=eligibility)])
    finish(inclusion, 'final_inclusion_validation_v1', snapshot([clinical / 'artifact.json']), {})


def export(study, *options):
    return subprocess.run([sys.executable, ROOT / "🔴08-export/code/05_00_export.py", study, *options],
                          text=True, capture_output=True)


def test_export_checks_review_directory_before_registering_output(tmp_path):
    study, _, original = study_fixture(tmp_path)
    review = step_path(study, 'Step07')
    output = study / 'Custom export'
    result = export(study, '--review-dir', study / 'Different review', '--step-dir', output)
    assert result.returncode != 0 and '--review-dir' in result.stderr and str(review) in result.stderr
    assert not output.exists() and step_path(study, 'Step08') != output

    result = export(study, '--review-dir', review, '--step-dir', output)
    assert result.returncode == 0, result.stderr
    matrix, = output.rglob('fc.tsv')
    assert sha(matrix) == sha(original)


def test_step8_terminal_verifies_export_and_retry(tmp_path, monkeypatch, capsys):
    pytest.importorskip("rich")
    study, target, _ = study_fixture(tmp_path)
    script = ROOT / "🔴08-export/code/05_00_export.py"
    monkeypatch.setattr(sys, "argv", [str(script), str(study)])
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    monkeypatch.setenv("TERM", "xterm-256color")
    runpy.run_path(str(script), run_name="__main__")
    text = capsys.readouterr().out
    assert "ADNI Pipeline | Step 08" in text and "Reviewed 1" in text and "Eligible 1" in text
    assert text.index("1/1 pairs (100%)") < text.index("Export verified and saved") < text.index("Success")
    assert str(target.parent.parent) in text
    runpy.run_path(str(script), run_name="__main__")
    text = capsys.readouterr().out
    assert "Rechecking existing exports" in text and "Existing export verified" in text
    matrix, = target.glob("*/atlas-*/fc.tsv")
    matrix.write_text("local edit")
    with pytest.raises(SystemExit, match="1"):
        runpy.run_path(str(script), run_name="__main__")
    text = capsys.readouterr().out
    assert "Failed" in text and "Success" not in text and "Saved to" not in text
    assert matrix.read_text() == "local edit"


def test_export_preserves_frame_ids_missing_values_and_matrix(tmp_path):
    study, target, original = study_fixture(tmp_path)
    result = export(study)
    assert result.returncode == 0, result.stderr
    fc, = target.glob("*/atlas-*/fc.tsv")
    assert sha(fc) == sha(original)
    frames = pd.read_csv(fc.parent.parent / "volume_qc.tsv", sep="\t", na_values=["n/a"])
    assert frames.is_dummy.tolist() == [True, False, False, False, False]
    assert frames.is_retained.tolist() == [False, True, False, True, True]
    assert frames.loc[frames.is_retained, "retained_row_1based"].tolist() == [1, 2, 3]
    ts = pd.read_csv(fc.parent / "roi_timeseries.tsv", sep="\t", na_values=["n/a"])
    assert ts.volume_1based.tolist() == [2, 4, 5]
    assert ts.time_sec.tolist() == [3., 9., 12.]
    assert ts.ROI_missing.isna().all()
    roi = pd.read_csv(fc.parent / "roi_features.tsv", sep="\t")
    assert roi.name.tolist() == ["ROI_B", "ROI_A", "ROI_missing"]
    assert roi["index"].tolist() == [2, 1, 3]
    assert "already_exported" in export(study).stdout
    fc.write_text("local edit")
    assert export(study).returncode != 0
    assert fc.read_text() == "local edit"


def test_changed_derivative_is_not_published(tmp_path):
    study, target, original = study_fixture(tmp_path)
    original.write_text("changed source")
    result = export(study)
    assert result.returncode != 0 and "Source changed" in result.stderr
    assert not target.exists()


def test_pre_qc_failure_cannot_be_exported_even_with_old_approval(tmp_path):
    study, target, original = study_fixture(tmp_path)
    stage = next((study / "03-imaging/cases").glob("*/results/*/*/s10/synthetic-*"))
    pre_file, ready_file = stage / "pre_qc.json", stage / "archive_ready.json"
    pre, ready = s10.load(pre_file), s10.load(ready_file)
    pre["rows"][0]["pre_xcpd_qc_status"] = "fail"
    s10.save(pre_file, pre)
    ready["runs"] = [{k: pre["rows"][0][k] for k in s10.KEYS}]
    ready["runs"][0]["xcpd_status"] = "skipped_pre_qc_fail"
    pre_key = next(key for key in ready["evidence"] if key.endswith("/pre_qc.json"))
    ready["evidence"] = {pre_key: sha(pre_file)}
    s10.save(ready_file, ready)
    original.unlink()
    result = export(study)
    assert result.returncode != 0
    assert not target.exists()


def test_missing_or_pending_review_never_exports(tmp_path):
    study, target, _ = study_fixture(tmp_path, approved=False)
    result = export(study)
    assert result.returncode != 0 and 'Step 7' in result.stderr
    approve(study, 'pending')
    result = export(study)
    assert result.returncode != 0 and 'No runs passed' in result.stderr
    assert not target.exists()


def test_changed_eligibility_or_included_run_list_stops_export(tmp_path):
    study, target, _ = study_fixture(tmp_path)
    folder = study / '03-imaging'
    for path in (folder / 'inclusion/inclusion_audit.tsv',
                 next(folder.glob('postprocessing/*/finalizations/*/final_included_runs.tsv'))):
        original = path.read_bytes()
        path.write_bytes(original + b'\n')
        assert export(study).returncode != 0
        assert not target.exists()
        path.write_bytes(original)
