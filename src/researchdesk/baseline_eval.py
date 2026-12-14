"""Compare a basic Deep Agents research run with its guarded ResearchDesk repair path."""
import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

from .agent import PROMPT
from .repair import REPAIR_PROMPT
from .report_eval import code_hashes
from .report_policy import policy_spec
from .review import export_review, fingerprint
from .run_metrics import run_metrics_snapshot
from .storage import atomic_text
from .task_eval import evaluate_batch, generation_contract_spec, load_taskset, run_command, run_task
from .task_grading import TaskJudge, TASK_PROMPT
from .verification import ModelJudge, SYSTEM_PROMPT_V2, VerificationError, digest

ARM_SETS = {
    'comparison': ('baseline', 'researchdesk'),
    'baseline': ('baseline',),
    'candidate': ('split',),
    'transfer': ('researchdesk', 'split'),
    'directness': ('split', 'direct'),
}
ARM_REPORT_POLICIES = {'baseline': 'v1', 'researchdesk': 'v1', 'split': 'split-v1', 'direct': 'direct-v1'}


def save(path, data):
    atomic_text(path, json.dumps(data, ensure_ascii=False, indent=2))


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def freeze(dataset, model, maximum, timeout, arm_set='comparison'):
    data, tasks, documents = load_taskset(dataset)
    arms = ARM_SETS[arm_set]
    return dict(version=1, model=model, max_calls=maximum, timeout=timeout, arm_set=arm_set,
        max_sdk_requests=len(tasks) * len(arms) * (maximum + 2), external_provider_requests=0,
        controls=dict(temperature=0, sdk_retries=0, tools=['read_source', 'record_evidence'],
            context='full', tool_calls=10, report_policies={arm: policy_spec(ARM_REPORT_POLICIES[arm]) for arm in arms},
            report_prompt=digest(PROMPT), repair_prompt=digest(REPAIR_PROMPT),
            graders={'task': digest(TASK_PROMPT), 'citation': digest(SYSTEM_PROMPT_V2)},
            generation_contract=generation_contract_spec({'generation_contract': 'standard-v1'}),
            code=code_hashes(), dependencies=digest(Path('requirements.lock.txt').read_text(encoding='utf-8'))),
        dataset=data, documents={key: row['sha256'] for key, row in documents.items()},
        task_ids=[task['id'] for task in tasks])


class SavedJudge:
    def __init__(self, judge, path):
        self.judge, self.path = judge, path

    def __getattr__(self, name):
        return getattr(self.judge, name)

    def __call__(self, payload):
        self.path.mkdir(exist_ok=False)
        save(self.path / 'input.json', payload)
        try:
            return self.judge(payload)
        finally:
            save(self.path / 'response.json', dict(
                parsed=self.judge.last_output, text=getattr(self.judge, 'last_text', None),
                usage=self.judge.usage))


def stage_usage(events):
    starts = [event for _, event in events if event['event'] == 'model_started']
    ends = {event['model_call_id']: event.get('usage') for _, event in events
            if event['event'] == 'model_completed'}
    used = [ends.get(event['model_call_id']) for event in starts]
    return dict(requests=len(starts), tokens=sum(row['total_tokens'] for row in used)
                if all(isinstance(row, dict) and type(row.get('total_tokens')) is int for row in used)
                else None)


def metrics(record, result, path, criteria):
    quality = record.get('quality')
    rubric = result.get('task_grades', {}).get(record['task_id'], {}).get('criteria')
    rows = load(path / 'citation-quality.json')['units'] if quality else []
    counts = dict(required=len(criteria), passed=sum(row['passed'] for row in rubric) if rubric else None)
    return dict(task_success=record.get('success'), quality=quality, fixed_requirements=counts,
        fixed_requirement_coverage=counts['passed'] / counts['required'] if counts['passed'] is not None else None,
        unsupported_claims=sum(row['factual'] and not row['covered'] for row in rows) if quality else None,
        external_grading=dict(tokens=result.get('evaluator_total_tokens'),
                              elapsed_seconds=result.get('grading_elapsed_seconds')))


