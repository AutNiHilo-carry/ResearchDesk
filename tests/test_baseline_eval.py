import pytest
from researchdesk import baseline_eval, delegation_ablation, skills_ablation
from researchdesk.baseline_eval import freeze, stage_usage
from researchdesk.task_eval import application_assessment, generation_contract_spec, task_suffix
from pathlib import Path


def test_standard_evaluation_does_not_inherit_the_historical_200_character_gate():
    task = {"generation_contract": "standard-v1"}
    assert "200" not in task_suffix(task)
    contract = generation_contract_spec(task)
    record = dict(generation_contract=contract, generation_status="completed",
                  success=True, rubric={}, quality={})
    assessment = application_assessment(record, "complete")
    assert assessment["constraint_gate"] == "not_applicable"
    assert assessment["application_gate"] == "passed"


def test_frozen_budget_accounts_for_both_runtime_arms_and_all_external_graders():
    plan = freeze(Path("evals/portfolio-cases-v1.json"), "fixture", 6, 180)
    assert len(plan["task_ids"]) == 5
    assert plan["max_sdk_requests"] == 80
    assert plan["external_provider_requests"] == 0
    assert plan["controls"]["generation_contract"]["version"] == "standard-v1"


def test_started_but_unconfirmed_call_keeps_usage_unknown():
    events = [(1, dict(event="model_started", model_call_id="one")),
              (2, dict(event="model_completed", model_call_id="one", usage={"total_tokens": 12})),
              (3, dict(event="model_started", model_call_id="two"))]
    assert stage_usage(events) == {"requests": 2, "tokens": None}



@pytest.mark.parametrize("experiment", [delegation_ablation, skills_ablation])
def test_ablation_executes_with_frozen_baseline_policy(experiment, tmp_path, monkeypatch):
    dataset = Path("evals/directness-holdout-v1.json")
    plan = experiment.plan_for(dataset, "fixture", 6, 180)
    assert plan["max_sdk_requests"] == 72
    data, tasks, documents = baseline_eval.load_taskset(dataset)
    seen = []

    def run_task(config, paths, directory, timeout):
        seen.append(config["report_policy"])
        return {"task_id": config["id"], "generation_status": "generation_failed"}

    monkeypatch.setattr(baseline_eval, "run_task", run_task)
    monkeypatch.setattr(baseline_eval, "TaskJudge", lambda model: None)
    monkeypatch.setattr(baseline_eval, "ModelJudge", lambda model, **kwargs: None)
    task = tasks[0]
    metrics = baseline_eval.run_arm(plan, dataset, task, data,
        {name: documents[name] for name in task["documents"]}, tmp_path / "baseline", "baseline")
    assert seen == ["v1"]
    assert metrics["generation_status"] == "generation_failed"
