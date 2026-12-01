# 🟥 04 · Denoise fMRI and compute connectivity with XCP-D

## 🟩 Documents

| Document | Contents |
|---|---|
| [04_00_postprocess.md](04_00_postprocess.md) | Look up postprocessing scripts, their inputs and outputs, and concurrency limits. |
| [04_01_denoise_and_check_results.md](04_01_denoise_and_check_results.md) | Run XCP-D and interpret denoising settings, motion thresholds and QC results. |
| [04_02_xcpd_execution_routes.md](04_02_xcpd_execution_routes.md) | Compare the volume and 36P/LINC execution routes and locate their implementations. |
| [04_03_choose_atlas.md](04_03_choose_atlas.md) | Choose a discrete atlas that matches the BOLD image space. |
| [04_04_cache_public_atlases.md](04_04_cache_public_atlases.md) | Cache and verify public TemplateFlow label images. |
| [04_05_map_frames_and_runs.md](04_05_map_frames_and_runs.md) | Map retained frames to raw acquisition times and link runs to source image IDs. |
| [04_06_extract_regional_timeseries.md](04_06_extract_regional_timeseries.md) | Extract mean BOLD time series and coverage for each atlas region. |
| [04_07_compare_thread_settings.md](04_07_compare_thread_settings.md) | Test whether different thread counts change outputs beyond measured tolerances. |
| [04_08_preprocessing_postprocessing_evidence.md](04_08_preprocessing_postprocessing_evidence.md) | Compare published fMRIPrep and XCP-D methods with the study profile. |
| [04_09_code_relationships.md](04_09_code_relationships.md) | Postprocessing script roles, outputs and call diagrams. |
