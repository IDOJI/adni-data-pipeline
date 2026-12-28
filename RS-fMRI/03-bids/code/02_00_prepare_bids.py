"""Convert selected DICOMs to participant NIfTIs, organize BIDS sessions and verify EPI–T1 pairs."""
from importlib import import_module
import sys
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'support/start'))

from support.study import existing, parser, run, selection_receipt, settings, stage_folder, study_bids
from _shared import new_output, read
SELECTION_VERSION = import_module('01-selection.code.image_selection.01_05_selection_identity').VERSION
_convert_dicom = import_module('03-bids.code.02_03_convert_dicom')
EVIDENCE = _convert_dicom.EVIDENCE
GENERATOR = _convert_dicom.GENERATOR
convert = _convert_dicom.convert
verify_conversion = _convert_dicom.verify_conversion
convert_original_to_bids = import_module('03-bids.code.02_25_original_to_bids').convert_original_to_bids
binding = import_module('03-bids.code.bids_identity.02_26_bind_pairs')


def input_paths(args):
    nifti_dir = (args.nifti_dir or args.study / 'nifti_from_dicom').expanduser().resolve()
    receipt = args.selection or args.study / '01-selection/images/07.run-manifest.json'
    if not args.selection and not receipt.is_file() and args.action == 'convert' and not args.dicom:
        manifest = nifti_dir / EVIDENCE / 'conversion.json'
        if manifest.is_file():
            receipt = existing(binding.read_json(manifest)['selection'])
    return nifti_dir, receipt.expanduser().resolve()


def conversion_inputs(args, folder, selection):
    receipt = existing(selection) if args.selection or selection.is_file() else None
    paired = receipt is not None and binding.read_json(receipt).get('kind') == SELECTION_VERSION
    if paired:
        return args.bids or args.study / 'bids', receipt
    if not args.legacy_date_sessions:
        raise ValueError('BIDS conversion requires the Step 1 Image ID mapping. Run Step 1 or supply its receipt with --selection.')
    return args.bids or folder / 'rawdata', receipt


def convert_images(args, bids_root, nifti_dir, selection):
    writing_nifti = args.action == 'nifti'
    destination = nifti_dir if writing_nifti else bids_root
    options = dict(philips_nfq=args.philips_nfq, mayo_qc=args.mayo_qc)
    if writing_nifti or args.dicom:
        receipt, _ = selection_receipt(args.study, selection)
        dicom = (args.dicom or args.study / 'LONI_download/sourcedata').expanduser().resolve()
        done, total = convert(receipt, dicom, destination, original=writing_nifti, **options)
    else:
        done, total = convert_original_to_bids(selection, nifti_dir, destination, **options)
    audit = destination / EVIDENCE / 'conversion-audit.tsv'
    for row in read(audit):
        if row['status'] != 'converted':
            image = {'epi' if row['MODALITY'] == 'EPI' else 't1': row['IMAGE_ID']}
            args.errors.add(row['reason'], status='Held', subject=row['PTID'],
                            session=row.get('bids_session_id', ''), evidence=audit, **image)
    print(f'Converted {done}/{total} Image IDs. See {audit}')
    if done != total:
        raise ValueError('Some images are held or missing. Review the conversion audit.')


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
        if args.action == 'nifti':
            return convert_images(args, None, nifti_dir, selection_path)
        if args.action == 'convert':
            bids_root, receipt = conversion_inputs(args, folder, selection_path)
            bids_root = bids_root.expanduser()
            if bids_root.is_symlink():
                raise ValueError('Conversion requires a new BIDS destination. Use bind for an existing dataset.')
            return convert_images(args, bids_root.resolve(), nifti_dir, receipt)
        bids_root = args.bids or study_bids(args.study) or args.study / 'bids'
        bids_root = bids_root.expanduser().resolve()
        receipt, selection = selection_receipt(args.study, args.selection)
        outputs = selection['outputs']
        if not bids_root.is_dir():
            raise ValueError(f'Missing BIDS directory: {bids_root}')
        description = bids_root / 'dataset_description.json'
        generators = binding.read_json(description).get('GeneratedBy', []) if description.is_file() else []
        manifest = bids_root / EVIDENCE / 'conversion.json'
        conversion = binding.read_json(manifest) if manifest.is_file() else {}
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
        bind_dir = (args.binding_dir or folder / 'binding').expanduser().resolve()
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


def main(*, action=None, description=__doc__):
    if action == 'nifti':
        cli = parser(description)
        cli.set_defaults(action=action)
        cli.add_argument('nifti_dir', metavar='NIFTI_DIR', nargs='?', type=Path,
                         help='NIfTI output folder (default: study/nifti_from_dicom)')
        cli.add_argument('--dicom', type=Path, help='Extracted DICOM root (default: study/LONI_download/sourcedata)')
        cli.add_argument('--selection', type=Path, help='Existing selection receipt')
        cli.set_defaults(bids=None, philips_nfq=None, mayo_qc=None)
        args = cli.parse_intermixed_args()
        return run(cli, bids, args=args, stage='02-dicom-to-nifti')

    cli = parser(description, ('nifti', 'convert', 'bind'))
    cli.add_argument('nifti_dir', metavar='NIFTI_DIR', nargs='?', type=Path,
                     help='Directory to write with nifti or read with convert (default: study/nifti_from_dicom)')
    cli.add_argument('--legacy-date-sessions', action='store_true',
                     help='Allow date-based conversion without a current Step 1 Image ID mapping')
    for flag, label in [('selection', 'Existing Step 1 selection receipt'),
                        ('dicom', 'Extracted IDA download root or participant directory to search recursively (direct DICOM input with convert)'),
                        ('philips-nfq', 'Stage 1 NFQ table for reviewed Philips slice timing in a fresh paired dataset'),
                        ('mayo-qc', 'Opt in to restoring missing BOLD directions with the Step 1 Mayo GO/2 QC table (convert only)'),
                        ('bids', 'New conversion destination or existing BIDS dataset'),
                        ('evidence', 'Independent conversion hash CSV or source-mapping JSON'),
                        ('binding-dir', 'Fresh folder for revised binding results')]:
        cli.add_argument('--' + flag, type=Path, help=label)
    args = cli.parse_intermixed_args()
    if args.legacy_date_sessions and args.action != 'convert':
        cli.error('--legacy-date-sessions is available only with convert.')
    if args.nifti_dir is not None:
        if args.action == 'bind':
            cli.error('bind reads the BIDS dataset. Supply NIFTI_DIR with nifti or convert.')
        if args.action == 'convert' and args.dicom:
            cli.error('Choose one conversion source: NIFTI_DIR or --dicom.')
    run(cli, bids, args=args, stage='02-bids')


if __name__ == '__main__':
    main()
