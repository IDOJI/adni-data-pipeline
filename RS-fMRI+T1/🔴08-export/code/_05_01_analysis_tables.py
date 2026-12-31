"""Export only clinically eligible runs after pooled or single-study imaging QC."""
from importlib import import_module
from pathlib import Path
import csv
import json
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from support.pipeline._shared import sha, unchanged
from support.pipeline._export_selection import eligible_runs, export_bids
from support.pipeline._session_mapping import mapped_pair, session_index
from support.pipeline._completed_pair import verify_completed_pair
from support.pipeline import _xcpd_contract as s10
_summarize_scans = import_module('🔴08-export.code._05_03_summarize_scans')
Row = _summarize_scans.Row
freesurfer = _summarize_scans.freesurfer

SCHEMA = 1


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_tsv(path, labelled_rows=False):
    with path.open(newline="", encoding="utf-8") as stream:
        fields = next(csv.reader(stream, delimiter="\t"), [])
    require(fields and len(fields) == len(set(fields)), f"Missing or duplicate columns in {path.name}")
    dtype = {fields[0]: str} if labelled_rows else None
    return pd.read_csv(path, sep="\t", dtype=dtype, keep_default_na=False,
                       na_values=["n/a", "NA", "NaN", ""], float_precision="round_trip")


def record_source(pair, sources, path, expected=None):
    require(path.resolve().is_relative_to(pair), f"Source escapes the verified pair: {path}")
    name = path.relative_to(pair).as_posix()
    digest = sha(path)
    require(expected is None or digest == expected, f"Source changed: {name}")
    require(sources.setdefault(name, digest) == digest, f"Source changed during export: {name}")
    return path


def verify_hashes(root, hashes, *, post=None):
    for name, digest in hashes.items():
        base = post if post is not None and name.startswith('s10/') else root
        path = base / name
        require(path.resolve().is_relative_to(base) and sha(path) == digest, f"File changed: {path}")


def volume_tables(validation, confounds, motion, censor, design):
    n, dummy, censored, retained = (validation[k] for k in (
        "n_original_volumes", "n_removed_dummy_volumes", "n_censored_volumes", "n_remaining_volumes"))
    tr = validation["tr"]
    require(min(dummy, censored) >= 0 and retained > 0 and dummy + censored + retained == n
            and np.isfinite(tr) and tr > 0, "Invalid original/dummy/censor/retained counts or TR")
    require(len(confounds) == n and all(len(table) == n - dummy for table in (motion, censor, design)),
            "Volume counts differ from the validated XCP-D run")
    fd = "framewise_displacement"
    flags = "denoising" if "denoising" in censor else fd
    require(fd in censor and censor.isin([0, 1]).all().all() and int(censor[flags].sum()) == censored
            and (censor[flags] >= censor[fd]).all(), "Censor mask differs from the validated XCP-D run")
    volume = np.arange(1, n + 1)
    keep = np.r_[np.zeros(dummy, dtype=bool), censor[flags].to_numpy() == 0]
    frames = pd.DataFrame({"volume_1based": volume, "time_sec": (volume - 1) * tr,
                           "is_dummy": volume <= dummy, "is_retained": keep,
                           "retained_row_1based": pd.array(np.where(keep, np.cumsum(keep), np.nan), dtype="Int64"),
                           "fmriprep_fd_mm": confounds[fd], "dvars": confounds["dvars"],
                           "std_dvars": confounds["std_dvars"]})
    post_dummy = pd.DataFrame({"volume_1based": volume[dummy:]})
    xcpd = pd.concat([post_dummy, motion.add_prefix("xcpd_"), censor.astype("Int64").add_prefix("flag_")], axis=1)
    tables = {
        "volume_qc": frames.merge(xcpd, on="volume_1based", how="left", validate="one_to_one"),
        "fmriprep_confounds": pd.concat([frames[["volume_1based"]], confounds], axis=1),
        "denoising_design": pd.concat([post_dummy, design], axis=1),
    }
    retained_frames = frames.loc[keep, ["volume_1based", "time_sec", "retained_row_1based"]].reset_index(drop=True)
    return tables, retained_frames


