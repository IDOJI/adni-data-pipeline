# 🟥 Step 2 · Scripts

| Origin<br>🟡 Project | Script | Use | Role |
|---|---|---|---|
| 🟡 | [02_00_convert_dicom.py](02_00_convert_dicom.py) | **Default** · entry point | [Convert selected DICOM series](#script-02-00) |
| 🟡 | [_02_03_convert_dicom.py](_02_03_convert_dicom.py) | **Default** | [Convert and audit selected series](#script-02-03) |

<a id="script-02-00"></a>

## 🟩 [02_00_convert_dicom.py](02_00_convert_dicom.py)

Start here once you have downloaded and extracted the DICOMs selected in Step 1.

Study folder, DICOMs and Step 1 selection → Participant NIfTI/JSON folders and conversion audit.

<a id="script-02-03"></a>

## 🟩 [_02_03_convert_dicom.py](_02_03_convert_dicom.py)

Check this helper when the conversion audit reports a missing series or a failed conversion.

Match selected DICOM series, run dcm2niix and record conversion evidence.
