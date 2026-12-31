# 🟥 Step 2 · Scripts

## 🟩 Default

Start here once you have downloaded and extracted the DICOMs selected in Step 1.

| Script | Description |
|---|---|
| [02_00_convert_dicom.py](02_00_convert_dicom.py) | Read the Step 1 manifest and convert selected scans into participant folders with NIfTI images, JSON sidecars and a conversion audit. |

## 🟩 Conversion checks

Consult this helper when the audit reports a missing series or a failed conversion.

| Script | Description |
|---|---|
| [_02_03_convert_dicom.py](_02_03_convert_dicom.py) | Match DICOM series to selected scans, run dcm2niix and verify each converted image against its source. |

[Guides](../docs/README.md)