def canonical_roi(label):
    return re.sub(r"_hash-[A-Za-z0-9]+$", "", str(label))


def atlas_tables(derivatives, atlas, config, retained, product):
    prefix = f"*_atlas-{atlas}_stat-"
    matrix_path = product(prefix + "pearsoncorrelation_relmat.tsv")
    matrix_raw = read_tsv(matrix_path, labelled_rows=True)
    matrix = matrix_raw.set_index(matrix_raw.columns[0]).astype(float)
    labels = matrix.columns.tolist()
    names = list(map(canonical_roi, labels))
    size = config["expected_rois"][atlas]
    ts = read_tsv(product(prefix + "mean_timeseries.tsv")).astype(float)
    require(matrix.shape == (size, size) and matrix.index.tolist() == labels
            and len(set(names)) == size and ts.shape == (len(retained), size)
            and list(map(canonical_roi, ts.columns)) == names, f"ROI labels, order or shape differ for {atlas}")
    ts.columns = labels
    expected = ts.corr().to_numpy()
    require(np.allclose(expected, matrix.to_numpy(), rtol=1e-8, atol=1e-10, equal_nan=True),
            f"Saved FC differs from the ROI time series for {atlas}")
    atlas_path = s10.exact_one((p for p in derivatives.glob(f"sourcedata/atlases/**/*_atlas-{atlas}*_dseg.tsv")
                               if s10.entities(p).get("tpl") == config["space"]), f"{atlas} atlas labels")
    roi = read_tsv(product(atlas_path))
    roi["name"] = roi["name"].astype(str)
    roi = roi.set_index("name", drop=False)
    require(roi.index.is_unique and set(roi.index) == set(names), f"Atlas metadata labels differ for {atlas}")
    roi = roi.loc[names].reset_index(drop=True)
    roi["name"] = labels
    roi.insert(0, "matrix_position_1based", np.arange(1, size + 1))
    coverage = read_tsv(product(prefix + "coverage_bold.tsv"), labelled_rows=True)
    require(list(map(canonical_roi, coverage.iloc[:, 0])) == names, f"Coverage labels differ for {atlas}")
    roi["coverage"] = coverage["coverage"]
    for metric in ("alff", "reho"):
        if metric == "alff" and config.get("bandpass") is False:
            roi[metric] = np.nan
            continue
        values = read_tsv(product(prefix + metric + "_bold.tsv")).astype(float)
        mapped = list(map(canonical_roi, values.columns))
        require(values.shape == (1, size) and set(mapped) == set(names), f"{metric} labels differ for {atlas}")
        values.columns = mapped
        roi[metric] = values.loc[0, names].to_numpy()
    return {"roi_timeseries": pd.concat([retained, ts], axis=1), "roi_features": roi}, matrix_path


def completed_attempt(pair, stage, row, entry, evidence, sources):
    old = Path(entry["xcpd_attempt"])
    run_id = s10.run_key(row)
    attempt = stage / "runs" / run_id / old.name
    relative = attempt.relative_to(stage.parents[1])
    require(re.fullmatch(r"attempt-[0-9]+", old.name) and old.parts[-5:] == relative.parts,
            "Completed XCP-D attempt identity differs")
    execution, validation, result = [
        s10.load(record_source(stage.parents[1], sources, attempt / name, evidence[(relative / name).as_posix()]))
        for name in ("execution.json", "output_validation.json", "output_manifest.json")
    ]
    require(execution["status"] == validation["xcpd_status"] == entry["xcpd_status"] == "success"
            and execution["exit_code"] == 0 and execution["input_unchanged"] is True
            and entry["functional_outputs_valid"] is validation["functional_outputs_valid"] is True
            and execution["config_id"] == validation["config_id"] == row["config_id"]
            and s10.key(execution["row"]) == s10.key(validation) == s10.key(row)
            and execution["row"]["input_files"] == row["input_files"], "Unverified XCP-D execution or input identity")
    derivatives = attempt / "derivatives"

    def product(item):
        path = s10.file_for(derivatives, row, item) if isinstance(item, str) else item
        return record_source(stage.parents[1], sources, path, result[path.relative_to(derivatives).as_posix()])

    return run_id, validation, derivatives, product


