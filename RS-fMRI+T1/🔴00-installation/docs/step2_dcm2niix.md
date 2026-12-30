# 🟥 Step 2 · dcm2niix

## 🟩 Install the converter

Step 2 runs [dcm2niix](https://github.com/rordenlab/dcm2niix#install) to convert DICOM series into NIfTI images and JSON sidecars. The [shared Python setup](00_01_environment.md#run) provides pydicom for reading the DICOM headers.

Choose one command for your system.

- macOS with Homebrew — `brew install dcm2niix`
- Ubuntu or Debian — `sudo apt update && sudo apt install dcm2niix`
- Windows — run the Linux command inside your Ubuntu WSL 2 terminal.

## 🟩 Check the executable

```sh
command -v dcm2niix &&
dcm2niix --version 2>&1 | grep -E 'v?1\.0\.[0-9]{8}'
```

The first command should print the executable path. The [Step 2 converter](../../🔴02-dicom-to-nifti/README.md) expects a version in the form `v1.0.YYYYMMDD`.
