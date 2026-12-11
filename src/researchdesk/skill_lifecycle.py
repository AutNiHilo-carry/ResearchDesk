"""Offline candidate evaluation and human-gated local skill publication."""
import json
from pathlib import Path

from .skills_policy import NAMES, ROOT
from .storage import RecoveryError, RunLock, atomic_text
from .verification import digest


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, value):
    atomic_text(path, json.dumps(value, ensure_ascii=False, indent=2))


def create(directory, name, body, *, run, failure, purpose):
    if name not in NAMES or not body.strip() or len(body) > 12000:
        raise RecoveryError('Unknown skill or invalid candidate size.')
    if any(not isinstance(item, str) or not item.strip() for item in (run, failure, purpose)):
        raise RecoveryError('A candidate requires provenance, a failure and a purpose.')
    original = (ROOT / name / 'SKILL.md').read_text(encoding='utf-8')
    if original == body:
        raise RecoveryError('Candidate must change the current skill.')
    directory.mkdir(parents=True, exist_ok=False)
    atomic_text(directory / 'original.md', original)
    atomic_text(directory / 'candidate.md', body)
    save(directory / 'state.json', dict(status='candidate', skill=name, source_run=run,
        observed_failure=failure, purpose=purpose, old_sha256=digest(original),
        candidate_sha256=digest(body), expected_metric='model task success without citation or cost regression'))


def state_at(directory):
    state = read(directory / 'state.json')
    for name, field in [('original', 'old_sha256'), ('candidate', 'candidate_sha256')]:
        if digest((directory / f'{name}.md').read_text(encoding='utf-8')) != state[field]:
            raise RecoveryError('Frozen skill bytes changed.')
    return state


def evaluate(directory, result_path):
    with RunLock(directory):
        state = state_at(directory)
        if state['status'] != 'candidate':
            raise RecoveryError('Only an unevaluated candidate can enter evaluation.')
        result = read(result_path)
        if set(result) != {'controls', 'tasks'} or not result['tasks']:
            raise RecoveryError('Missing paired task evidence.')
        controls = result['controls']
        if (controls.get('original') != state['old_sha256']
                or controls.get('candidate') != state['candidate_sha256']):
            raise RecoveryError('Evaluation does not bind both skill versions.')
        reasons = []
        improved = False
        for pair in result['tasks'].values():
            if set(pair) != {'original', 'candidate'}:
                raise RecoveryError('Every task must have both arms.')
            a, b = pair['original'], pair['candidate']
            if b.get('task_success') is True and a.get('task_success') is False:
                improved = True
            elif b.get('task_success') is not True:
                reasons.append('candidate_task_did_not_pass')
            for key in ('citation_precision', 'evidence_coverage', 'fixed_requirement_coverage'):
                x = (a.get('quality') or {}).get(key, a.get(key))
                y = (b.get('quality') or {}).get(key, b.get(key))
                if type(x) not in (float, int) or type(y) not in (float, int) or y < x:
                    reasons.append(key + '_regressed_or_unknown')
            for key in ('total_tokens', 'model_requests'):
                x, y = a.get(key), b.get(key)
                if type(x) is not int or type(y) is not int or y > x:
                    reasons.append(key + '_increased_or_unknown')
            if b.get('end_to_end_tools', {}).get('provider_requests') != 0:
                reasons.append('external_budget_outside_local_scope')
        if not improved:
            reasons.append('target_improvement_unconfirmed')
        state.update(status='pending_review' if not reasons else 'rejected',
                     history=['candidate', 'evaluated', 'pending_review' if not reasons else 'rejected'],
                     evaluation_sha256=digest(result_path.read_text(encoding='utf-8')),
                     reasons=sorted(set(reasons)))
        save(directory / 'state.json', state)
        return state


def publish(directory, registry, approval):
    with RunLock(directory), RunLock(registry):
        state = state_at(directory)
        submission = read(approval)
        if (state['status'] != 'pending_review' or submission.get('decision') != 'approve'
                or submission.get('evaluation_sha256') != state['evaluation_sha256']
                or submission.get('candidate_sha256') != state['candidate_sha256']
                or not isinstance(submission.get('reviewer'), str) or not submission['reviewer'].strip()):
            raise RecoveryError('Publication requires a passing evaluation and matching human approval.')
        registry_file = registry / (state['skill'] + '.json')
        if registry_file.exists() and read(registry_file)['active_sha256'] != state['old_sha256']:
            raise RecoveryError('The active skill changed since evaluation.')
        body = (directory / 'candidate.md').read_text(encoding='utf-8')
        save(registry_file, dict(active=body, active_sha256=state['candidate_sha256'],
             previous=(directory / 'original.md').read_text(encoding='utf-8'),
             previous_sha256=state['old_sha256'], approval=submission))
        state['status'] = 'published'
        save(directory / 'state.json', state)


def rollback(registry, name):
    if name not in NAMES:
        raise RecoveryError('Unknown skill.')
    with RunLock(registry):
        path = registry / (name + '.json')
        row = read(path)
        if digest(row['previous']) != row['previous_sha256'] or digest(row['active']) != row['active_sha256']:
            raise RecoveryError('Registry contents changed.')
        save(path, dict(active=row['previous'], active_sha256=row['previous_sha256'],
                        previous=row['active'], previous_sha256=row['active_sha256'],
                        status='rollback'))