def shared_tables(pair, row, validation, product, sources):
    conf = s10.file_for(pair / "fmriprep", row, "*_desc-confounds_timeseries.tsv")
    prior = row["source_confounds_file"]
    if row.get("fmriprep_root"):
        recorded = Path(row["fmriprep_root"]) / conf.relative_to(pair / "fmriprep")
        require(Path(prior) == recorded, "Recorded fMRIPrep confounds path differs from the selected session")
    else:
        require(Path(prior).name == conf.name, "Recorded fMRIPrep confounds identity differs")
    confounds = read_tsv(record_source(pair, sources, conf, row["input_files"][prior]))
    motion, censor, design = (read_tsv(product(pattern)) for pattern in (
        "*_motion.tsv", "*_outliers.tsv", "*_desc-preproc_design.tsv"))
    tables, retained = volume_tables(validation, confounds, motion, censor, design)
    qc = read_tsv(product("*_desc-linc_qc.tsv"))
    require(len(qc) == 1, "Expected one XCP-D QC row")
    iqms = []
    for modality, directory in (("T1w", "anat"), ("bold", "func")):
        base = pair / "mriqc" / row["sub"] / row["ses"] / directory
        candidates = base.glob("*_" + modality + ".json")
        path = s10.exact_one((p for p in candidates if modality == "T1w" or s10.same_run(p, row)), f"MRIQC {modality}")
        values = s10.load(record_source(pair, sources, path))
        iqms.extend({"modality": modality, "metric": k, "value": v}
                    for k, v in sorted(values.items()) if type(v) in (int, float) and np.isfinite(v))
    anatomy = Row(pair)
    fs_subject = row["freesurfer_subject"]
    require(fs_subject in {row["sub"], f"{row['sub']}_{row['ses']}"}, "Unexpected FreeSurfer subject")
    fs_stats = pair / "fmriprep/sourcedata/freesurfer" / fs_subject / "stats"
    require(fs_stats.resolve().is_relative_to(pair), "FreeSurfer source escapes the pair")
    for path in sorted(fs_stats.glob("*.stats")):
        record_source(pair, sources, path)
    freesurfer(anatomy, fs_stats)
    morphometry = pd.DataFrame(anatomy.dictionary).rename(columns={"column": "metric"})
    morphometry["value"] = morphometry.metric.map(anatomy.values)
    tables.update(run_qc=qc, mriqc=pd.DataFrame(iqms, columns=["modality", "metric", "value"]), freesurfer=morphometry)
    return tables, retained


def write_tables(output, tables, file_format):
    for name, frame in tables.items():
        require(frame.columns.is_unique, f"Duplicate output fields in {name}")
        if file_format == "parquet":
            file = output / (name + ".parquet")
            expected = frame.where(frame.notna(), None)
            expected.to_parquet(file, engine="pyarrow", index=False)
            restored = pd.read_parquet(file, engine="pyarrow")
            pd.testing.assert_frame_equal(restored.where(restored.notna(), None), expected)
        else:
            frame.to_csv(output / (name + ".tsv"), sep="\t", na_rep="n/a", index=False)


