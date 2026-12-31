# Request access and export scan lists

## Apply

1. Register with your institutional details at [LONI IDA](https://ida.loni.usc.edu/login.jsp).
2. Submit the [ADNI access application](https://ida.loni.usc.edu/collaboration/access/appApply.jsp?project=ADNI).
3. Retain the project approval and confirm access for each collaborator.

## Export the collections

After approval, save the list of resting-state BOLD fMRI scans to `Step01_selection/1.clinical-data/EPI.csv` and the list of T1w scans to `Step01_selection/1.clinical-data/T1.csv`. Keep all candidate T1w scans.

- Include the Image ID, participant, acquisition date, phase and series description. Typical IDA headers are `Image Data ID`, `Subject`, `Acq Date`, `Phase` and `Description`.
- Each selected scan needs a unique `SeriesInstanceUID` from its collection or `MRIQC.csv`. Keep age, visit labels and scanner details. Record the search criteria and export date.
- Save the [quality tables](01_02_check_source_quality.md) from the same release in `Step01_selection/1.clinical-data/`.

For other locations, append `--epi FILE`, `--t1 FILE` or `--tables DIR` to the [selection command](../README.md#run).

[ADNI FAQ](https://adni.loni.usc.edu/help-faqs/faqs/) · [Access evidence](../../support/docs/00_09_stage_evidence.md#stage-1)
