"""Compare no guidance, all research skills, and one task-specific skill."""
import argparse
from pathlib import Path

from dotenv import load_dotenv

from .baseline_eval import freeze, load, run_arm, save
from .skills_policy import MODES as STRATEGIES, ROOT
from .verification import digest
from .review import fingerprint
from .task_eval import load_taskset
from .verification import VerificationError


def plan_for(dataset, model, maximum, timeout):
    plan = freeze(dataset, model, maximum, timeout, 'transfer')
    if len(plan['task_ids']) != 3:
        raise VerificationError("Skill ablation requires three tasks.")
    plan['controls']['skills'] = {str(p.relative_to(ROOT)): digest(p.read_text(encoding='utf-8'))
                                  for p in sorted(ROOT.rglob('SKILL.md'))}
    plan.update(arm_order=list(STRATEGIES), max_sdk_requests=9 * (maximum + 2),
                kind='skills_ablation')
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'execute'])
    parser.add_argument('dataset', type=Path)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--max-model-calls', type=int, choices=range(4, 13), default=8)
    args = parser.parse_args()
    directory, dataset = args.directory.resolve(), args.dataset.resolve()
    if args.action == 'prepare':
        plan = plan_for(dataset, 'deepseek-flash', args.max_model_calls, 180)
        directory.mkdir(parents=True)
        save(directory / 'plan.json', plan)
        print(f"Maximum SDK requests: {plan['max_sdk_requests']}; search requests: 0.")
        return
    plan = load(directory / 'plan.json')
    if fingerprint(plan) != fingerprint(plan_for(dataset, plan['model'], plan['max_calls'], plan['timeout'])):
        raise VerificationError('Skill experiment code, corpus or settings changed.')
    execution = directory / 'execution'
    execution.mkdir()
    load_dotenv()
    data, tasks, documents = load_taskset(dataset)
    results = {}
    for index, task in enumerate(tasks):
        rows = results[task['id']] = {}
        target = execution / task['id']
        target.mkdir()
        order = STRATEGIES[index:] + STRATEGIES[:index]
        for strategy in order:
            print(task['id'], strategy, flush=True)
            rows[strategy] = run_arm(plan, dataset, task, data,
                {key: documents[key] for key in task['documents']},
                target / strategy, 'baseline', context_strategy='full', skills=strategy)
            save(execution / 'result.json', results)


if __name__ == '__main__':
    main()

