"""Read completed XCP-D records and evaluate cohort QC without launching processing."""
import collections
import datetime as dt
import fcntl
import json
import math
from pathlib import Path
import re
import shutil

import pandas as pd

from support.pipeline._completed_pair import verify_completed_pair
from support.pipeline._imaging_metrics import assess_sessionwise_euler
from support.pipeline._xcpd_contract import KEYS, clean, digest, key, load, run_key, save, sha, table, tsv, unique
from support.workflow._protocol_source import inspect_protocol

MANUAL = ('visual_qc_status', 'visual_qc_reason', 'euler_visual_qc_status',
          'euler_visual_qc_reason', 'phase_review_status', 'phase_review_reason',
          'reviewer', 'review_date', 'review_notes')
PHASE_FIELDS = ('phase_qc_status', 'phase_json_direction', 'phase_mayo_direction', 'phase_expected_direction',
                'phase_mayo_row', 'phase_mriqc_row', 'phase_qc_reason')
QC_POLICY = 'sessionwise-euler-nss-v1'
DEFAULT_UPSTREAM = Path(__file__).resolve().parent


def strict_flag(value):
    token = str(value).strip().lower()
    if token in ('1', '1.0', 'true', 'yes', 'excluded', 'fail'):
        return 1
    if token in ('0', '0.0', 'false', 'no', 'included', 'pass'):
        return 0
    return None


def validate_qc_policy(cfg):
    """Validate scientific policy before creating any runtime state."""
    if cfg.get('qc_policy_version') != QC_POLICY:
        raise ValueError('Use an explicit ' + QC_POLICY + ' configuration with a new run ID/runtime; retain frozen historical configurations')
    if type(cfg.get('euler_min_reference_subjects')) is not int or cfg['euler_min_reference_subjects'] < 3:
        raise ValueError('Set euler_min_reference_subjects to at least 3; the project default is 10')
    if not isinstance(cfg.get('euler_threshold'), (int, float)) or not math.isfinite(cfg['euler_threshold']) or cfg['euler_threshold'] <= 0:
        raise ValueError('Set a finite positive Euler threshold')
    if not (cfg.get('dummy_scans') == 'auto' or type(cfg.get('dummy_scans')) is int and cfg['dummy_scans'] >= 0):
        raise ValueError('dummy_scans must be auto or a nonnegative integer')


def get_mriqc_flag(row, cfg):
    path = cfg.get('mriqc_flags_file')
    if not path:
        return None, 'cohort_pending'
    p = Path(path)
    frame = pd.read_csv(p, sep='\t' if p.suffix == '.tsv' else ',', dtype=str, keep_default_na=False)
    cols = ['sub', 'ses'] if cfg['mriqc_flags_grain'] == 'session' else list(KEYS)
    if any(k not in frame for k in cols):
        raise ValueError('MRIQC flags lack configured identity columns')
    if frame.duplicated(cols).any():
        raise ValueError('Duplicate MRIQC flags')
    match = frame.loc[(frame[cols] == pd.Series({k: row[k] for k in cols})).all(axis=1)]
    if len(match) != 1:
        return None, 'missing_metric'
    flagcol = next((c for c in ('exclude_mriqc', 'excluded_any', 'qc_status_any') if c in match), None)
    value = strict_flag(match.iloc[0][flagcol]) if flagcol else None
    if value != 1 and 'qc_metrics_complete' in match:
        complete = str(match.iloc[0]['qc_metrics_complete']).strip().lower()
        if complete not in ('1', '1.0', 'true', 'yes'):
            value = None
    return value, 'available' if value is not None else 'missing_metric'


def phase_decision(row):
    if not all(str(row.get(k) or '').strip() for k in ('phase_review_reason', 'reviewer', 'review_date')):
        return 'pending'
    return row.get('phase_review_status') or 'pending'


