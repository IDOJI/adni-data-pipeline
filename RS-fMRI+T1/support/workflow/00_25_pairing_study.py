#!/usr/bin/env python3
"""Run a private anatomical-reference study across Steps 1, 3, 4, 5 and 6."""
from importlib import import_module
import sys
from pathlib import Path
import argparse
from collections import Counter
import json
import math
import platform
from statistics import mean
import subprocess
from tempfile import TemporaryDirectory

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

HERE = Path(__file__).resolve().parent
from support.pipeline._shared import finish, new_output, read, sha, snapshot, unchanged, verify_bundle, write
from support.workflow._pairing_cohort import ARMS, PLAN_FIELDS, RECEIPT, SEED, compare, pilot, verify_inputs
proof_files = import_module('🔴04-preprocessing-fMRIPrep.a-preparation.code.bids_identity._02_26_bind_pairs').proof_files


def directory(path):
    return Path(path).expanduser().resolve()


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(dest='action', required=True)

    def action(name, help_text):
        cmd = actions.add_parser(name, description=help_text, help=help_text)
        cmd.add_argument('--out', type=directory, required=True, help='New private directory outside the checkout')
        return cmd

    a = action('compare-pairing', 'Replay five date windows and a same-day-or-earlier sensitivity check.')
    a.add_argument('study', type=directory)
    a.add_argument('--observations', type=directory, help='Reviewed pair outcomes and optional clinical fields')
    b = action('plan-paired-pilot', 'Create two Step 1 studies for previously unprocessed participants.')
    b.add_argument('study', type=directory)
    b.add_argument('--history', type=directory, required=True, help='Reviewed processing history by participant')
    b.add_argument('--prior-study', type=directory, action='append', default=[], help='Additional study to check')
    b.add_argument('--target', type=int, default=20)
    b.add_argument('--seed', type=int, default=SEED)
    check = action('verify-paired-inputs', 'Match the two Step 4A bindings and source hashes before preprocessing.')
    check.add_argument('plan', type=directory)
    review = action('prepare-paired-review', 'Prepare masked inspection panels after Step 4B.')
    review.add_argument('plan', type=directory)
    c = action('evaluate-paired-fc', 'Verify the two Step 6 exports and compare pre-ComBat 4S256 FC.')
    c.add_argument('plan', type=directory)
    c.add_argument('--review', type=directory, help='Masked review bundle')
    c.add_argument('--ratings', type=directory, help='Completed copy of the masked ratings sheet')
    c.add_argument('--failures', type=directory, help='Explicitly documented failures missing from Step 6')
    c.add_argument('--half-width', type=float, default=.01, help='Precision target for planning, in Pearson r units')
    d = action('paper-report', 'Rebuild aggregate tables and figures from checked study bundles.')
    d.add_argument('comparison', type=directory)
    d.add_argument('--evaluation', type=directory)
    return cli


def load_bundle(path, kind, inputs):
    receipt = path / 'artifact.json'
    inputs.update(snapshot([receipt]))
    bundle = verify_bundle(path, kind)
    unchanged(bundle['inputs_sha256'])
    for name, digest in bundle['outputs_sha256'].items():
        inputs[str(path / name)] = digest
    return bundle['summary']


def paired(args, out, inputs):
    manifest = load_bundle(args.plan, 'plan-paired-pilot', inputs)
    plan = read(args.plan / 'plan.tsv', PLAN_FIELDS)
    if not plan or len(plan) != len({r['ptid'] for r in plan}) or len(plan) != manifest['selected']:
        raise ValueError('An eligible, unique participant plan is required.')
    for arm in ARMS:
        receipt = args.plan / arm / RECEIPT
        if sha(receipt) != manifest['arm_receipts'][arm]:
            raise ValueError('Experimental arm receipt changed.')
        proof_files(receipt)
        inputs.update(snapshot([receipt]))
    key = inputs[str(args.plan / 'artifact.json')]
    if args.action == 'verify-paired-inputs':
        result = verify_inputs(args.plan, out, inputs, plan)
    elif args.action == 'prepare-paired-review':
        from support.workflow._paired_review import prepare
        result = prepare(args, out, inputs, plan)
    else:
        from support.workflow._paired_connectivity import evaluate
        if bool(args.review) != bool(args.ratings):
            raise ValueError('Supply --review and --ratings together.')
        if not math.isfinite(args.half_width) or args.half_width <= 0:
            raise ValueError('Choose a positive finite precision target.')
        ratings, agreement = {}, None
        if args.review:
            from support.workflow._paired_review import load_reviews
            review = load_bundle(args.review, 'prepare-paired-review', inputs)
            if review['plan_sha256'] != key:
                raise ValueError('Ratings belong to a different plan.')
            ratings, agreement = load_reviews(args.review, args.ratings, inputs)
        result = evaluate(args, out, inputs, plan, ratings)
        result['review'] = agreement
    return dict(result, plan_sha256=key, selection_sha256=manifest['selection_sha256'])


