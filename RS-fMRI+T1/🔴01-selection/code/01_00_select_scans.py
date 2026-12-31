"""Choose ADNI images using their source QC, image IDs and acquisition dates."""
from importlib import import_module
import sys
from time import monotonic
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._console import terminal
from support.start._events import ExecutionEvents
from support.start._step_paths import selected_data, step_path, study_folders
from support.start._study import existing, parser, run, settings, step_folder
from support.pipeline._participant_metadata import publish_selection
from support.pipeline._shared import proof_files, read, snapshot, verify_bundle
qc = import_module('🔴01-selection.code.source_qc._01_01_audit_source_qc')
selection = import_module('🔴01-selection.code.image_selection._01_04_select_images')


def select(args):
    data = args.study
    events = args.events
    target = step_path(data, args.step, args.step_dir)
    folders = study_folders(data, selection=target)
    tables = (args.tables or folders.tables).expanduser().resolve()
    inputs = folders.collections
    if args.epi or args.t1:
        inputs = f"EPI {args.epi or inputs / 'EPI.csv'}  ·  T1w {args.t1 or inputs / 'T1.csv'}"
    events.emit('start', 'Select scans', study=str(data), original=str(inputs),
                tables=str(tables), destination=str(step_path(data, args.step, args.step_dir)), batch_id=data.name)
    warnings = []
    sources = {'MRIQC': existing(args.mriqc or tables / 'MRIQC.csv')}
    for name, override, filename in [('ADNI3_QC', args.adni3_qc, 'MAYO_ADNI3.csv'),
                                     ('GO2_QC', args.go2_qc, 'MAYO_GO2.csv'),
                                     ('DELETED', args.deleted, 'DELMRSCANS.csv')]:
        if override or (tables / filename).is_file():
            sources[name] = existing(override or tables / filename)
        elif name != 'DELETED':
            warnings.append(f'Source QC has no {filename}. Check whether this table applies to your study.')
    nfq_paths = args.nfq or ([tables / 'NFQ.csv'] if (tables / 'NFQ.csv').is_file() else [])
    nfq = {str(i): existing(path) for i, path in enumerate(nfq_paths, 1)}
    if not nfq:
        warnings.append('No NFQ table supplied. EPI scans lack documented NFQ grades.')
    for warning in warnings:
        if events.console is None:
            print(warning)
        else:
            events.emit('warning', warning)
    collections = [dict(modality=m, path=str(existing(path or folders.collections / (m + '.csv'))))
                   for m, path in [('T1', args.t1), ('EPI', args.epi)]]
    events.emit('check', '✓ Collection exports and QC files located')
    with step_folder(args) as folder:
        images = selected_data(data)
        legacy = images.name == 'images'
        records = folder if legacy else images
        qdir = records / 'source-qc'
        records.mkdir(mode=0o700, exist_ok=True)
        cfg = dict(collections=collections, source_qc=qdir, output_dir=images)
        if args.exclusions:
            cfg['confirmed_exclusions'] = existing(args.exclusions)
        config = settings(records / 'selection.json', cfg)
        if qdir.exists():
            previous = verify_bundle(qdir, 'source_qc_v1')
            if previous['inputs_sha256'] != snapshot([*sources.values(), *nfq.values()]):
                raise ValueError('Source QC inputs changed. Use a new study folder.')
        else:
            qc.process(sources, nfq, qdir)
        events.emit('check', '✓ Source QC checked')
        if not (images / '07.run-manifest.json').exists():
            last_update = 0

            def progress(completed, total):
                nonlocal last_update
                now = monotonic()
                if completed in (0, total) or now - last_update >= 0.1:
                    events.emit('pair', 'Matching EPI scans', completed=completed, total=total)
                    last_update = now

            selection.run(config, progress=progress if events.console else None, stage_output=not legacy)
        receipt = images / '07.run-manifest.json'
        proof = proof_files(receipt)
        summary = proof['summary']
        publish_selection(images, receipt, proof)
        review = images / '05.pairing-review.csv'
        held = read(review) if review.is_file() else []
        for row in held:
            args.errors.add(row['READINESS_BLOCKERS'], status='Held', subject=row['PTID'],
                            epi=row['EPI_IMAGE_ID'], t1=row['PROPOSED_T1_IMAGE_ID'], evidence=review)
        if held:
            events.emit('warning', f'{len(held):,} EPI scans held for review · {review}', count=len(held))
        download = images / '09.download-candidates.txt'
        mapping = Path(proof['outputs']['mapping']['path'])
        if events.console is None:
            print(f"Download list: {download} · Download tiers: {summary['download_tiers']} · "
                  f"Selected pairs: {summary['selected_pairs']} · Held: {len(held)} · Session mapping: {mapping}")
        else:
            counts = summary['download_by_modality']
            events.emit('verified', 'Selection verified', participants=summary['selected_participants'],
                        pairs=summary['selected_pairs'], held=len(held), epi=counts.get('EPI', 0),
                        t1=counts.get('T1', 0), download=str(download), mapping=str(mapping))


def main():
    cli = parser(__doc__, step='Step01')
    cli.epilog = 'Place EPI.csv, T1.csv and QC tables under Step01_selection/1.clinical-data/.'
    for flag, meaning in [
        ('tables', 'Directory containing the QC tables'),
        ('mriqc', 'Acquisition registry (MRIQC.csv)'),
        ('adni3-qc', 'ADNI3 MRI grades (MAYO_ADNI3.csv)'),
        ('go2-qc', 'ADNI GO/2 MRI grades (MAYO_GO2.csv)'),
        ('deleted', 'Optional scan deletion records (DELMRSCANS.csv)'),
        ('exclusions', 'Confirmed study exclusions with acquisition details and reasons'),
        ('t1', 'T1 collection (T1.csv)'), ('epi', 'Resting-state collection (EPI.csv)'),
    ]:
        cli.add_argument('--' + flag, type=Path, help=meaning)
    cli.add_argument('--nfq', type=Path, action='append', help='NFQ CSV, repeat for multiple exports')
    args = cli.parse_args()
    args.events = ExecutionEvents(console=terminal(step=1))
    try:
        run(cli, select, args=args, stage='01-selection')
    except KeyboardInterrupt:
        args.events.emit('cancelled', 'Scan selection interrupted')
        raise
    except (Exception, SystemExit):
        args.events.emit('error', 'Scan selection failed')
        raise
    args.events.finish()


if __name__ == '__main__':
    main()
