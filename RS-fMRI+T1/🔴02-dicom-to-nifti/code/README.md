# 🟥 Step 2 · Scripts

| Origin<br>🟡 Project | Script | Use | Role |
|---|---|---|---|
| 🟡 | [02_00_convert_dicom.py](02_00_convert_dicom.py) | **Default** · entry point | [Convert selected DICOM series](#script-02-00) |
| 🟡 | [_02_03_convert_dicom.py](_02_03_convert_dicom.py) | **Default** | [Convert and audit selected series](#script-02-03) |

<a id="script-02-00"></a>

## 🟩 [02_00_convert_dicom.py](02_00_convert_dicom.py)

Study folder, DICOMs and Step 1 selection → Participant NIfTI/JSON folders and conversion audit.

<a id="script-02-03"></a>

## 🟩 [_02_03_convert_dicom.py](_02_03_convert_dicom.py)

Match selected DICOM series, run dcm2niix and record conversion evidence.
