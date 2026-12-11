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

