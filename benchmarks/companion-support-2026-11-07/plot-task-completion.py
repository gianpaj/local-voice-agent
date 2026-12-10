#!/usr/bin/env python3
"""Regenerate the appendable retail task-duration line chart. No inference/network.

Input: task-completion-timing/task-results.csv (one task row per recorded run).
Requires Matplotlib; all other validation/aggregation uses the standard library.
"""
import csv
from datetime import date
import hashlib
import json
import math
from pathlib import Path
import statistics
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'task-completion-timing'
CSV = DATA / 'task-results.csv'
ASSETS = ROOT / 'assets'
METADATA = ('run_date', 'model', 'quantization', 'runtime', 'context_tokens', 'kv_cache', 'thinking')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def percentile(values, fraction):
    values = sorted(values)
    position = fraction * (len(values) - 1)
    low, high = math.floor(position), math.ceil(position)
    return values[low] + (values[high] - values[low]) * (position - low)


def summarize(path=CSV, verify_sources=True):
    expected = set(json.loads((ROOT / 'fixtures/retail10.json').read_text())['selected_task_ids'])
    groups, keys = {}, set()
    with path.open(newline='') as stream:
        for row in csv.DictReader(stream):
            key = row['run_id'], row['task_id']
            if key in keys:
                raise ValueError(f'Duplicate run/task: {key}')
            keys.add(key)
            if not row['run_id'] or row['task_id'] not in expected:
                raise ValueError(f'Invalid run/task: {key}')
            date.fromisoformat(row['run_date'])
            duration, reward = float(row['duration_seconds']), float(row['reward'])
            if not math.isfinite(duration) or duration <= 0 or reward not in (0, 1):
                raise ValueError(f'Invalid duration/reward: {key}')
            if verify_sources:
                source = (ROOT / row['source']).resolve()
                if not source.is_relative_to(ROOT) or digest(source) != row['source_sha256']:
                    raise ValueError(f'Source hash/path mismatch: {key}')
                original = json.loads(source.read_text())
                if (original['task_id'] != row['task_id']
                        or original['duration'] != duration
                        or original['reward_info']['reward'] != reward
                        or original['termination_reason'] != row['termination_reason']):
                    raise ValueError(f'CSV/source mismatch: {key}')
            row['seconds'], row['passed'] = duration, reward == 1
            group = groups.setdefault(row['run_id'], [])
            if group and any(row[k] != group[0][k] for k in METADATA):
                raise ValueError(f'Inconsistent run metadata: {row["run_id"]}')
            group.append(row)
    if not groups:
        raise ValueError('No task rows')
    result = []
    for run_id, rows in groups.items():
        if {r['task_id'] for r in rows} != expected:
            raise ValueError(f'Incomplete task cohort: {run_id}; need all frozen IDs, including failures')
        durations = [r['seconds'] for r in rows]
        result.append({'run_id': run_id, **{k: rows[0][k] for k in METADATA},
                       'tasks': len(rows), 'passed': sum(r['passed'] for r in rows),
                       'mean_seconds': statistics.mean(durations),
                       'p95_seconds': percentile(durations, .95),
                       'min_seconds': min(durations), 'max_seconds': max(durations)})
    return sorted(result, key=lambda row: (row['run_date'], row['run_id']))


