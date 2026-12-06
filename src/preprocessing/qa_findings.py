"""Snapshot-bound source findings: conservative holds/annotations, never raw edits.

Provisional or later observations cannot approve a row, clear warnings, or replace
historical price/area/salary. Salary holds become warnings under selection v2.
"""

import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

from .common import sha256


def load_findings(path, input_hashes, source_ids):
    index = {'housing': {}, 'salary': {}}
    if path is None:
        return index, {'version': None, 'sha256': None, 'applied': [], 'counts': {}}
    path = Path(path)
    document = json.loads(path.read_text(encoding='utf-8'))
    if set(document) != {'version', 'snapshot_sha256', 'sources', 'findings'} or not document['version']:
        raise ValueError('Invalid QA findings document/version')
    if document['snapshot_sha256'] != input_hashes:
        raise ValueError('QA findings are bound to a different raw snapshot')
    sources = {}
    for source in document['sources']:
        if set(source) != {'id', 'title', 'document_name', 'sha256'} or not all(source.values()):
            raise ValueError('QA evidence needs a title, document and SHA256')
        if source['id'] in sources or not re.fullmatch(r'[0-9a-f]{64}', source['sha256']):
            raise ValueError('Duplicate QA evidence ID or invalid SHA256')
        sources[source['id']] = source
    seen = set()
    fields = {'finding_id', 'dataset', 'source_id', 'evidence_source', 'locator',
              'observed_on', 'snapshot_relation', 'review_status', 'action', 'reason', 'notes'}
    for finding in document['findings']:
        if set(finding) != fields or not all(isinstance(v, str) and v.strip() for v in finding.values()):
            raise ValueError('QA finding fields must be explicit nonempty strings; value overrides are not supported')
        dataset, identifier = finding['dataset'], finding['source_id']
        if dataset not in index or identifier not in source_ids[dataset]:
            raise ValueError('QA finding has an unknown dataset/source ID')
        if finding['finding_id'] in seen or finding['evidence_source'] not in sources:
            raise ValueError('Duplicate finding ID or unknown evidence source')
        seen.add(finding['finding_id'])
        if (finding['action'] not in {'hold', 'annotate'}
                or finding['review_status'] not in {'provisional', 'confirmed'}
                or finding['snapshot_relation'] not in {'same_snapshot', 'later_observation', 'unknown'}
                or not re.fullmatch(r'qa_[a-z0-9_]+', finding['reason'])):
            raise ValueError('QA supports explicit holds/annotations only; no acceptance or numeric overrides')
        try:
            date.fromisoformat(finding['observed_on'])
        except ValueError as exc:
            raise ValueError('QA observation date must be an ISO date') from exc
        index[dataset].setdefault(identifier, []).append(finding)
    counts = Counter(f"{f['dataset']}:{f['action']}" for f in document['findings'])
    return index, {'version': document['version'], 'sha256': sha256(path),
                   'sources': list(sources.values()), 'applied': document['findings'],
                   'counts': dict(sorted(counts.items())),
                   'scope': 'Holds/annotations only. Later observations never replace historical values. '
                            'Applied is not confirmation that source facts or all QA samples are verified.'}


def apply_findings(findings, flags, review):
    for finding in findings:
        flags.add('qa_evidence_recorded')
        (review if finding['action'] == 'hold' else flags).add(finding['reason'])
