"""Offline, non-promoting import of a verified OpenConjecture snapshot."""
from __future__ import annotations
import argparse
import copy
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import unittest
import yaml
from research_config import workspace, record_path

ROOT = None
INBOX = None

def configure_workspace(root=None):
    global ROOT, INBOX
    ROOT = workspace(root)
    INBOX = record_path('inbox', ROOT)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def arxiv_base(value: str) -> str:
    match = re.fullmatch(r'(\d{4}\.\d{4,5})(?:v\d+)?', str(value))
    if not match:
        raise ValueError('Unsupported or malformed arXiv id; inspect source schema')
    return match.group(1)

def text_identity(row: dict) -> tuple[str, str, str]:
    body = row['body_tex']
    if not isinstance(body, str) or not body.strip():
        raise ValueError('Missing exact TeX extraction')
    label = re.search(r'\\label\s*\{([^{}]+)\}', body)
    cleaned = re.sub(r'\\label\s*\{[^{}]+\}', '', body)
    statement_hash = sha(' '.join(cleaned.split()).encode())
    locator = 'label:' + label.group(1) if label else 'text:' + statement_hash
    key = '\0'.join([arxiv_base(row['arxiv_id']), row['source_file'], locator])
    return 'oc-' + sha(key.encode())[:24], locator, statement_hash

def snapshot_record(row: dict, source: dict, attempts: list[dict]) -> dict:
    item_id, locator, statement_hash = text_identity(row)
    base = arxiv_base(row['arxiv_id'])
    related = [a for a in attempts if arxiv_base(a['arxiv_id']) == base]
    # Same-paper attempts are flags, not exact conjecture identity or verified results.
    claims = [{k: a.get(k) for k in ['attempt_id', 'conjecture_id', 'arxiv_id',
               'resolution_bucket', 'verdict', 'literature_overlap', 'completed_at']}
              for a in related]
    upstream_fields = ['conjecture_id', 'arxiv_id', 'title', 'source_file', 'start_line',
                       'end_line', 'body_tex', 'plain_text', 'label', 'confidence',
                       'interestingness_score', 'viability_score', 'assessment_version',
                       'labeled_at', 'rationale']
    return {'id': item_id, 'source_id': 'openconjecture', 'arxiv_base': base,
            'locator': locator, 'statement_sha256': statement_hash,
            'primary_version_url': 'https://arxiv.org/abs/' + row['arxiv_id'],
            'latest_primary_url': 'https://arxiv.org/abs/' + base,
            'snapshot_revision': source['upstream_revision'],
            'snapshot_date': source['snapshot_date'],
            'upstream': {k: row.get(k) for k in upstream_fields},
            'same_paper_attempts': claims,
            'prior_claim_review_needed': bool(claims),
            'upstream_seen_in_snapshot': True}

def candidate_matches(base: str, candidates: list[dict]) -> list[str]:
    result = []
    for candidate in candidates:
        urls = json.dumps(candidate.get('source', {}), ensure_ascii=False)
        ids = re.findall(r'arxiv\.org/(?:abs|html|pdf|e-print)/(\d{4}\.\d{4,5})(?:v\d+)?', urls)
        if base in ids:
            result.append(candidate['id'])
    return sorted(result)

