"""Build BIDS sessions from selected EPI–T1w pairs and verify the converted images."""
from importlib import import_module
import sys
from pathlib import Path
from collections import defaultdict
from itertools import count

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._study import (existing, parser, read_handoff, run, save_handoff, selection_receipt,
                                  settings, stage_folder, study_bids)
from support.pipeline._shared import new_output
SELECTION_VERSION = import_module('01-selection.code.image_selection._01_05_selection_identity').VERSION
_convert_dicom = import_module('03-bids.code._02_03_convert_dicom')
EVIDENCE = _convert_dicom.EVIDENCE
GENERATOR = _convert_dicom.GENERATOR
convert_images = _convert_dicom.convert_images
verify_conversion = _convert_dicom.verify_conversion
binding = import_module('03-bids.code.bids_identity._02_26_bind_pairs')


def input_paths(args):
    nifti_dir = args.nifti_dir
    if args.action == 'convert' and not args.dicom and not nifti_dir:
        previous = read_handoff(args.study, nifti=True)
        if previous:
            nifti_dir = previous.root
    nifti_dir = (nifti_dir or args.study / 'nifti_from_dicom').expanduser().resolve()
    receipt = args.selection or args.study / '01-selection/images/07.run-manifest.json'
    if not args.selection and not receipt.is_file() and args.action == 'convert' and not args.dicom:
        manifest = nifti_dir / EVIDENCE / 'conversion.json'
        if manifest.is_file():
            receipt = existing(binding.read_json(manifest)['selection'])
    return nifti_dir, receipt.expanduser().resolve()


def conversion_inputs(args, selection):
    if not selection.is_file() or binding.read_json(selection).get('kind') != SELECTION_VERSION:
        raise ValueError('BIDS conversion requires the Step 1 Image ID mapping. Run Step 1 or supply its receipt with --selection.')
    return args.bids or args.study / 'bids', existing(selection)


def binding_folder(folder, dataset):
    """Keep one verification folder per destination, including on a retry."""
    for n in count(1):
        path = folder / ('binding' if n == 1 else f'binding-{n}')
        if path.is_symlink():
            raise ValueError(f'Redirected binding folder: {path}')
        config = path / 'settings.json'
        if not config.is_file():
            return path  # new_output checks that the destination is unused.
        roots = binding.read_json(config).get('bids_roots')
        if not roots or roots == [str(dataset)]:
            return path  # settings checks every other input before reusing it.


def report_binding_holds(bind_dir, errors, phase):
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
                    detail = (phase or {}).get('unresolved', {}).get(epi, 'Mayo recovery not requested.')
                    reasons.add(f'Missing PhaseEncodingDirection in BOLD JSON. {detail}')
            print(f"Error: {row['PTID']} EPI I{epi}: missing or invalid PhaseEncodingDirection. "
                  "Skipping this EPI–T1 pair.", file=sys.stderr)
        elif blocked == 'not_selected_in_stage_1':
            continue
        errors.add(' | '.join([blocked, *sorted(reasons)]), status=status, subject=row['PTID'], epi=epi,
                   t1=t1, session=', '.join(sorted(sessions)), evidence=audit if reasons else bind_dir / binding.NAMES['epi'])


