"""Load and verify the pinned Docker images used by Steps 4 and 5."""
import argparse
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def image_info(reference: str) -> dict:
    output = subprocess.check_output(
        ["docker", "image", "inspect", reference], text=True
    )
    return json.loads(output)[0]


def verify(reference: str, label: str) -> None:
    item = image_info(label)
    if reference not in (item.get("RepoDigests") or []) or (
        item.get("Os"), item.get("Architecture")
    ) != ("linux", "amd64"):
        raise SystemExit(f"Check the local image for {label}, expected {reference} (linux/amd64)")
    print(f"Verified {label}: {reference} (linux/amd64)")


def load_step4() -> None:
    batch_path = ROOT / "🔴04-preprocessing-fMRIPrep/b-preprocessing/code/sessionwise_preprocessing/local_batch.seeded.example.json"
    batch = json.loads(batch_path.read_text())
    for reference in batch["pinned_images"].values():
        subprocess.run(
            ["docker", "pull", "--platform", "linux/amd64", reference], check=True
        )
    for stage, reference in batch["pinned_images"].items():
        tag = batch["preprocessing_template"]["images"][stage]
        result = subprocess.run(
            ["docker", "image", "inspect", tag], capture_output=True, text=True
        )
        if result.returncode:
            subprocess.run(["docker", "tag", reference, tag], check=True)
        verify(reference, tag)


def load_step5() -> None:
    profile_path = ROOT / "🔴05-postprocessing-XCP-D/code/xcpd_linc.seeded.example.json"
    profile = json.loads(profile_path.read_text())
    reference = profile["image"]
    subprocess.run(
        ["docker", "pull", "--platform", "linux/amd64", reference], check=True
    )
    verify(reference, reference)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage", choices=("step4", "step5", "all"), required=True,
        help="load and verify Step 4B images, Step 5 XCP-D, or both",
    )
    args = parser.parse_args()
    if args.stage in ("step4", "all"):
        load_step4()
    if args.stage in ("step5", "all"):
        load_step5()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except FileNotFoundError as error:
        raise SystemExit(f"Docker or a pinned image configuration was not found: {error}")
