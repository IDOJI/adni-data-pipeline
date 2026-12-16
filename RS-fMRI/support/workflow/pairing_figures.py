"""Aggregate paired-study figures. No individual trajectories or scan identifiers are drawn."""
from bisect import bisect_left
from collections import defaultdict
import math
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, StrMethodFormatter
import numpy as np


POLICIES = {
    'same_day': 'Same day',
    'days_90': 'Within 90 days',
    'days_180': 'Within 180 days',
    'days_365': 'Within 365 days',
    'unrestricted': 'No date limit',
    'past_only': 'Same day or earlier',
}
GAP_LABELS = ('≤ −366', '−365 to −181', '−180 to −91', '−90 to −1',
              '0', '+1 to +90', '+91 to +180', '+181 to +365', '≥ +366')
INK, MUTED, TEAL, ORANGE = '#173551', '#496174', '#007B75', '#B5511C'


def _figure(title, subtitle, note):
    fig = Figure(figsize=(12, 6.7), dpi=300, facecolor='white')
    FigureCanvasAgg(fig)
    fig.text(.036, .91, title, size=19, weight='bold', color=INK)
    fig.text(.036, .853, subtitle, size=11, color=MUTED)
    fig.text(.036, .087, note, size=9.5, color=INK)
    fig.text(.036, .04, 'Review small cell counts and data-use restrictions before sharing these figures.',
             size=9, color=MUTED)
    return fig


def _panel(fig, left, width, title, rows, labels):
    ax = fig.add_axes((left, .19, width, .49))
    ax.text(0, 1.21, title, transform=ax.transAxes, color=INK, size=12, weight='bold')
    ax.set_yticks(range(len(rows)), labels=labels)
    ax.set_ylim(len(rows) - .5, -.5)
    ax.set_axisbelow(True)
    ax.grid(axis='x', color='#D7E0E6', linewidth=.65)
    for y in range(1, len(rows)):
        ax.axhline(y - .5, linewidth=.5, color='#E8EDF0', zorder=0)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, colors=MUTED, pad=6, labelsize=10)
    return ax


def _retention(counts):
    ordered = sorted(counts, key=lambda r: list(POLICIES).index(r['policy']))
    labels = [POLICIES[r['policy']] for r in ordered]
    fig = _figure('Cohort retention by T1w pairing policy',
                  'Each policy is applied to the same BOLD inventory. A participant can contribute multiple scans.',
                  'Longitudinal participants have ≥2 distinct BOLD dates. Only documented completions of the exact pair count here.')
    for left, title, ticks, columns in [
        (.17, 'A    Participants', labels, [('participants', 'Selected'), ('longitudinal', 'Longitudinal')]),
        (.60, 'B    BOLD acquisitions', [''] * len(labels),
         [('epis', 'Selected'), ('observed_completed', 'Completion documented')]),
    ]:
        ax = _panel(fig, left, .365, title, ordered, ticks)
        for (field, legend), offset, color in zip(columns, (-.17, .17), (INK, TEAL)):
            values = [int(row[field]) for row in ordered]
            bars = ax.barh(np.arange(len(ordered)) + offset, values, height=.27, label=legend, color=color)
            ax.bar_label(bars, labels=[f'{n:,}' for n in values], padding=4, color=color, size=9)
        ax.set_xlim(0, max(1, ax.get_xlim()[1] * 1.14))
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
        ax.xaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
        ax.legend(loc='lower left', bbox_to_anchor=(0, 1.035), frameon=False, ncols=2, borderaxespad=0,
                  handlelength=1.3, columnspacing=1.7, labelcolor=MUTED, fontsize=10)
    return fig


def _number(value):
    if value is None or value == '':
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _metrics(pairs):
    """Summarize within-pair differences, retaining FC results when Dice is unavailable."""
    groups = defaultdict(lambda: defaultdict(list))
    for pair in pairs:
        days = int(pair['signed_gap_days'])
        key = bisect_left((-366, -181, -91, -1, 0, 90, 180, 365), days)
        ref = _number(pair.get('reference_dice'))
        alt = _number(pair.get('alternative_dice'))
        if ref is not None and alt is not None and 0 <= ref <= 1 and 0 <= alt <= 1:
            groups[key]['dice'].append(alt - ref)
        mae = _number(pair.get('mae'))
        if mae is not None and mae >= 0:
            groups[key]['mae'].append(mae)
        r = _number(pair.get('correlation'))
        if r is not None and -1 <= r <= 1:
            groups[key]['correlation'].append(r)
    return groups


def _sensitivity(groups):
    bins = sorted(groups)
    panels = [('dice', 'Registration ΔDice', ORANGE), ('mae', 'FC mean absolute error', TEAL),
              ('correlation', 'FC edge correlation (r)', INK)]
    panels = [p for p in panels if any(p[0] in groups[k] for k in bins)]
    subtitle = 'Median and interquartile range by signed gap (T1w date − BOLD date). Counts show valid pairs per measure.'
    note = 'FC compares the same BOLD scan processed with two T1w references.'
    if any(field == 'dice' for field, _, _ in panels):
        note += ' ΔDice is the paired difference (alternative − same day).'
    fig = _figure('Sensitivity to the anatomical reference', subtitle, note)
    width = .82 / len(panels)
    for i, (field, title, color) in enumerate(panels):
        labels = [GAP_LABELS[k] for k in bins] if i == 0 else [''] * len(bins)
        ax = _panel(fig, .155 + i * width, width - .075, f'{chr(65 + i)}    {title}', bins, labels)
        if i == 0:
            ax.text(-.02, 1.047, 'Gap (days)', ha='right', transform=ax.transAxes, size=10, color=MUTED)
        ax.text(1.08, 1.047, 'n', ha='center', transform=ax.transAxes, size=10, color=MUTED)
        if field == 'dice':
            ax.axvline(0, color=MUTED, linewidth=.85, linestyle='--')
        for y, key in enumerate(bins):
            values = groups[key].get(field, [])
            ax.text(1.08, y, f'{len(values):,}', transform=ax.get_yaxis_transform(), ha='center',
                    va='center', size=9, color=MUTED)
            if values:
                lo, median, hi = np.percentile(values, [25, 50, 75])
                ax.plot([lo, hi], [y, y], color=color, linewidth=2.6)
                ax.plot(median, y, marker='o', markersize=7, color=color, markeredgecolor='white', clip_on=False)
        ax.margins(x=.1)
        left, right = ax.get_xlim()
        if field == 'mae':
            ax.set_xlim(0, right)
        else:
            ax.set_xlim(max(-1, left), min(1, right))
        ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
        ax.ticklabel_format(axis='x', useOffset=False)
    return fig


def render(output: Path, counts: list[dict], pairs: list[dict]) -> list[str]:
    """Write aggregate PNGs to a fresh report directory using the noninteractive Agg canvas."""
    output.mkdir(parents=True, exist_ok=True)
    figures = {'cohort_retention.png': _retention(counts)}
    groups = _metrics(pairs)
    if groups:
        figures['paired_sensitivity.png'] = _sensitivity(groups)
    for name, figure in figures.items():
        with (output / name).open('xb') as stream:
            figure.canvas.print_png(stream)
        figure.clear()
    return list(figures)