def merge(existing: dict, rows: list[dict], source: dict, attempts: list[dict], candidates: list[dict]) -> tuple[dict, dict]:
    out = copy.deepcopy(existing or {'schema_version': 1, 'role': 'external-leads-not-authoritative-candidate-status', 'items': {}})
    if out.get('schema_version') != 1 or not isinstance(out.get('items'), dict):
        raise ValueError('Unsupported local inbox; never overwrite unknown local data')
    prepared = [snapshot_record(row, source, attempts) for row in rows]
    variants = {}
    for new in prepared:
        variants.setdefault(new['id'], set()).add(new['statement_sha256'])
    conflicts = {key for key, hashes in variants.items() if len(hashes) > 1}
    incoming = {}
    for new in prepared:
        if new['id'] in conflicts:
            new['identity_conflict_group'] = new['id']
            new['id'] += '-' + new['statement_sha256'][:12]
        previous = incoming.get(new['id'])
        if previous:
            previous.setdefault('upstream_duplicate_ids', []).append(new['upstream']['conjecture_id'])
            previous.setdefault('upstream_duplicate_records', []).append({k: new['upstream'].get(k) for k in
                ['conjecture_id', 'arxiv_id', 'source_file', 'start_line', 'end_line']})
            continue
        incoming[new['id']] = new
    new_count = changed_count = 0
    for item_id, new in incoming.items():
        old = out['items'].get(item_id)
        if old:
            new['local'] = copy.deepcopy(old.get('local', {}))
            new['prior_observations'] = copy.deepcopy(old.get('prior_observations', []))
            changed = old['statement_sha256'] != new['statement_sha256']
            new['source_recheck_required'] = bool(new.get('identity_conflict_group')) or changed or old.get('source_recheck_required', False)
            if changed:
                changed_count += 1
                new['prior_observations'].append({k: old[k] for k in ['snapshot_revision', 'statement_sha256', 'upstream']})
        else:
            new_count += 1
            new['local'] = {'triage': 'unreviewed', 'record_links': [], 'notes': ''}
            new['prior_observations'] = []
            new['source_recheck_required'] = True
        new['possible_existing_candidates'] = candidate_matches(new['arxiv_base'], candidates)
        out['items'][item_id] = new
    for item_id, item in out['items'].items():
        if item['source_id'] == 'openconjecture' and item_id not in incoming:
            item['upstream_seen_in_snapshot'] = False  # disappearance never deletes local research
    out['source_snapshot'] = {k: source[k] for k in ['upstream_revision', 'snapshot_date', 'checked_at', 'freshness', 'data', 'attempts']}
    return out, {'rows_read': len(rows), 'current_unique_leads': len(incoming), 'new_leads': new_count,
                 'quarantined_identity_conflict_groups': len(conflicts),
                 'changed_statements': changed_count, 'retained_local_leads': len(out['items']),
                 'same_paper_attempt_flags': sum(bool(x['same_paper_attempts']) for x in incoming.values()),
                 'possible_existing_candidate_matches': sum(bool(x['possible_existing_candidates']) for x in out['items'].values()),
                 'candidate_or_programme_promotions': 0}

def checked_bytes(ref: dict) -> bytes:
    path = (ROOT / ref['path']).resolve()
    if not path.is_relative_to(ROOT) or path == ROOT:
        raise ValueError('Snapshot path must stay inside the canonical radar')
    data = path.read_bytes()
    if sha(data) != ref['sha256']:
        raise ValueError('Snapshot bytes differ from the locally reviewed source manifest')
    return data

def import_snapshot():
    if ROOT is None: configure_workspace()
    source = yaml.safe_load(record_path('sources', ROOT).read_text(encoding='utf-8'))['sources']['openconjecture']
    revision = source['upstream_revision']
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Expected an immutable verified upstream revision')
    for name in ['data', 'attempts']:
        if not source[name]['url'].startswith('https://raw.githubusercontent.com/davisrbr/conjectures-arxiv/' + revision + '/'):
            raise ValueError('Unexpected snapshot provenance URL')
    rows = [json.loads(line) for line in checked_bytes(source['data']).decode('utf-8').splitlines() if line.strip()]
    attempts = list(csv.DictReader(io.StringIO(checked_bytes(source['attempts']).decode('utf-8'))))
    candidates = yaml.safe_load(record_path('candidates', ROOT).read_text(encoding='utf-8'))['candidates']
    existing = json.loads(INBOX.read_text(encoding='utf-8')) if INBOX.exists() else {}
    out, result = merge(existing, rows, source, attempts, candidates)
    encoded = json.dumps(out, ensure_ascii=False, indent=2) + '\n'
    changed = not INBOX.exists() or INBOX.read_text(encoding='utf-8') != encoded
    if changed:
        pending = INBOX.with_suffix('.json.pending')
        # A stale pending file needs inspection, never silent overwrite/deletion.
        with pending.open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(pending, INBOX)
    result['inbox_written'] = changed
    print(json.dumps(result, ensure_ascii=False))

def shortlist(query: str, limit: int):
    if ROOT is None: configure_workspace()
    if not 1 <= limit <= 100:
        raise ValueError('Limit must be between 1 and 100')
    data = json.loads(INBOX.read_text(encoding='utf-8'))
    pattern = re.compile(query, re.I)
    rows = [x for x in data['items'].values() if x['upstream_seen_in_snapshot'] and
            pattern.search(x['upstream']['title'] + ' ' + x['upstream']['body_tex'])]
    rows.sort(key=lambda x: (-(x['upstream'].get('viability_score') or 0), x['id']))
    for row in rows[:limit]:
        print(json.dumps({'id': row['id'], 'arxiv_id': row['upstream']['arxiv_id'],
              'paper_title': row['upstream']['title'], 'locator': row['locator'],
              'foreign_viability_score': row['upstream']['viability_score'],
              'possible_existing_candidates': row['possible_existing_candidates'],
              'prior_claim_review_needed': row['prior_claim_review_needed'],
              'local_triage': row['local']['triage']}, ensure_ascii=False))

