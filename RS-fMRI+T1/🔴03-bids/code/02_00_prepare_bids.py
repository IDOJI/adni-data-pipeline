"""Rename participant NIfTI/JSON pairs as BIDS sessions without rewriting the files."""
from importlib import import_module
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from support.start._study import parser, read_handoff, run, stage_folder

source = import_module('🔴03-bids.code._02_25_original_to_bids')


def input_folder(study, explicit):
    if explicit:
        root = explicit.expanduser().absolute()
        read_handoff(study, nifti=True, pinned=str(root / source.EVIDENCE / 'conversion.json'))
        return root
    nested = study / 'nifti_from_dicom'
    previous = read_handoff(study, nifti=True)
    candidates = [study, nested]
    if previous and previous.root not in candidates:
        candidates.append(previous.root)
    roots = [root for root in candidates if source.has_participants(root)]
    if len(roots) > 1:
        raise ValueError('Participant folders found in multiple input locations. Specify NIFTI_DIR.')
    if roots:
        return roots[0]
    return previous.root if previous else nested


def bids(args):
    study = args.study
    for path in (study / 'metadata', study / '02-bids', study / '02-bids/.running.lock'):
        if path.is_symlink():
            raise ValueError(f'Redirected study path: {path}')
    with stage_folder(study, '02-bids'):
        original = input_folder(study, args.nifti_dir)
        destination = (args.bids or study / 'bids').expanduser().absolute()
        count, mapping = source.rename_to_bids(study, original, destination)
        print(f'Renamed {count} acquisitions. See {mapping}')


def main():
    cli = parser(__doc__)
    cli.set_defaults(action='convert')
    cli.add_argument('nifti_dir', metavar='NIFTI_DIR', nargs='?', type=Path,
                     help='Participant folders (auto-detected in the study or the recorded Step 2 output)')
    cli.add_argument('--bids', type=Path, help='New BIDS destination on the same filesystem')
    args = cli.parse_intermixed_args()
    if str(args.nifti_dir) in ('original', 'nifti', 'convert', 'bind') and not args.nifti_dir.is_dir():
        cli.error('Step 3 takes the study folder and optionally a NIfTI directory.')
    run(cli, bids, args=args, stage='03-bids')


if __name__ == '__main__':
    main()
