"""Prepare BOLD metadata and verify selected BOLD–T1w pairs for preprocessing."""
from importlib import import_module
import sys
from pathlib import Path
from collections import defaultdict
from itertools import count

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from support.start._events import run_imaging
from support.start._step_paths import register_step, step_path, study_folders
from support.start._study import (bids_state_dir, existing, parser, read_handoff, selection_receipt,
                                  settings, stage_folder, study_bids)
from support.pipeline._shared import new_output

from support.pipeline._scan_contract import VERSION as SELECTION_VERSION
from support.pipeline import _scan_contract as _convert_dicom
EVIDENCE = _convert_dicom.EVIDENCE
GENERATOR = _convert_dicom.GENERATOR
metadata = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code._02_29_prepare_metadata')
binding = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.bids_identity._02_26_bind_pairs')


def binding_folder(folder, dataset):
    """Keep one verification folder per destination, including on a retry."""
    for n in count(1):
        path = folder / ('binding' if n == 1 else f'binding-{n}')
        if path.is_symlink():
            raise ValueError(f'Redirected binding folder: {path}')
        config = path / 'settings.json'
        if not config.is_file():
            return path  # new_output checks that the destination is unused.
        saved = binding.read_json(config)
        roots = saved.get('bids_roots')
        if not saved.get('step4a'):
            continue
        if not roots or roots == [str(dataset)]:
            return path  # settings checks every other input before reusing it.


def report_binding_holds(bind_dir, errors, report):
    phase = report.get('phase_encoding') or {}
    timing = report.get('philips_nfq') or {}
    manifest = binding.read_csv(bind_dir / binding.NAMES['epi'])
    audit = bind_dir / binding.NAMES['files']
    held_files = defaultdict(list)
    for entry in binding.read_csv(audit):
        if entry['STATUS'] != 'verified':
            held_files[entry['IMAGE_ID']].append(entry)
    for row in manifest:
        if binding.true(row['PREPROCESSING_READY']):
            continue
        epi, t1 = row['EPI_IMAGE_ID'], row['PROPOSED_T1_IMAGE_ID']
        blocked = row['READINESS_BLOCKERS']
        reasons = {entry['REASON'] for entry in held_files[epi] + held_files[t1] if entry['IMAGE_ID']}
        sessions = {entry['SESSION'] for entry in held_files[epi] if entry['SESSION']}
        status = 'Held'
        if detail := timing.get('unresolved', {}).get(epi):
            reasons.add(f'SliceTiming unavailable. {detail}')
        unsigned = [entry for entry in held_files[epi] if entry['REASON'] == 'Phase encoding direction unverified']
        if unsigned:
            status = 'Skipped'
            reasons.discard('Phase encoding direction unverified')
            for entry in unsigned:
                sidecar = Path(entry['JSON_PATH'])
                if not sidecar.is_file() or binding.sha(sidecar) != entry['JSON_SHA256']:
                    reasons.add('Missing or invalid PhaseEncodingDirection at binding. BOLD JSON changed or unavailable.')
                elif binding.read_json(sidecar).get('PhaseEncodingDirection') not in (None, ''):
                    reasons.add('Invalid PhaseEncodingDirection in BOLD JSON. Existing values are never overwritten.')
                else:
                    detail = phase.get('unresolved', {}).get(epi, 'No verified Step 1 Mayo GO/2 evidence.')
                    reasons.add(f'Missing PhaseEncodingDirection in BOLD JSON. {detail}')
            print(f"Error: {row['PTID']} EPI I{epi}: missing or invalid PhaseEncodingDirection. "
                  "Skipping this EPI–T1 pair.", file=sys.stderr)
        elif blocked == 'not_selected_in_stage_1':
            continue
        errors.add(' | '.join([blocked, *sorted(reasons)]), status=status, subject=row['PTID'], epi=epi,
                   t1=t1, session=', '.join(sorted(sessions)), evidence=audit if reasons else bind_dir / binding.NAMES['epi'])


