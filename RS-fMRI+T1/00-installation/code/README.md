# Installation code

Run these read-only or setup commands from `RS-fMRI+T1/` with its `.venv` active.

- `python 00-installation/code/00_00_check_layout.py` checks the required stage paths without creating files or links.
- `python 00-installation/code/00_01_load_images.py --stage step4` loads and verifies the pinned MRIQC and fMRIPrep images.
- `python 00-installation/code/00_01_load_images.py --stage step5` loads and verifies the pinned XCP-D image. Use `--stage all` to run both.

## Docker images

The image loader reads references from the example configuration files for Steps 4 and 5 and requires Docker. See the [Step 0 installation guide](../README.md).
