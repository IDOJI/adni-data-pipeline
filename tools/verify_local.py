#!/usr/bin/env python3
"""Run synthetic validation in temporary environments on macOS or Linux."""

import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
MATRIX = {"SNP": ("3.10", "3.12"), "RS-fMRI": ("3.11", "3.12")}


def check_snp(run, directory):
    run("python", "04_workflow/snp.py", "doctor")
    run("python", "-m", "unittest", "discover", "-s", "05_tests", "-v")
    toy = "07_toy/run.py"
    stages = runpy.run_path(str(ROOT / "SNP" / toy))["STAGES"]
    archive = os.environ.get("PLINK_ARCHIVE")
    for stage in ("setup", *stages, "verify"):
        args = ["python", toy, stage, "--run-dir", str(directory)]
        if stage == "setup" and archive:
            args.extend(["--archive", str(Path(archive).expanduser().resolve())])
        run(*args)


def check_imaging(run, python):
    run("python", "support/00_00_setup.py")
    install = ("uv", "pip", "install", "--python", str(python))
    run(*install, "-r", "requirements.txt", "-r", "08-harmonization/code/fc_harmonization/requirements.txt")
    run("python", "support/workflow/00_03_inspect_pipeline.py", "doctor")
    run("python", "-m", "pytest", "-q")
    # Keep optional Clinica packages out of the default compatibility suite.
    run(*install, "-r", "03-bids/code/post_clinica_qc/requirements.txt")
    run("python", "-m", "pytest", "-q", "support/pipeline/utils/tests",
        "--deselect=support/pipeline/utils/tests/test_make_sample_size_table.py::test_repo_manifest_renders")


def verify(module, version):
    print(f"\n=== {module} / Python {version} ===", flush=True)
    with tempfile.TemporaryDirectory(prefix="adni-check-") as work:
        venv = Path(work) / "venv"
        subprocess.run(["uv", "venv", "--python", version, str(venv)], check=True)
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        env["VIRTUAL_ENV"] = str(venv)
        env["PATH"] = str(venv / "bin") + os.pathsep + env["PATH"]

        def run(*command):
            subprocess.run(command, cwd=ROOT / module, env=env, check=True)

        if module == "SNP":
            check_snp(run, Path(work) / "toy")
        else:
            check_imaging(run, venv / "bin/python")


def main():
    for tool in ("git", "uv", "dcm2niix"):
        if not shutil.which(tool):
            raise SystemExit(f"Install {tool} before running local validation.")
    if not (ROOT / "SNP/01_upstream/GWAS_QC/.git").exists():
        raise SystemExit("Run git submodule update --init -- SNP/01_upstream/GWAS_QC first.")
    for module, versions in MATRIX.items():
        for version in versions:
            verify(module, version)
    print("All local synthetic checks passed.")


if __name__ == "__main__":
    main()