def write_atlas(output, common, tables, fc_path, file_format):
    output.mkdir()
    matrix = output / "fc.tsv"
    shutil.copyfile(fc_path, matrix)
    if file_format != "rds":
        write_tables(output, tables, file_format)
        return
    data = {**common, **tables}
    with TemporaryDirectory(dir=output) as temporary:
        directory = Path(temporary)
        write_tables(directory, data, "tsv")
        schema = [(table, column, {"b": "logical", "i": "integer", "u": "integer",
                                  "f": "numeric"}.get(frame[column].dtype.kind, "character"))
                  for table, frame in data.items() for column in frame]
        pd.DataFrame(schema, columns=["table", "column", "type"]).to_csv(directory / "schema.tsv", sep="\t", index=False)
        subprocess.run(["Rscript", "--vanilla", Path(__file__).resolve().with_name("05_02_analysis_rds.R"),
                        directory, matrix, output / "analysis.rds"], check=True)


def approved_attempts(pair, config_id, eligible, review_id, sources, *, post=None):
    """Check every selected processing attempt before exporting tables or source images."""
    stage = (post or pair) / "s10" / config_id
    metadata = s10.load(record_source(pair, sources, pair / "pair_metadata.json"))
    config = s10.load(record_source(stage.parents[1], sources, stage / "configuration.json"))
    require(config["_config_id"] == config_id == config["run_id"] + "-" + s10.digest(
        {k: v for k, v in config.items() if k != "_config_id"})[:12], "XCP-D configuration identity differs")
    provenance = s10.load(record_source(stage.parents[1], sources, stage / "provenance.json"))
    ready = s10.load(record_source(stage.parents[1], sources, stage / "archive_ready.json"))
    require(ready["status"] == "postprocessing_complete_final_QC_pending" and ready["config_id"] == config_id
            and ready["subject"] == metadata["subject"], "Invalid XCP-D completion receipt")
    evidence = ready["evidence"]
    pre_qc = stage / "pre_qc.json"
    pre = s10.load(record_source(stage.parents[1], sources, pre_qc, evidence[pre_qc.relative_to(stage.parents[1]).as_posix()]))
    s10.unique(pre["rows"], "pre-XCP-D QC")
    s10.unique(ready["runs"], "completed XCP-D runs")
    rows = {s10.key(row): row for row in pre["rows"]}
    require(rows and rows.keys() == {s10.key(entry) for entry in ready["runs"]}, "XCP-D receipt runs differ from pre-QC")
    require(eligible.keys() <= rows.keys(), "Approved run absent from XCP-D completion evidence.")
    for entry in ready["runs"]:
        row = rows[s10.key(entry)]
        require(row["sub"] == "sub-" + metadata["subject"] and row["ses"] == "ses-" + metadata["execution_session_label"]
                and all(row[k] == metadata[k] for k in ("ptid", "pair_id", "epi_image_id", "mt1_image_id", "epi_date", "mt1_date"))
                and row["config_id"] == config_id, "Scan pair/run identity differs")
        decision = eligible.get(s10.key(row))
        if decision is None:
            continue
        require(decision["final_qc_status"] == "include" and decision["config_id"] == review_id
                and entry["xcpd_status"] == "success" and row["pre_xcpd_qc_status"] != "fail"
                and Path(decision["xcpd_attempt"]).parts[-5:] == Path(entry["xcpd_attempt"]).parts[-5:],
                "QC decision differs from the completed XCP-D attempt.")
        result = completed_attempt(pair, stage, row, entry, evidence, sources)
        yield config, provenance, row, entry, decision, result