def main():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'svg.fonttype': 'none', 'svg.hashsalt': 'retail-task-duration-v1',
                         'font.family': 'DejaVu Sans', 'font.size': 11})
    rows = summarize()
    DATA.mkdir(exist_ok=True)
    ASSETS.mkdir(exist_ok=True)
    with (DATA / 'run-summary.csv').open('w') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    values = {
        'metric': 'Whole retail simulation duration until conversation end, not necessarily task success',
        'unit': 'seconds', 'direction': 'lower is faster',
        'includes': ['local candidate generation', 'customer-simulator waits', 'benchmark tool execution'],
        'excludes': ['post-task grading', 'STT/TTS/audio'],
        'cohort': 'All ten frozen retail tasks per run, including failed outcomes',
        'p95_method': 'Linear interpolation at 0.95 * (n - 1); not a confidence interval',
        'x_axis': 'Recorded runs in date/run-ID order; categorical, not a continuous size/precision axis',
        'source_csv_sha256': digest(CSV), 'runs': rows,
    }
    (ASSETS / 'task-completion-timing.json').write_text(json.dumps(values, indent=2) + '\n')
    fig, axis = plt.subplots(figsize=(max(10.5, len(rows) * 2.8), 7.5))
    fig.subplots_adjust(left=.10, right=.95, top=.80, bottom=.33)
    fig.suptitle('Retail task duration — mean and p95', x=.10, y=.96, ha='left',
                 fontsize=21, fontweight='bold', color='#142536')
    fig.text(.10, .90, 'All task attempts included · lower is faster · recorded text benchmark runs',
             fontsize=11, color='#465467')
    xs = list(range(len(rows)))
    for key, label, color, marker in [('mean_seconds', 'Mean', '#2166ac', 'o'),
                                      ('p95_seconds', 'p95', '#c35b18', 'D')]:
        series = [r[key] for r in rows]
        axis.plot(xs, series, color=color, marker=marker, markersize=8, linewidth=2.5, label=label)
        for x, value in zip(xs, series):
            axis.annotate(f'{value:.1f} s', (x, value), xytext=(0, 11),
                          textcoords='offset points', ha='center', color=color, fontweight='bold')
    labels = [f'{r["model"]} · {r["quantization"]}\n'
              f'{r["runtime"]} · ctx {int(r["context_tokens"]):,} · KV {r["kv_cache"]}\n'
              f'{r["run_date"]} · n={r["tasks"]} · passed {r["passed"]}/{r["tasks"]}' for r in rows]
    axis.set_xticks(xs, labels)
    axis.set_xlim(-.35, max(len(rows) - 1, .1) + .35)
    axis.set_ylim(0, max(r['p95_seconds'] for r in rows) * 1.24)
    axis.set_ylabel('Whole task duration (seconds)')
    axis.grid(axis='y', color='#dbe2ea', linewidth=.8)
    axis.spines[['top', 'right']].set_visible(False)
    axis.legend(loc='upper left', frameon=False, ncol=2)
    fig.text(.10, .17, 'Duration includes local LLM + customer simulator + tools; excludes post-task grading and audio.',
             fontsize=10, color='#465467')
    fig.text(.10, .125, 'Failed tasks stay in the timing cohort. A faster mean does not imply a higher task success rate.',
             fontsize=10, color='#465467')
    fig.text(.10, .08, 'Only 10 tasks per run: interpolated p95 is descriptive. Interactive histories and simulator waits differ.',
             fontsize=10, color='#465467')
    png, svg = ASSETS / 'task-completion-timing.png', ASSETS / 'task-completion-timing.svg'
    fig.savefig(png, dpi=160, facecolor='white', metadata={'Software': 'Matplotlib'})
    fig.savefig(svg, facecolor='white', metadata={'Date': None, 'Creator': 'plot-task-completion.py'})
    plt.close(fig)
    tree = ET.parse(svg)
    root = tree.getroot()
    ns = '{http://www.w3.org/2000/svg}'
    title = ET.Element(ns + 'title', {'id': 'chart-title'})
    title.text = 'Mean and p95 whole-task duration for recorded retail benchmark runs'
    desc = ET.Element(ns + 'desc', {'id': 'chart-desc'})
    desc.text = '; '.join(f'{r["model"]} {r["quantization"]}: mean {r["mean_seconds"]:.1f}s, '
                         f'p95 {r["p95_seconds"]:.1f}s; {r["passed"]}/{r["tasks"]} passed' for r in rows)
    root.insert(0, title)
    root.insert(1, desc)
    root.set('role', 'img')
    root.set('aria-labelledby', 'chart-title chart-desc')
    tree.write(svg, encoding='utf-8', xml_declaration=True)
    print(f'Chart regenerated from {sum(r["tasks"] for r in rows)} task rows / {len(rows)} runs.')


if __name__ == '__main__':
    main()