def report(args, out, inputs):
    from support.workflow._pairing_figures import render
    info = load_bundle(args.comparison, 'compare-pairing', inputs)
    counts = read(args.comparison / 'policy_counts.tsv')
    decisions = read(args.comparison / 'decisions.tsv')
    reasons = Counter((r['policy'], r['decision'], r['reason']) for r in decisions)
    write(out / 'selection_reasons.tsv',
          [dict(policy=k[0], decision=k[1], reasons=k[2], epis=v) for k, v in sorted(reasons.items())])
    for file in ('policy_counts.tsv', 'composition.tsv'):
        (out / file).write_bytes((args.comparison / file).read_bytes())
    lines = ['# Anatomical reference study', '', '## BOLD inventory', '',
             'Counts describe metadata selection. Completions require a documented outcome for the exact pair.', '',
             '| Policy | People | BOLD | People with ≥2 dates | Added people | Added BOLD | Held BOLD | Documented completions |',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in counts:
        lines.append('| ' + ' | '.join(r[k] for k in ('policy', 'participants', 'epis', 'longitudinal',
                     'added_participants', 'added_epis', 'held', 'observed_completed')) + ' |')
    if not info['has_observations']:
        lines.extend(['', 'No observed outcome records were provided. Actual completions are unknown.'])
    metrics = []
    if args.evaluation:
        stats = load_bundle(args.evaluation, 'evaluate-paired-fc', inputs)
        if info['selection_sha256'] != stats['selection_sha256']:
            raise ValueError('The comparison and pilot use different Step 1 inventories.')
        metrics = [r for r in read(args.evaluation / 'paired_metrics.tsv') if r['status'] == 'comparable']
        attempts = read(args.evaluation / 'attempts.tsv')
        flow = Counter((r['arm'], r['status']) for r in attempts)
        write(out / 'pilot_flow.tsv', [dict(arm=k[0], status=k[1], runs=n) for k, n in sorted(flow.items())])
        summaries = []
        for arm in ARMS:
            for metric in ('dice', 'min_coverage', 'mean_fd', 'dvars', 'duration_sec', 'seconds'):
                values = [float(r[metric]) for r in attempts if r['arm'] == arm and r[metric]]
                summaries.append(dict(arm=arm, metric=metric, n=len(values), mean=mean(values) if values else ''))
        write(out / 'pilot_qc.tsv', summaries)
        (out / 'pilot_summary.json').write_text(json.dumps(stats, indent=2, allow_nan=False) + '\n')
        lines.extend(['', '## Paired pilot', '',
                      f"Observed {stats['observed_runs']} of {stats['planned_runs']} planned runs. "
                      f"{len(metrics)} participants had two comparable FC matrices.",
                      '', '| Comparison | Participants | Mean absolute difference in r | 95% interval |',
                      '|---|---:|---:|---|'])
        for field, label in [('technical_mae', 'Technical'), ('reviewed_mae', 'Both registration ratings passed')]:
            result = stats[field]
            mean_label = f"{result['mean']:.5f}" if result['n'] else 'Unavailable'
            ci = ' to '.join(f'{v:.5f}' for v in result['ci95']) if result['ci95'] else 'Unavailable'
            lines.append(f"| {label} | {result['n']} | {mean_label} | {ci} |")
        lines.extend(['', 'See [run status](pilot_flow.tsv) and [QC and time](pilot_qc.tsv). '
                      'Seconds sum recorded attempts across all three tools, including retries. '
                      'Missing measures have no contribution to the corresponding mean.',
                      '', 'Each participant contributes one BOLD scan. Intervals describe sample uncertainty. '
                      'This exploratory analysis does not establish equivalence or final clinical eligibility.'])
    figures = render(out, counts, metrics)
    lines.extend(['', '## Figures', ''])
    lines.extend(f'![{Path(name).stem.replace("_", " ").capitalize()}]({name})\n' for name in figures)
    lines.append('Private draft. Review small groups, data use and publication requirements before sharing.')
    (out / 'report.md').write_text('\n'.join(lines) + '\n')
    return dict(policies=len(counts), comparable_pairs=len(metrics), figures=figures,
                selection_sha256=info['selection_sha256'])


def execute(args):
    paths = [getattr(args, name) for name in ('history', 'observations', 'ratings', 'failures')
             if getattr(args, name, None)]
    if hasattr(args, 'study'):
        paths.append(args.study / RECEIPT)
    inputs = snapshot(paths)
    source_dirs = [getattr(args, k) for k in ('plan', 'review', 'comparison', 'evaluation') if getattr(args, k, None)]
    dest = new_output(args.out, [*paths, *source_dirs])
    code = [Path(__file__), *(HERE / f for f in ('_pairing_cohort.py', '_paired_connectivity.py',
                                                '_pairing_figures.py', '_paired_review.py') if (HERE/f).exists())]
    provenance = dict(python=platform.python_version(),
                      revision=subprocess.check_output(['git', '-C', HERE, 'rev-parse', 'HEAD'], text=True).strip(),
                      implementation={p.name: sha(p) for p in code})
    action = {'compare-pairing': compare, 'plan-paired-pilot': pilot, 'verify-paired-inputs': paired,
              'prepare-paired-review': paired,
              'evaluate-paired-fc': paired, 'paper-report': report}[args.action]
    dest.parent.mkdir(parents=True, exist_ok=True)
    if action == pilot:
        # Step 1 receipts contain absolute paths. Keep their final locations fixed.
        summary = action(args, dest, inputs)
        finish(dest, args.action, inputs, dict(summary, **provenance))
    else:
        with TemporaryDirectory(dir=dest.parent) as tmp:
            stage = Path(tmp) / 'result'
            stage.mkdir(mode=0o700)
            summary = action(args, stage, inputs)
            finish(stage, args.action, inputs, dict(summary, **provenance))
            stage.rename(dest)
    print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == '__main__':
    cli = parser()
    try:
        execute(cli.parse_args())
    except (OSError, ValueError, KeyError, RuntimeError, TypeError) as exc:
        cli.exit(1, f'Stopped: {exc}\n')