def prepare(args):
    state = bids_state_dir(args.study)
    if args.binding_dir and args.step_dir:
        raise ValueError('Choose either --step-dir or a specific --binding-dir.')
    with stage_folder(args.study, state.name):
        bids_root = args.bids or study_bids(args.study)
        previous = None
        if not bids_root:
            previous = read_handoff(args.study)
            bids_root = previous.root if previous else args.study / 'bids'
        bids_root = bids_root.expanduser().resolve()
        bind_dir = args.binding_dir
        if previous and previous.action == 'bind' and not bind_dir and not args.step_dir:
            prior = previous.receipt.parent
            settings_path = prior / 'settings.json'
            if settings_path.is_file() and binding.read_json(settings_path).get('step4a'):
                bind_dir = prior
        events = args.events
        if events.console:
            destination = bind_dir or (step_path(args.study, 'Step04A', args.step_dir)
                                       if args.step_dir or state == study_folders(args.study).metadata else state)
            events.emit('start', 'Prepare BIDS pairs', study=str(args.study), original=str(bids_root),
                        destination=str(destination), batch_id=args.study.name)
        if not bids_root.is_dir():
            raise ValueError(f'Missing BIDS directory: {bids_root}')
        description = bids_root / 'dataset_description.json'
        dataset_info = binding.read_json(description) if description.is_file() else {}
        generators = dataset_info.get('GeneratedBy', [])
        manifest = bids_root / EVIDENCE / 'conversion.json'
        portable = (bids_root / metadata.VERIFICATION).exists() or 'ADNIVerificationSHA256' in dataset_info
        if portable:
            if args.selection or args.evidence or manifest.exists():
                raise ValueError('Use only the verification records in the selected Step 3 dataset.')
            data = metadata.verification_record(bids_root)
            evidence = metadata.mapping_files(bids_root)
            paired = True
            receipt = bids_root / metadata.VERIFICATION
            if args.mayo_qc:
                sources = ([item['phase_sources'] for item in data['sources'].values()]
                           if data['version'] == 2 else [data['phase_sources']])
                expected = {source.get('GO2_QC', {}).get('sha256') for source in sources}
                if expected != {binding.sha(args.mayo_qc)}:
                    raise ValueError('Expected the Mayo GO/2 QC table recorded by Step 1.')
            if args.philips_nfq and binding.sha(args.philips_nfq) not in data['timing_sources'].values():
                raise ValueError('Philips timing table differs from the Step 1 QC input.')
        else:
            selection_path = args.selection or step_path(args.study, 'Step01') / 'images/07.run-manifest.json'
            conversion = metadata.conversion_record(bids_root)
            upstream = conversion.get('step2') or conversion
            if not args.selection and not selection_path.is_file() and upstream.get('selection'):
                selection_path = existing(upstream['selection'])
            receipt, selection = selection_receipt(args.study, selection_path)
            outputs = selection['outputs']
            if 'participant_files' in conversion:
                if args.evidence or selection.get('kind') != SELECTION_VERSION:
                    raise ValueError('Use the participant mappings and a paired Step 1 selection receipt.')
                evidence = conversion['participant_files']
            elif conversion.get('source_layout') == 'Original' and conversion['selection_sha256'] is None:
                if not args.evidence or existing(args.evidence).is_relative_to(bids_root):
                    raise ValueError('Binding a standalone NIfTI import requires independent --evidence from outside BIDS.')
                evidence = existing(args.evidence)
            elif any(g.get('Name') == GENERATOR for g in generators) or manifest.is_file():
                if conversion.get('session_scheme') == 'image_ids' and selection.get('kind') == SELECTION_VERSION:
                    evidence = existing(manifest.parent / 'conversion-hashes.csv')  # Replayed by the paired binder.
                else:
                    evidence = metadata.verify_conversion(bids_root, receipt)
                if args.evidence and existing(args.evidence) != evidence:
                    raise ValueError('Use the conversion evidence recorded with this BIDS dataset.')
            else:
                captured = state / 'conversion-hashes.csv'  # Historical external conversion receipts.
                fallback = captured if captured.exists() else study_folders(args.study).review / 'conversion-hashes.csv'
                evidence = existing(args.evidence or fallback)
            paired = conversion.get('session_scheme') == 'image_ids' and selection.get('kind') == SELECTION_VERSION
            if (args.mayo_qc or args.philips_nfq) and not paired:
                raise ValueError('Metadata recovery requires a paired Step 3 conversion.')
            # Explicit paths must agree with Step 1 before we persist any settings.
            if args.mayo_qc:
                metadata.phase.verify_mayo_source(args.mayo_qc, selection)
            if args.philips_nfq:
                metadata.timing_source.verify_nfq_source(args.philips_nfq, selection)
        events.emit('check', '✓ BIDS dataset and selection evidence located')
        # A missing or invalid input must not reserve a folder for the next attempt.
        if not bind_dir:
            parent = state
            if args.step_dir or state == study_folders(args.study).metadata:
                parent = register_step(args.study, 'Step04A', args.step_dir,
                                       metadata_locked=state == study_folders(args.study).metadata)
            bind_dir = binding_folder(parent, bids_root)
        bind_dir = bind_dir.expanduser()
        if bind_dir.is_symlink():
            raise ValueError(f'Redirected binding folder: {bind_dir}')
        bind_dir = bind_dir.resolve()
        bound = bind_dir / '07.binding-receipt.json'
        evidence_files = evidence if isinstance(evidence, list) else [evidence]
        if not bound.is_file() and not (bind_dir / 'settings.json').is_file():
            new_output(bind_dir, [bids_root, receipt, *evidence_files])
            bind_dir.mkdir(parents=True)
        if portable:
            receipt, selection = metadata.local_receipt(bids_root, bind_dir, data)
            outputs = selection['outputs']
        config = settings(bind_dir / 'settings.json', dict(
            step4a=True, prepare_metadata=paired,
            images=outputs['candidates']['path'], epi_manifest=outputs['epi']['path'],
            pairing_receipt=receipt, bids_roots=[bids_root], hash_evidence=evidence_files, output_dir=bind_dir))
        retry = bound.exists()
        if not retry:
            events.emit('work', 'Preparing metadata and checking BIDS image identities')

            def progress(completed, total):
                events.emit('verify', 'Verifying pairs', completed=completed, total=total)

            summary = binding.run(config, progress=progress if events.console else None)
        if retry or events.console:
            events.emit('work', 'Verifying the binding receipt and source files')
            saved, plans = binding.verified_plans(bound)
            if retry and paired:
                metadata.verify_conversion(bids_root, receipt)
            summary = binding.read_json(saved['outputs']['summary']['path'])
            if summary['preprocessing_ready'] != len(plans):
                raise ValueError('Readiness count differs from the verified plans.')
        report = binding.read_json(bind_dir / 'metadata/preparation.json') if paired else conversion
        report_binding_holds(bind_dir, args.errors, report)
        held = summary['held_epi']
        if held:
            events.emit('warning', f'{held:,} EPIs held for review · {bind_dir / binding.NAMES["epi"]}', count=held)
        if events.console is None:
            print(f"Verified pairs: {summary['preprocessing_ready']}. Held: {held}. Review {bind_dir}")
        if not summary['preprocessing_ready']:
            raise ValueError('No pairs are ready for imaging. See 04.epi-execution-manifest.csv.')
        if events.console:
            events.emit('verified', '✓ Binding receipt and ready pairs verified', receipt=str(bound),
                        participants=len({plan['ptid'] for plan in plans}), accepted=len(plans), held=held)


def main():
    cli = parser(__doc__, step='Step04A')
    cli.set_defaults(action='bind')
    cli.add_argument('--selection', type=Path, help='Step 1 selection receipt')
    cli.add_argument('--bids', type=Path, help='Existing dataset (default: the only BIDS dataset in the study)')
    cli.add_argument('--evidence', type=Path, help='Independent conversion hash CSV or source-mapping JSON')
    cli.add_argument('--binding-dir', type=Path,
                     help='Fresh binding folder for revised settings. Use instead of --step-dir.')
    cli.add_argument('--mayo-qc', type=Path, help='Mayo GO/2 QC table recorded by Step 1')
    cli.add_argument('--philips-nfq', type=Path, help='Philips NFQ table recorded by Step 1')
    run_imaging(cli, prepare, step='4A', stage='04a-preparation')


if __name__ == '__main__':
    main()