class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(conjecture_id=1, arxiv_id='2601.12345v1', title='A paper',
                        source_file='main.tex', body_tex=r'\label{c} x>0', start_line=10, end_line=12,
                        label='real_open_conjecture', viability_score=.9)
        self.src = dict(upstream_revision='a'*40, snapshot_date='2026-01-01', checked_at='2026-09-06', freshness='dated', data={}, attempts={})
    def test_version_and_line_shift_preserve_identity(self):
        other = self.row | {'arxiv_id':'2601.12345v2', 'start_line':20}
        self.assertEqual(text_identity(self.row), text_identity(other))
    def test_idempotent_and_never_promotes(self):
        out, report = merge({}, [self.row], self.src, [], [])
        again, report2 = merge(out, [self.row], self.src, [], [])
        self.assertEqual(out, again)
        self.assertEqual(report2['new_leads'], 0)
        self.assertEqual(report['candidate_or_programme_promotions'], 0)
    def test_local_decisions_survive_changed_upstream(self):
        out, _ = merge({}, [self.row], self.src, [], [])
        key = next(iter(out['items']))
        local = {'triage':'dismissed', 'record_links':['EXAMPLE-20000101-001'], 'notes':'human local decision', 'custom':12}
        out['items'][key]['local'] = local
        changed, _ = merge(out, [self.row | {'body_tex':r'\label{c} x>1'}], self.src, [], [])
        self.assertEqual(changed['items'][key]['local'], local)
        self.assertEqual(len(changed['items'][key]['prior_observations']), 1)
    def test_disappearance_retains_local_record(self):
        out, _ = merge({}, [self.row], self.src, [], [])
        out, _ = merge(out, [], self.src, [], [])
        self.assertEqual(len(out['items']), 1)
        self.assertFalse(next(iter(out['items'].values()))['upstream_seen_in_snapshot'])
    def test_same_label_conflict_is_not_merged(self):
        out, report = merge({}, [self.row, self.row | {'body_tex':r'\label{c} x<0'}], self.src, [], [])
        self.assertEqual(len(out['items']), 2)
        self.assertEqual(report['quarantined_identity_conflict_groups'], 1)
        self.assertTrue(all(x['source_recheck_required'] and x['identity_conflict_group'] for x in out['items'].values()))
    def test_attempts_are_flags_not_results(self):
        out, _ = merge({}, [self.row], self.src, [{'arxiv_id':'2601.12345v2','verdict':'solved'}], [])
        item = next(iter(out['items'].values()))
        self.assertTrue(item['prior_claim_review_needed'])
        self.assertEqual(item['local']['triage'], 'unreviewed')
    def test_same_paper_does_not_merge_local_questions(self):
        cs = [dict(id='A', source={'url':'https://arxiv.org/html/2601.12345v1'}), dict(id='B', source={'url':'https://arxiv.org/abs/2601.12345'})]
        self.assertEqual(candidate_matches('2601.12345', cs), ['A','B'])
    def test_malformed_id_rejected(self):
        with self.assertRaises(ValueError):
            arxiv_base('https://untrusted.example/2601.12345')
    def test_duplicate_source_versions_keep_provenance(self):
        other = self.row | {'arxiv_id':'2601.12345v2','conjecture_id':2,'start_line':25}
        out, _ = merge({}, [self.row, other], self.src, [], [])
        item = next(iter(out['items'].values()))
        self.assertEqual(item['upstream_duplicate_records'][0]['arxiv_id'], '2601.12345v2')
        self.assertEqual(item['upstream_duplicate_records'][0]['start_line'], 25)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['import-openconjecture','shortlist','self-test'])
    parser.add_argument('--query', default='.')
    parser.add_argument('--limit', type=int, default=15)
    args = parser.parse_args()
    if args.action == 'import-openconjecture':
        import_snapshot()
    elif args.action == 'shortlist':
        shortlist(args.query, args.limit)
    else:
        result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(IntakeTests))
        sys.exit(not result.wasSuccessful())