def apply_phase_check(row, checks, previous):
    identity = row['sub'], row['ses']
    if checks is None:
        if row['ses'].startswith('ses-EPII'):
            raise ValueError('Image ID sessions require bound phase checks from Step 7.')
        row.update(phase_qc_status='not_comparable', phase_qc_reason='No bound BOLD JSON in historical archive.')
    else:
        if identity not in checks:
            raise ValueError('Missing bound phase check for a published session.')
        epi, t1, result = checks[identity]
        if (str(row['epi_image_id']), str(row['mt1_image_id'])) != (epi, t1):
            raise ValueError('Phase QC Image IDs differ from the processed pair.')
        row.update(result)
    if row['phase_qc_status'] != 'mismatch':
        row.update(phase_review_status='', phase_review_reason='')
        return
    if any(previous.get(k) != row[k] for k in ('phase_qc_status', 'phase_json_direction',
                                               'phase_mayo_direction', 'phase_expected_direction')):
        row.update(phase_review_status='pending', phase_review_reason='')
    if row['phase_review_status'] not in ('', 'pass', 'fail', 'pending'):
        raise ValueError('Invalid phase review status')
    row['phase_review_status'] = phase_decision(row)


def decide_final(row, cohort_ready=False):
    """Never turn missing flags or an unperformed visual review into a pass."""
    if row.get('xcpd_status') in ('failed', 'partial') or row.get('pre_xcpd_qc_status') in ('missing_metrics', 'missing_or_invalid'):
        return 'processing_failed', False, 'processing_or_required_metrics_failed'
    if not cohort_ready:
        return 'pending_review', None, 'cohort_finalization_deferred'
    reasons = []
    if row.get('pre_xcpd_qc_status') == 'fail': reasons.append(row.get('pre_xcpd_reason', 'pre_qc_failed'))
    if strict_flag(row.get('mriqc_exclude_flag')) == 1: reasons.append('mriqc_excluded')
    if strict_flag(row.get('euler_qc_flag')) == 1: reasons.append('euler_excluded')
    if row.get('xcpd_qc_status') == 'fail': reasons.append('xcpd_quality_failed')
    if row.get('visual_qc_status') == 'fail': reasons.append('visual_qc_failed:' + str(row.get('visual_qc_reason', '')))
    if row.get('euler_visual_qc_status') == 'fail': reasons.append('anatomical_visual_qc_failed')
    phase = phase_decision(row) if row.get('phase_qc_status') == 'mismatch' else None
    if phase == 'fail':
        reasons.append('phase_encoding_review_failed')
    if reasons: return 'exclude', False, ';'.join(reasons)
    if phase and phase != 'pass':
        return 'pending_review', None, 'phase_encoding_mismatch_review_pending'
    small_site_review = (row.get('euler_qc_status') == 'insufficient_reference'
                         and row.get('euler_visual_qc_status') == 'pass'
                         and bool(row.get('euler_visual_qc_reason'))
                         and bool(row.get('reviewer')) and bool(row.get('review_date')))
    if strict_flag(row.get('mriqc_exclude_flag')) is None or (strict_flag(row.get('euler_qc_flag')) is None and not small_site_review):
        return 'pending_review', None, 'cohort_flags_missing'
    if row.get('xcpd_status') != 'success' or not row.get('functional_outputs_valid'):
        return 'processing_failed', False, 'xcpd_not_validated'
    required = row.get('visual_review_required') in (True, 'True', 'true', '1')
    if (required or row.get('xcpd_qc_status') == 'review_required') and row.get('visual_qc_status') != 'pass':
        return 'pending_review', None, 'human_visual_review_pending'
    if row.get('visual_qc_status') == 'pass' and (not row.get('reviewer') or not row.get('review_date')):
        return 'pending_review', None, 'human_review_identity_missing'
    return 'include', True, ''


def run_configuration(cfg, repo):
    identity = dict(cfg, repo=str(repo))
    if cfg.get('seed_policy') == 'fixed-seed-v1':
        identity['xcpd_seed_source'] = 'toml-master'
    return identity


