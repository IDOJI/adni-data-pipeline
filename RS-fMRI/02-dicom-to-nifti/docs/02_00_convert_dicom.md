# Step 2 · Convert DICOM scans to NIfTI

[Run Step 2](../README.md#run). The study folder supplies the Step 1 selection receipt. The optional positional path sets the destination, and `--dicom` sets the extracted DICOM root. The default paths under the study are `nifti_from_dicom/` and `LONI_download/sourcedata/`.

See the [DICOM evidence guide](../../03-bids/docs/02_04_convert_dicom.md) and [shared conversion command](../../03-bids/docs/02_00_prepare_bids.md) for the conversion audit and per-series records. Use the participant NIfTI/JSON folder in [Step 3](../../03-bids/README.md).

## Scripts

<!-- scripts -->
| Order | Code | Task | Input | Output |
|---|---|---|---|---|
| 02.00 | <a id="script-02-00"></a>[02_00_convert_dicom.py](../code/02_00_convert_dicom.py) | Convert selected Image IDs with dcm2niix. | Study folder, DICOMs and Step 1 selection | Participant NIfTI/JSON folders and conversion audit |
<!-- /scripts -->