def pair_export(pair, config_id, output, file_format, *, eligible, approval, post=None):
    """Stage a pair in one directory and verify provenance before publication."""
    require(eligible and approval and sorted(s10.run_key(row) for row in eligible.values()) == approval["runs"],
            "Export requires finalized, eligible runs.")
    if output.exists() or output.is_symlink():
        require(not output.is_symlink(), f"Unexpected export symlink: {output}")
        artifact = s10.load(output / "manifest.json")
        require((artifact["schema"], artifact["config_id"], artifact["format"]) == (SCHEMA, config_id, file_format),
                f"Existing export has different settings: {output}")
        require(artifact.get("approval") == approval, "Export predates or differs from this QC decision.")
        verify_hashes(pair, artifact["sources_sha256"], post=post)
        actual = {p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()}
        require(actual == {"manifest.json", *artifact["outputs_sha256"]}, "Unexpected files in existing export.")
        verify_hashes(output, artifact["outputs_sha256"])
        return "already_exported"
    sources = {}
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".analysis-") as temporary:
        bundle = Path(temporary) / "pair"
        bundle.mkdir(mode=0o700)
        scans = []
        attempts = approved_attempts(pair, config_id, eligible, approval["review"], sources, post=post)
        for config, provenance, row, entry, decision, result in attempts:
            run_id, validation, derivatives, product = result
            scan = {k: row[k] for k in (*s10.KEYS, "ptid", "pair_id", "epi_image_id", "mt1_image_id", "epi_date", "mt1_date")}
            scan.update(config_id=config_id, processing_commit=provenance["repo_commit"],
                        profile=config["pipeline_version"], fd_threshold_mm=config["fd_threshold"],
                        pre_xcpd_qc_status=row["pre_xcpd_qc_status"], xcpd_status=entry["xcpd_status"],
                        euler_mean=row.get("avg_euler"), euler_lh=row.get("lh_euler"), euler_rh=row.get("rh_euler"),
                        qc_status_at_processing="pending_review")
            scan.update(final_qc_status="include", inclusion_status="eligible", review_config_id=decision["config_id"])
            scans.append(scan)
            scan.update({k: validation.get(k, row.get(k)) for k in ("n_original_volumes", "n_removed_dummy_volumes",
                         "n_censored_volumes", "n_remaining_volumes", "tr", "remaining_duration_sec", "xcpd_qc_status")})
            scan["run_dir"] = run_id
            directory = bundle / run_id
            directory.mkdir()
            common, retained = shared_tables(pair, row, validation, product, sources)
            common["scan"] = pd.DataFrame([scan])
            if file_format != "rds":
                write_tables(directory, common, file_format)
            for atlas in config["atlases"]:
                require(re.fullmatch(r"[A-Za-z0-9]+", atlas), "Invalid atlas identifier")
                tables, matrix = atlas_tables(derivatives, atlas, config, retained, product)
                write_atlas(directory / f"atlas-{atlas}", common, tables, matrix, file_format)
        write_tables(bundle, {"scans": pd.DataFrame(scans)}, file_format)
        verify_hashes(pair, sources, post=post)
        outputs = {p.relative_to(bundle).as_posix(): sha(p) for p in sorted(bundle.rglob("*")) if p.is_file()}
        (bundle / "manifest.json").write_text(json.dumps({
            "schema": SCHEMA, "config_id": config_id, "format": file_format, "sources_sha256": sources,
            "outputs_sha256": outputs, "approval": approval,
        }, indent=2, sort_keys=True) + "\n")
        bundle.rename(output)
    return "exported"


def cohort_sources(folder, review_dir=None):
    """Map the joint review ID to each archived run's original processing configuration."""
    from support.start._step_paths import merge_receipt, processing_path, processing_study
    study = processing_study(folder)
    if (merge_receipt(study)).is_file():
        from support.pipeline import _xcpd_review
        from support.workflow._archive_review import merged_mapping, open_review

        app, pairs, _ = open_review(folder, _xcpd_review, review_dir=review_dir)
        review = s10.load(folder / "merged-review.json")
        sources = {pair: review["pairs"][pair.relative_to(folder).as_posix()]["source_config_id"] for pair in pairs}
        hashes = s10.load(merge_receipt(study))["files"]
        return app.config_id, sources, merged_mapping(study, review), hashes
    from support.start._step_paths import processing_subjects
    if processing_subjects(study, 'Step05'):
        from support.workflow._archive_review import subject_review

        app, pairs, _ = subject_review(study)
        mapping = session_index(study, (p.name for p in pairs))
        return app.config_id, app.sources, mapping, None
    from support.start._subject_outputs import verified_subjects

    post = processing_path(study, 'Step05')
    processed = s10.load(post / "processed-pairs.json")
    verified_subjects(folder)
    verified_subjects(post)
    config_id, pairs = processed["config_id"], processed["pairs"]
    require(re.fullmatch(r"[\w.-]+", config_id) and config_id not in {".", ".."}, "Invalid configuration ID")
    require(pairs and pairs == sorted(str(p.parent) for p in (folder / "results").glob("*/*/pair_metadata.json")),
            "Published pairs differ from the completed study")
    mapping = session_index(study, (Path(entry).name for entry in pairs))
    return config_id, {Path(name): config_id for name in pairs}, mapping, None