def bids(args):
    with stage_folder(args.study, '02-bids') as folder:
        if args.philips_nfq and args.action != 'convert':
            raise ValueError('Use --philips-nfq with convert to prepare a new BIDS dataset.')
        if args.mayo_qc and args.action != 'convert':
            raise ValueError('Use --mayo-qc with convert to prepare a new BIDS dataset.')
        nifti_dir, selection_path = input_paths(args)
        if args.action == 'convert':
            bids_root, receipt = conversion_inputs(args, selection_path)
            bids_root = bids_root.expanduser()
            if bids_root.is_symlink():
                raise ValueError('Conversion requires a new BIDS destination. Use bind for an existing dataset.')
            return convert_images(args, bids_root.resolve(), nifti_dir, receipt)
        previous = None if args.bids else read_handoff(args.study)
        bids_root = previous.root if previous else args.bids or study_bids(args.study) or args.study / 'bids'
        bids_root = bids_root.expanduser().resolve()
        bind_dir = args.binding_dir
        if previous and previous.action == 'bind' and not bind_dir:
            bind_dir = previous.receipt.parent
        if not bids_root.is_dir():
            raise ValueError(f'Missing BIDS directory: {bids_root}')
        description = bids_root / 'dataset_description.json'
        generators = binding.read_json(description).get('GeneratedBy', []) if description.is_file() else []
        manifest = bids_root / EVIDENCE / 'conversion.json'
        conversion = binding.read_json(manifest) if manifest.is_file() else {}
        if not args.selection and not selection_path.is_file() and conversion.get('selection'):
            selection_path = existing(conversion['selection'])
        receipt, selection = selection_receipt(args.study, selection_path)
        outputs = selection['outputs']
        if conversion.get('source_layout') == 'Original' and conversion['selection_sha256'] is None:
            if not args.evidence or existing(args.evidence).is_relative_to(bids_root):
                raise ValueError('Binding a standalone NIfTI import requires independent --evidence from outside BIDS.')
            evidence = existing(args.evidence)
        elif any(g.get('Name') == GENERATOR for g in generators) or manifest.is_file():
            if conversion.get('session_scheme') == 'image_ids' and selection.get('kind') == SELECTION_VERSION:
                evidence = existing(manifest.parent / 'conversion-hashes.csv')  # Replayed by the paired binder.
            else:
                evidence = verify_conversion(bids_root, receipt)
            if args.evidence and existing(args.evidence) != evidence:
                raise ValueError('Use the conversion evidence recorded with this BIDS dataset.')
        else:
            captured = folder / 'conversion-hashes.csv'  # Historical external conversion receipts.
            fallback = captured if captured.exists() else args.study / 'review/conversion-hashes.csv'
            evidence = existing(args.evidence or fallback)
        bind_dir = (bind_dir or binding_folder(folder, bids_root)).expanduser().resolve()
        bound = bind_dir / '07.binding-receipt.json'
        if not bound.is_file() and not (bind_dir / 'settings.json').is_file():
            new_output(bind_dir, [bids_root, receipt, evidence])
            bind_dir.mkdir(parents=True)
        config = settings(bind_dir / 'settings.json', dict(
            images=outputs['candidates']['path'], epi_manifest=outputs['epi']['path'],
            pairing_receipt=receipt, bids_roots=[bids_root], hash_evidence=[evidence], output_dir=bind_dir))
        if bound.exists():
            saved = binding.proof_files(bound)['outputs']
            # A binding receipt covers the converted files, but not the original
            # Mayo backup or raw QC tables. Replay their evidence on rebind too.
            if (conversion.get('phase_encoding') or {}).get('repairs'):
                verify_conversion(bids_root, receipt)
            for plan in binding.read_json(saved['plans']['path']):
                binding.verify_plan(bound, plan['epi_key'])
            summary = binding.read_json(saved['summary']['path'])
        else:
            summary = binding.run(config)
        report_binding_holds(bind_dir, args.errors, conversion.get('phase_encoding'))
        print(f"Verified pairs: {summary['preprocessing_ready']}. Review {bind_dir}")
        if not summary['preprocessing_ready']:
            raise ValueError('No pairs are ready for imaging. See 04.epi-execution-manifest.csv.')
        save_handoff(args.study, 'bind', bids_root, bound)


def main():
    cli = parser(__doc__, ('convert', 'bind'))
    cli.add_argument('nifti_dir', metavar='NIFTI_DIR', nargs='?', type=Path,
                     help='Participant NIfTI input for convert (default: study/nifti_from_dicom)')
    for flag, label in [('selection', 'Existing Step 1 selection receipt'),
                        ('dicom', 'Extracted IDA download root or participant directory to search recursively (direct DICOM input with convert)'),
                        ('philips-nfq', 'Stage 1 NFQ table for reviewed Philips slice timing in a fresh paired dataset'),
                        ('mayo-qc', 'Opt in to restoring missing BOLD directions with the Step 1 Mayo GO/2 QC table (convert only)'),
                        ('bids', 'New conversion destination or existing dataset (bind defaults to the recorded output)'),
                        ('evidence', 'Independent conversion hash CSV or source-mapping JSON'),
                        ('binding-dir', 'Fresh output folder when revising an existing binding')]:
        cli.add_argument('--' + flag, type=Path, help=label)
    args = cli.parse_intermixed_args()
    if args.nifti_dir is not None:
        if args.action == 'bind':
            cli.error('bind reads the BIDS dataset. Supply NIFTI_DIR with convert.')
        if args.action == 'convert' and args.dicom:
            cli.error('Choose one conversion source: NIFTI_DIR or --dicom.')
    run(cli, bids, args=args, stage='02-bids')


if __name__ == '__main__':
    main()