def run_arm(plan, dataset, task, data, documents, directory, arm, *, context_strategy="full", delegation=None, skills=None, skill_registry=None):
    timing = {}
    def runner(config, paths, task_dir, timeout):
        record = run_task(dict(config, max_model_calls=plan['max_calls'],
                              disable_generation_thinking=True, context_strategy=context_strategy, delegation=delegation,
                              skills=skills, skill_registry=skill_registry,
                              report_policy=plan['controls']['report_policies'][arm]['version']), paths, task_dir, timeout)
        timing['generation'] = record.get('elapsed_seconds')
        if arm == 'baseline' or record['generation_status'] != 'completed':
            return record
        source = Path(record['run_directory'])
        selected = source.parent / 'reviewed'
        selected = selected / source.name
        selected.parent.mkdir()
        timing['repair'] = run_command([sys.executable, '-m', 'researchdesk.repair', str(source),
                                        '--destination', str(selected)], Path.cwd(),
                                       task_dir / 'repair.log', timeout)
        if timing['repair']['returncode'] not in (0, 3) or timing['repair']['timed_out']:
            record.update(generation_status='repair_failed' if not timing['repair']['timed_out'] else 'repair_timed_out')
            return record
        state = load(selected / 'repair-state.json')
        record.update(run_directory=str(selected), review_run_subdirectory='reviewed', repair_selection=state['selection'], research_directory=str(source))
        return record

    name = plan['model']
    directory.mkdir()
    result_path = directory / 'evaluation'
    result = evaluate_batch(data, [dict(task, generation_contract='standard-v1')], documents, result_path,
        runner=runner, model_name=name, timeout=plan['timeout'],
        task_judge=SavedJudge(TaskJudge(name), directory / 'task-grade'),
        evidence_judge=SavedJudge(ModelJudge(name, prompt_version='v2'), directory / 'citation-grade'))
    record, = result['tasks']
    numbers = metrics(record, result, result_path, task['criteria'])
    numbers['external_grading']['requests'] = sum(
        (directory / name / 'input.json').is_file() for name in ('task-grade', 'citation-grade'))
    numbers['stage_latency'] = timing
    numbers['generation'] = record.get('generation_metrics')
    source = result_path / 'tasks' / task['id'] / 'research'
    research_runs = list(source.glob("[0-9a-f]" * 32))
    if len(research_runs) == 1 and (research_runs[0] / 'run.json').is_file():
        manifest = load(research_runs[0] / 'run.json')
        numbers['context_policy'] = manifest.get('context_policy')
        numbers['skills_policy'] = manifest.get('skills_policy')
        numbers['delegation_policy'] = manifest.get('delegation_policy')
        _, events = run_metrics_snapshot(research_runs[0])
        numbers['model_rounds'] = [dict(role=row.get('model_role'),
            message_content_chars=row.get('message_content_chars'))
            for _, row in events if row['event'] == 'model_started']
    if arm != 'baseline':
        forks = list((source / 'reviewed').glob('*/application.sqlite3'))
        if len(forks) == 1:
            runtime, events = run_metrics_snapshot(forks[0].parent)
            numbers['repair'] = stage_usage([(n, row) for n, row in events
                if row.get('model_role') == 'repair_verification'])
            generation = numbers['generation'] or {}
            repair_generation = stage_usage(events)
            for key, total in [('requests', 'model_calls'), ('tokens', 'total_tokens')]:
                start = generation.get(total)
                check = numbers['repair'][key]
                value = repair_generation[key]
                numbers['repair']['generation_' + key] = value - check - start if None not in (
                    value, start, check) else None
            numbers['repair_model_rounds'] = [dict(role=row.get('model_role'),
                message_content_chars=row.get('message_content_chars'))
                for _, row in events if row['event'] == 'model_started'][len(numbers.get('model_rounds', [])):]
            numbers['end_to_end_tools'] = {key: runtime.get(key) for key in (
                'tool_successes', 'tool_outcomes', 'tool_success_rate', 'provider_requests')}
    numbers['elapsed_seconds'] = result.get('evaluation_elapsed_seconds')
    base = numbers['generation'] or {}
    repair = numbers.get('repair', {})
    grade = numbers['external_grading']
    token_parts = [base.get('total_tokens'), grade['tokens']]
    request_parts = [base.get('model_calls'), grade['requests']]
    if 'repair' in timing:
        token_parts += [repair.get('tokens'), repair.get('generation_tokens')]
        request_parts += [repair.get('requests'), repair.get('generation_requests')]
    numbers['total_tokens'] = sum(token_parts) if None not in token_parts else None
    numbers['model_requests'] = sum(request_parts) if None not in request_parts else None
    if 'end_to_end_tools' not in numbers:
        numbers['end_to_end_tools'] = {key: base.get(key) for key in (
            'tool_successes', 'tool_outcomes', 'tool_success_rate', 'provider_requests')}
    numbers['scoring_status'] = result['status']
    numbers['generation_status'] = record['generation_status']
    save(directory / 'metrics.json', numbers)
    try:
        export_review(result_path, dataset, directory / 'human-review')
    except (VerificationError, OSError, KeyError, ValueError) as error:
        save(directory / 'review-export-error.json', dict(error_type=type(error).__name__))
    return numbers


def execute(dataset, directory):
    plan = load(directory / 'plan.json')
    expected = freeze(dataset, plan['model'], plan['max_calls'], plan['timeout'], plan['arm_set'])
    if fingerprint(plan) != fingerprint(expected):
        raise VerificationError('Experiment code, configuration or frozen dataset changed.')
    report = directory / 'execution'
    report.mkdir()
    load_dotenv()
    data, tasks, documents = load_taskset(dataset)
    results = {}
    for number, task in enumerate(tasks):
        outcomes = results[task['id']] = {}
        pair = report / task['id']
        pair.mkdir()
        # Alternate arm order across tasks to reduce order bias.
        arms = ARM_SETS[plan['arm_set']]
        for arm in arms if number % 2 == 0 else reversed(arms):
            print(task['id'], arm, flush=True)
            outcomes[arm] = run_arm(plan, dataset, task, data,
                {key: documents[key] for key in task['documents']}, pair / arm, arm)
            save(report / 'result.json', results)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'execute'])
    parser.add_argument('dataset', type=Path)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--arm-set', choices=ARM_SETS, default='comparison')
    parser.add_argument('--model', default='deepseek-flash')
    parser.add_argument('--max-model-calls', type=int, choices=range(4, 13), default=8)
    parser.add_argument('--timeout', type=int, choices=range(10, 601), default=180)
    args = parser.parse_args()
    if args.action == 'prepare':
        plan = freeze(args.dataset, args.model, args.max_model_calls, args.timeout, args.arm_set)
        args.directory.mkdir(parents=True, exist_ok=False)
        save(args.directory / 'plan.json', plan)
        print(f"Frozen tasks: {len(plan['task_ids'])}; maximum SDK requests: {plan['max_sdk_requests']}.")
    else:
        execute(args.dataset.resolve(), args.directory.resolve())


if __name__ == '__main__':
    main()