def export_study(folder, file_format, *, review_dir=None, export_dir=None, events=None):
    rich = events is not None and events.console is not None
    qc, selected, evidence = eligible_runs(review_dir or folder, events=events if rich else None)
    review_id, sources, mapping, archived = cohort_sources(folder, review_dir)
    out = (export_dir or folder) / "analysis" / review_id / file_format
    require(out.resolve() == out, f"Unexpected export directory symlink: {out}")
    if file_format == "parquet":
        try:
            import pyarrow  # noqa: F401
        except ImportError as exc:
            raise ValueError(f"Parquet export requires a compatible pyarrow in the study Python environment: {exc}") from exc
    if file_format == "rds" and not shutil.which("Rscript"):
        raise ValueError("Install R and make Rscript available for RDS export")

    from support.start._step_paths import postprocessing_pair, processing_study, processing_subjects

    scoped = processing_subjects(processing_study(folder), 'Step05') if archived is None else {}
    jobs, seen = {}, set()
    if rich and sources:
        events.emit('inventory', 'Checking published pairs', completed=0, total=len(sources))
    for number, (link, config_id) in enumerate(sources.items(), 1):
        meta = s10.load(link / "pair_metadata.json")
        mapped_pair(mapping, meta)
        key = link.parent.name, link.name
        require(key == (meta["ptid"], meta["pair_id"]), "Published path differs from the pair identity.")
        pair = link
        if archived is None:
            epi = str(meta["epi_image_id"])
            runtime = link.parents[2] if scoped else folder
            case = runtime / "cases" / ("I" + epi)
            pair = case / "results" / link.parent.name / link.name
            require(epi.isdecimal() and link.is_symlink() and link.resolve() == pair and case.resolve() == case,
                    "Published study pair points outside its verified case")
            verify_completed_pair(case, pair)
        else:
            require(pair.resolve() == pair, "Redirected archived results directory.")
        post = postprocessing_pair(scoped[link.parent.name], pair) if scoped else pair
        ready = s10.load(post / "s10" / config_id / "archive_ready.json")
        for entry in ready["runs"]:
            run = s10.key(entry)
            decision = qc.get(run)
            require(run not in seen and decision and decision["config_id"] == review_id
                    and decision.get("source_config_id", review_id) == config_id
                    and all(decision[k] == str(meta[k]) for k in ("ptid", "pair_id", "epi_image_id",
                            "mt1_image_id", "epi_date", "mt1_date")),
                    "Final QC does not match the processing configuration or scan identities.")
            seen.add(run)
        if key in selected:
            jobs[Path(*key)] = pair, config_id, selected[key], post
        if rich:
            events.emit('inventory', 'Checking published pairs', completed=number, total=len(sources))
    require(seen == qc.keys() and len(jobs) == len(selected), "QC and published run inventories disagree.")

    # Never mix earlier, unfiltered exports with the reviewed cohort.
    existing = out.exists()
    if existing and file_format != "bids":
        require(out.is_dir() and {p.relative_to(out) for p in out.glob("*/*")} == jobs.keys()
                and all(p.is_dir() and not p.is_symlink() for p in out.iterdir()),
                "Existing export contains a different cohort. Preserve it separately before rerunning.")
    out.parent.mkdir(parents=True, exist_ok=True)
    phase = 'verify' if existing else 'bids' if file_format == 'bids' else 'tables'

    def progress(completed):
        events.emit(phase, 'Processing eligible pairs', completed=completed, total=len(jobs))

    with TemporaryDirectory(dir=out.parent, prefix=".export-") as temp:
        destination = out if existing else Path(temp) / file_format
        if file_format == "bids":
            if rich:
                events.emit('work', 'Checking approved XCP-D attempts and Step 3 mappings')
            for pair, config_id, allowed, post in jobs.values():
                proofs = {}
                attempts = approved_attempts(pair, config_id, allowed, review_id, proofs, post=post)
                require(sum(1 for _ in attempts) == len(allowed), "Incomplete approved attempt inventory.")
                for name, digest in proofs.items():
                    path = (post if name.startswith("s10/") else pair) / name
                    if archived is not None:
                        require(archived.get(str(path.relative_to(folder.parent))) == digest,
                                f"Archived BIDS export evidence changed: {name}")
                    evidence[str(path)] = digest
            if rich:
                progress(0)
            export_bids(folder, selected, archived, destination, evidence, progress=progress if rich else None)
        else:
            if rich:
                progress(0)
            export_tables(jobs, review_id, file_format, destination, archived, folder, evidence,
                          progress=progress if rich else None)
        unchanged(evidence)
        if not existing:
            destination.rename(out)
    from support.workflow._review_records import write_records

    participants = {}
    for (ptid, pair_id), rows in selected.items():
        if file_format == 'bids':
            sub = 'sub-' + ptid.replace('_', '')
            target = out / sub / ('ses-' + pair_id)
            paths = {p.relative_to(out).as_posix(): sha(p) for p in target.rglob('*') if p.is_file()}
            mapping_file = out / sub / (sub + '_mapping.json')
            paths[mapping_file.relative_to(out).as_posix()] = sha(mapping_file)
        else:
            target = out / ptid / pair_id
            manifest = s10.load(target / 'manifest.json')
            paths = {str((target / name).relative_to(out)): value
                     for name, value in manifest['outputs_sha256'].items()}
        participants.setdefault(ptid, {})[pair_id] = dict(runs=sorted(s10.run_key(r) for r in rows.values()),
                                                        files_sha256=paths)
    write_records(export_dir or folder, 'Step08', file_format,
                  {ptid: dict(config_id=review_id, pairs=pairs) for ptid, pairs in participants.items()})
    eligible = sum(map(len, selected.values()))
    if rich:
        message = '✓ Existing export verified' if existing else '✓ Export verified and saved'
        events.emit('verified', message, participants=len({ptid for ptid, _ in selected}),
                    pairs=len(jobs), reviewed=len(qc), eligible=eligible, output=str(out), existing=existing)
    else:
        status = "already_exported" if existing else "exported"
        print(f"{status}: {eligible} eligible runs of {len(qc)} reviewed. See {out}")


def export_tables(jobs, review_id, file_format, destination, archived, folder, evidence, *, progress=None):
    for number, (rel, (pair, config_id, allowed, post)) in enumerate(jobs.items(), 1):
        target = destination / rel
        require(target.resolve() == target, f"Unexpected export symlink: {target}")
        approval = dict(review=review_id, evidence_sha256=s10.digest(evidence),
                        runs=sorted(s10.run_key(row) for row in allowed.values()))
        pair_export(pair, config_id, target, file_format, eligible=allowed, approval=approval, post=post)
        if archived is not None:
            artifact = s10.load(target / "manifest.json")
            prefix = pair.relative_to(folder.parent)
            for name, digest in artifact["sources_sha256"].items():
                require(archived.get(str(prefix / name)) == digest, f"Archived export input changed: {name}")
        if progress:
            progress(number)