class XcpdReview:
    """Reopen frozen outputs for review, including relocated cohorts."""

    @classmethod
    def completed_study(cls, config):
        """Open the frozen QC outputs even when their processing checkout has moved."""
        path = Path(config).resolve()
        requested = load(path)
        root = Path(requested['root'])
        if not requested.get('verified_case_archives') or path != root / 'xcpd.json':
            raise ValueError('Expected a verified study configuration')
        processed = load(root / 'processed-pairs.json')
        config_id = processed['config_id']
        if not re.fullmatch(r'[\w.-]+', config_id) or config_id in ('.', '..'):
            raise ValueError('Invalid completed XCP-D configuration ID')
        hub = root / 'postprocessing' / config_id
        if hub.resolve() != hub:
            raise ValueError('Redirected completed XCP-D configuration')
        frozen = load(hub / 'configuration.json')
        identity = {k: v for k, v in frozen.items() if k != '_config_id'}
        expected = dict(requested, repo=requested.get('repo') or identity['repo'])
        if 'xcpd_seed_source' in identity:
            expected = run_configuration(expected, expected['repo'])
        if (identity != expected
                or frozen.get('_config_id') != config_id
                or config_id != identity['run_id'] + '-' + digest(identity)[:12]):
            raise ValueError('Completed XCP-D settings do not match the frozen study')
        validate_qc_policy(frozen)
        app = cls.__new__(cls)
        app.config_path, app.config_id, app.root, app.hub = path, config_id, root, hub
        # The historical path identifies results. QC code comes from this installation.
        app.cfg = dict(frozen, repo=str(DEFAULT_UPSTREAM.resolve()))
        if list(map(str, app.pairs())) != processed['pairs']:
            raise ValueError('Published archives differ from the completed XCP-D cohort')
        return app

    @property
    def preprocessing_root(self):
        # The verified pair archives stay with their acquisition and execution evidence.
        root = Path(self.cfg.get('preprocessing_root', self.root))
        if 'preprocessing_root' in self.cfg:
            from support.start._step_paths import processing_path, processing_study, processing_subject

            study = processing_study(self.root)
            if self.root.parent.name == '.execution':
                with processing_subject(self.root.parents[1].name):
                    expected = processing_path(study, 'Step04B')
            else:
                expected = processing_path(study, 'Step04B')
            if root != expected:
                raise ValueError('XCP-D input differs from the recorded preprocessing folder.')
        return root

    def pairs(self):
        return sorted(p.parent for p in (self.preprocessing_root / 'results').glob('*/*/pair_metadata.json'))

    def stage_dir(self, pair):
        from support.start._step_paths import postprocessing_pair

        return postprocessing_pair(self.root, Path(pair)) / 's10' / self.config_id

    def verify_complete_pair(self, pair):
        pair = Path(pair)
        if self.cfg.get('verified_case_archives'):
            # Each acquisition keeps its own stage logs, including repeat visits.
            meta = load(pair / 'pair_metadata.json')
            image_id = str(meta['epi_image_id'])
            root = self.preprocessing_root
            if not image_id.isdecimal() or pair != root / 'results' / meta['ptid'] / meta['pair_id']:
                raise ValueError('Unexpected study archive identity')
            case = root / 'cases' / ('I' + image_id)
            target = case / 'results' / pair.parent.name / pair.name
            if not pair.is_symlink() or pair.resolve() != target or case.resolve() != case:
                raise ValueError('Study archive points outside its verified case')
            return verify_completed_pair(case, target, set())
        return verify_completed_pair(self.root, pair, set())

    def attempt_root(self, row):
        return self.stage_dir(row['source_pair']) / 'runs' / run_key(row)

    def latest(self, row):
        files = sorted(self.attempt_root(row).glob('attempt-*/execution.json'))
        return (files[-1].parent, load(files[-1])) if files else (None, None)

    def verify_final_output_files(self, row):
        if row.get('xcpd_status') != 'success':return
        attempt=Path(row['xcpd_attempt']);record=load(attempt/'execution.json')
        if record.get('config_id')!=self.config_id or record.get('exit_code')!=0 or record.get('input_unchanged') is not True:
            raise ValueError('Finalization execution provenance mismatch')
        manifest=load(attempt/'output_manifest.json')
        if not manifest:raise ValueError('Final output manifest missing')
        for relative,expected in manifest.items():
            rel=Path(relative)
            if rel.is_absolute() or '..' in rel.parts:raise ValueError('Invalid final output path')
            path=attempt/'derivatives'/rel
            if not path.is_file() or sha(path)!=expected:
                raise ValueError('Final output missing or changed: '+str(path))

    def merge(self, rows):
        merged = []
        for row in rows:
            if row.get('config_id') != self.config_id:raise ValueError('Mixed pipeline run in QC row')
            item = {k: v for k, v in row.items() if k != 'input_files'}
            attempt, execution = self.latest(row)
            if execution:
                validation = attempt / 'output_validation.json'
                item.update(load(validation) if validation.exists() else {'xcpd_status': execution['status']})
                item['xcpd_attempt'] = str(attempt)
            else:
                item['xcpd_status'] = 'skipped_pre_qc_fail' if row['pre_xcpd_qc_status'] == 'fail' else 'not_started'
            merged.append(item)
        unique(merged, 'integrated QC')
        return merged

    def aggregate(self, cohort_ready=False, mriqc_flags=None, *, phase_checks=None, progress=None):
        with (self.hub / 'aggregation.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            return self._aggregate(cohort_ready, mriqc_flags, phase_checks, progress=progress)

    def _aggregate(self, cohort_ready=False, mriqc_flags=None, phase_checks=None, *, progress=None):
        rows = []
        for pair in self.pairs():
            p = self.stage_dir(pair) / 'pre_qc.json'
            if p.exists():
                data = load(p)
                if data['config_id'] != self.config_id:
                    raise ValueError('Mixed pipeline runs')
                rows += self.merge(data['rows'])
        unique(rows, 'master')
        if not rows:
            return []
        if cohort_ready:
            if not mriqc_flags:
                raise ValueError('Finalization requires explicit current-cohort MRIQC flags')
            cf = dict(self.cfg, mriqc_flags_file=mriqc_flags)
            eu = pd.DataFrame([{'sub': r['sub'], 'ses': r['ses'], 'site': r['site'], 'avg_en': r.get('avg_euler'),
                                'reconstruction_id': str(Path(r['source_pair']) / 'fmriprep/sourcedata/freesurfer' / str(r.get('freesurfer_subject') or r['sub'] + '_' + r['ses'])),
                                'mt1_image_id': r.get('mt1_image_id', '')} for r in rows])
            euler_qc = assess_sessionwise_euler(
                eu, min_reference_subjects=self.cfg['euler_min_reference_subjects'],
                threshold=self.cfg['euler_threshold']).set_index(['sub', 'ses'])
            for r in rows:
                self.verify_final_output_files(r)
                assessment = euler_qc.loc[(r['sub'], r['ses'])]
                r['euler_qc_flag'] = int(assessment.exclude_euler) if pd.notna(assessment.exclude_euler) else None
                r.update({k: clean(assessment[k]) for k in ('euler_qc_status', 'euler_qc_reason', 'euler_reference_subjects', 'euler_site_reference')})
                r['mriqc_exclude_flag'], r['mriqc_flag_status'] = get_mriqc_flag(r, cf)
        visual = self.hub / 'visual_review.tsv'
        old_visual_hash = sha(visual) if visual.exists() else None
        previous = table(visual) if visual.exists() else []
        unique(previous, 'manual review')
        if any(r.get('config_id') != self.config_id for r in previous):
            raise ValueError('Manual QC from a different pipeline configuration')
        old = {key(r): r for r in previous}
        current_keys = {key(r) for r in rows}
        if any(k not in current_keys for k in old):
            raise ValueError('Manual QC has unknown run identities')
        audit = set()
        strata = collections.defaultdict(list)
        for r in rows:
            if r.get('xcpd_status') == 'success' and r.get('pre_xcpd_qc_status') != 'fail':
                strata[(r['site'], r.get('scanner_vendor', 'unknown'))].append(r)
        for group in strata.values():
            ranked = sorted(group, key=lambda r: digest([self.cfg['random_seed'], key(r)]))
            audit.update(key(r) for r in ranked[:math.ceil(len(group) * self.cfg['review']['random_fraction'])])
        visualrows = []
        if progress:
            progress(0, len(rows))
        for r in rows:
            reasons = []
            high = r.get('xcpd_status') in ('failed', 'partial') or r.get('xcpd_qc_status') in ('review_required', 'fail') or r.get('validation_errors') or r.get('mriqc_exclude_flag') == 1 or r.get('euler_qc_flag') == 1
            if high: reasons.append('processing_or_quantitative_QC_warning')
            near = r.get('mean_fd', 0) >= self.cfg['pre_mean_fd_threshold'] * self.cfg['review']['near_threshold_fraction'] or r.get('fd_over_threshold_proportion',r.get('fd_over_0p5_proportion', 0)) >= self.cfg['pre_fd_proportion_threshold'] * self.cfg['review']['near_threshold_fraction']
            if near: reasons.append('near_motion_threshold')
            if r.get('euler_qc_status') in ('invalid_metric', 'insufficient_reference'):
                reasons.append('anatomical_' + r['euler_qc_status'])
            if key(r) in audit: reasons.append('seeded_site_vendor_random_audit')
            required = bool(reasons) or old.get(key(r), {}).get('visual_review_required') == 'True'
            if required and not reasons:reasons.append('previously_selected_for_review')
            previous = old.get(key(r), {})
            r.update({k: previous.get(k, '') for k in MANUAL})
            if cohort_ready:
                apply_phase_check(r, phase_checks, previous)
            else:
                r.update({k: previous.get(k, '') for k in PHASE_FIELDS})
            if r['phase_qc_status'] == 'mismatch':
                reasons.append('phase_encoding_mismatch')
                high = True
            r.update(review_priority='high' if high else ('medium' if near else ('random_audit' if key(r) in audit else ('medium' if required else 'none'))),
                     review_reason=';'.join(reasons), visual_review_required=required)
            if not r['visual_qc_status']:
                r['visual_qc_status'] = 'pending' if required else 'not_reviewed'
            if r['visual_qc_status'] not in ('pass', 'fail', 'pending', 'not_reviewed'):
                raise ValueError('Invalid manual review status')
            if r.get('euler_visual_qc_status', '') not in ('', 'pass', 'fail', 'pending', 'not_reviewed'):
                raise ValueError('Invalid anatomical visual review status')
            status, inc, why = decide_final(r, cohort_ready)
            r.update(final_qc_status=status, final_include=inc, final_exclusion_reason=why,
                     ANALYSIS_READY=False, inclusion_scope='imaging_QC_only_source_and_clinical_checks_separate')
            visualrows.append({k: r.get(k, '') for k in (*KEYS, 'config_id', 'review_priority', 'review_reason',
                               'fmriprep_report', 'xcpd_report', 'executive_summary', 'visual_review_required',
                               *PHASE_FIELDS, *MANUAL)})
            if progress:
                progress(len(visualrows), len(rows))
        # Human-entered fields are never filled with AI judgments; preserve every edit revision.
        if visual.exists():
            if sha(visual) != old_visual_hash:
                raise RuntimeError('Human review edited during aggregation; preserving changes for next loop')
            h = sha(visual); history = self.hub / 'manual_review_history' / (h + '.tsv')
            if not history.exists():
                history.parent.mkdir(exist_ok=True); shutil.copy2(visual, history)
        tsv(visual, visualrows)
        outdir = self.hub if not cohort_ready else self.hub / 'finalizations' / dt.datetime.now().strftime('%Y%m%dT%H%M%S')
        tsv(outdir / 'final_qc_master.tsv', rows)
        links = []
        for row in rows:
            value = str(row.get('epi_date') or '')
            if re.fullmatch(r'\d{8}', value):
                value = value[:4] + '-' + value[4:6] + '-' + value[6:]
            links.append({**{k: row[k] for k in KEYS}, 'Image_ID': row.get('epi_image_id', ''),
                          'Scan_Date': value, 'pair_id': row.get('pair_id', '')})
        tsv(outdir / 'clinical_scan_links.tsv', links)
        for filename, condition in [('final_included_runs.tsv', lambda r: r['final_qc_status'] == 'include'),
                                    ('final_excluded_runs.tsv', lambda r: r['final_qc_status'] == 'exclude'),
                                    ('pending_review.tsv', lambda r: r['final_qc_status'] == 'pending_review')]:
            tsv(outdir / filename, [r for r in rows if condition(r)], list(rows[0]))
        included = sorted({(r['sub'], r['ses']) for r in rows if r['final_qc_status'] == 'include'})
        tsv(outdir / 'final_included_sessions.tsv', [{'sub': s, 'ses': v, 'rule': 'at_least_one_included_run'} for s, v in included], ['sub', 'ses', 'rule'])
        counts = {field: dict(collections.Counter(str(r.get(field, 'NA')) for r in rows)) for field in ('pre_xcpd_qc_status', 'xcpd_status', 'xcpd_qc_status', 'final_qc_status', 'review_priority', 'visual_qc_status', 'phase_qc_status', 'phase_review_status')}
        summary = {'subjects': len({r['sub'] for r in rows}), 'sessions': len({(r['sub'], r['ses']) for r in rows}), 'runs': len(rows), 'cohort_finalization_deferred': not cohort_ready, 'counts': counts, 'qc_policy_version': QC_POLICY}
        summary.update(xcpd_attempts_total=sum(len(list(self.attempt_root(r).glob('attempt-*/execution.json'))) for r in rows),
                       visual_review_required=sum(bool(r['visual_review_required']) for r in rows),
                       visual_review_completed=sum(r['visual_qc_status'] in ('pass','fail') and bool(r['reviewer']) and bool(r['review_date']) for r in rows))
        summary['input_versions']={k:sorted({str(r.get(k,'NA')) for r in rows}) for k in ('fmriprep_version','freesurfer_version','mriqc_version')}
        save(outdir / 'summary.json', summary)
        frame = pd.DataFrame(rows)
        site_counts=[]
        for site,group in frame.groupby('site',dropna=False):
            for stage in ('pre_xcpd_qc_status','xcpd_status','xcpd_qc_status','final_qc_status'):
                if stage not in group:continue
                for status,n in group[stage].fillna('NA').value_counts().items():
                    site_counts.append({'site':site,'stage':stage,'status':status,'runs':int(n),'site_runs':len(group),'proportion':float(n/len(group))})
        tsv(outdir/'site_qc_counts.tsv',site_counts)
        reasons=collections.Counter()
        for r in rows:
            for field in ('xcpd_errors','xcpd_warnings','final_exclusion_reason'):
                values=r.get(field,[])
                if isinstance(values,str):values=values.split(';')
                for reason in values or []:
                    if reason:reasons[(field,str(reason))]+=1
        tsv(outdir/'qc_reason_counts.tsv',[{'category':k[0],'reason':k[1],'runs':n} for k,n in sorted(reasons.items())],['category','reason','runs'])
        distributions = {}
        for metric in ('mean_fd', 'censoring_proportion', 'remaining_duration_sec'):
            values = pd.to_numeric(frame.get(metric, pd.Series(dtype=float)), errors='coerce').dropna()
            distributions[metric] = {'n': len(values), 'min': values.min() if len(values) else None,
                                     'median': values.median() if len(values) else None, 'max': values.max() if len(values) else None}
        save(outdir / 'metric_distributions.json', distributions)
        lines = ['# ADNI S8 · XCP-D QC', '', f'설정 ID: `{self.config_id}`', '', '전체 자료 기반 최종 판정: ' + ('실행됨' if cohort_ready else '보류 중'), '', '```json', json.dumps(summary, ensure_ascii=False, indent=2), '```', '', '육안 QC는 연구자만 기록. 자동 판정 대기는 정상 통과를 의미하지 않음.', '', '## Methods 초안', '',
                 f'XCP-D {self.cfg["xcpd_version"]}, {self.cfg["mode"]}, {self.cfg["file_format"]}, atlas {self.cfg["atlases"]}. '
                 f'Nuisance regressors: {self.cfg["nuisance_regressors"]}; GSR: {self.cfg["global_signal_regression"]}. '
                 f'Frame censoring FD > {self.cfg["fd_threshold"]} mm, 최소 유효 시간 {self.cfg["min_time"]}초. '
                 f'Bandpass {self.cfg["bandpass"]}: {self.cfg["lower_bpf"]}–{self.cfg["upper_bpf"]} Hz, order {self.cfg["bpf_order"]}; '
                 f'smoothing {self.cfg["smoothing"]} mm; dummy scans {self.cfg["dummy_scans"]}; despike {self.cfg["despike"]}. '
                 f'S8 mean FD > {self.cfg["pre_mean_fd_threshold"]}, FD > {self.cfg["pre_fd_threshold"]} 비율 > {self.cfg["pre_fd_proportion_threshold"]}. '
                 'Run 결합 없음. 실제 설정 정본은 configuration.json. 사이트별 Euler·MRIQC와 인간 검토 후 최종 포함 확정.', '',
                 '## 분포 및 사이트 요약', '', '수치 정본: metric_distributions.json, site_qc_counts.tsv, qc_reason_counts.tsv. 사이트 표는 각 단계의 건수와 비율이며, 최종 판정 보류 상태의 제외율은 확정하지 않음.', '',
                 '### 실제 입력 버전', '', '```json',json.dumps(summary['input_versions'],ensure_ascii=False,indent=2),'```','',
                 '### 정량적 지표 분포', '', '```json',json.dumps(clean(distributions),ensure_ascii=False,indent=2),'```','',
                 '### 처리 실패·경고·최종 사유', '', '```json',json.dumps([{'category':k[0],'reason':k[1],'runs':n} for k,n in sorted(reasons.items())],ensure_ascii=False,indent=2),'```','',
                 '```mermaid', 'flowchart LR', f'A["fMRIPrep 입력 {len(rows)} runs"] --> B["S8 지표"]',
                 f'B --> C["XCP-D 성공 {sum(r.get("xcpd_status")=="success" for r in rows)} runs"]',
                 'C --> D["정량적 QC 및 육안 검토 목록"]', 'D --> E["전체 자료 기반 최종 판정: 별도 실행"]',
                 'classDef input fill:#C9E5FF,stroke:#356B9A,color:#15334D,stroke-width:2px',
                 'classDef process fill:#E6D8FA,stroke:#76549B,color:#39234D,stroke-width:2px',
                 'classDef review fill:#FFE1A3,stroke:#8A6019,color:#472F08,stroke-width:2px',
                 'classDef output fill:#ABE5CF,stroke:#2A745E,color:#123E32,stroke-width:2px',
                 'class A input', 'class B process', 'class D,E review', 'class C output', '```']
        (outdir / 'qc_summary_report.md').write_text('\n'.join(lines) + '\n')
        return rows
