import json
from dataclasses import asdict
from io import BytesIO
from pathlib import Path
from shutil import copytree
import sys
from zipfile import ZipFile
import pytest
from langchain_core.messages import AIMessage
from researchdesk.context_policy import prepare_input
from researchdesk.ledger import Ledger
from researchdesk.model_budget import VERSION, model_budget_for
from researchdesk.policy import ToolLimits
from researchdesk.repair import fork_run, repair_run
from researchdesk.storage import RecoveryError, atomic_text
from researchdesk.verification import SYSTEM_PROMPT_V2, digest
from researchdesk.workflow import create_workflow, run_workflow
from researchdesk import workflow as orchestration


class Checker:
    prompt_sha256 = digest(SYSTEM_PROMPT_V2)
    prompt_version = "report-quote-v2"
    usage = dict(input_tokens=1, output_tokens=1, total_tokens=2)
    def __init__(self, verdict="supported"):
        self.verdict = verdict
        self.calls = 0
    def __call__(self, payload):
        self.calls += 1
        return {"units": [dict(unit_id=row["unit_id"], factual=True, reason="Fixture reference",
            links=[dict(evidence_id=eid, verdict=self.verdict, reason="Fixture decision") for eid in row["citations"]])
            for row in payload["units"]]}


@pytest.fixture
def workflow(tmp_path):
    document = tmp_path / "source.md"
    document.write_text("A fact.", encoding="utf-8")
    root = tmp_path / "workflow"
    create_workflow(root, "Question", [document], model="fixture", local_only=True)
    calls = []
    def research(args, *, model_name=None):
        calls.append(list(args))
        output = Path(args[args.index("--output")+1])
        if "--resume" in args:
            run = output / args[args.index("--resume")+1]
            ledger = Ledger(run, resume=True)
            metadata = json.loads((run / "run.json").read_text(encoding="utf-8"))
            evidence = next(iter(ledger.evidence.values()))
        else:
            run = output / ("a" * 32)
            ledger = Ledger(run)
            doc = Path(args[args.index("--document")+1])
            source = ledger.add_source(doc.name, str(doc), doc.read_text(encoding="utf-8"), "local")
            question = args[args.index("--")+1]
            initial, context = prepare_input(question, [source])
            maximum = int(args[args.index("--max-model-calls")+1])
            metadata = dict(format_version=2, status="running", prepared=True, requires_search=False,
                mode="live", model=model_name, question=question, model_policy=dict(version=VERSION, max_calls=maximum),
                context_policy=context, allowed_tools=["read_source", "record_evidence"],
                tool_scope="local_documents_only", tool_policy=asdict(ToolLimits()))
            atomic_text(run / "run.json", json.dumps(metadata))
            atomic_text(run / "input.json", json.dumps(initial, ensure_ascii=False))
            budget = model_budget_for(ledger)
            budget.admit("fixture-generation", "generation")
            budget.finish("fixture-generation", "completed", dict(input_tokens=1, output_tokens=1, total_tokens=2))
            evidence = ledger.add_evidence("A fact", source["id"], "A fact.")
        try:
            ledger.save_report(f"A fact.[{evidence['id']}]")
            metadata["status"] = "completed"
            atomic_text(run / "run.json", json.dumps(metadata))
        finally:
            ledger.store.close()
        return 0
    return root, research, calls


def repair_fixture(checker, calls):
    def repair(source, destination, *, resume=False):
        calls.append("repair")
        def graph(ledger, initial, limits, model, **kwargs):
            eid = next(iter(ledger.evidence))
            return {"messages": [AIMessage(content=f"A fact.[{eid}]")]}
        return repair_run(source, destination, checker=checker, graph_runner=graph, resume=resume)
    return repair


@pytest.mark.parametrize("scenario", ["supported", "unsupported", "interrupted", "budget", "uncertain", "unchecked",
                                     "too_many_lines", "too_many_chars"])
def test_workbench_checked_workflow_uses_saved_gate(tmp_path, monkeypatch, scenario):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from researchdesk import cli, recovery, web
    from researchdesk.review import blank_review, fingerprint

    monkeypatch.setenv("DEEPSEEK_API_KEY", "scripted")
    monkeypatch.setenv("DEEPSEEK_MODEL", "fixture")
    monkeypatch.setattr(cli, "load_dotenv", lambda: None)
    runs, repairs = [], []

    class UncertainChecker(Checker):
        def __call__(self, payload):
            self.calls += 1
            raise RuntimeError("Fixture verification outcome not saved")

    checker = UncertainChecker() if scenario == "uncertain" else Checker(
        "unsupported" if scenario == "unsupported" else "supported",
    )
    oversized = scenario in {"too_many_lines", "too_many_chars"}
    blocked = scenario in {"budget", "uncertain"} or oversized
    model_limit = 1 if scenario == "budget" else 4

    def graph(ledger, *_args, **_kwargs):
        runs.append(ledger.directory.name)
        if scenario == "interrupted" and len(runs) == 1:
            raise KeyboardInterrupt
        source, = ledger.sources.values()
        evidence = ledger.add_evidence("Audit logs", source["id"], source["content"])
        budget = model_budget_for(ledger)
        budget.admit("fixture-research", "generation")
        budget.finish("fixture-research", "completed", checker.usage)
        line = f"Audit logs are supported.[{evidence['id']}]"
        if scenario == "too_many_lines":
            line = "\n".join(f"{number}. {line}" for number in range(61))
        if scenario == "too_many_chars":
            line += "x" * 60000
        return {"messages": [AIMessage(content=line)]}

    monkeypatch.setattr(recovery, "run_graph", graph)
    monkeypatch.setattr(orchestration, "run_workflow", lambda directory: run_workflow(
        directory, repair_runner=repair_fixture(checker, repairs)))
    monkeypatch.setattr(web.Runs, "launch", lambda self, job, action: web.worker(self.root, job.name, action))
    with TestClient(web.create_app(tmp_path, allow_live=True), base_url="http://127.0.0.1") as client:
        assert 'id="checked-workflow"' in client.get("/").text
        assert 'id="upload-independent-review"' in client.get("/").text
        assert client.post("/api/runs", json={"checked_workflow": True}).status_code == 422
        body = {"mode": "local", "question": "Does it support audit logs?", "notes": "Audit logs are supported.",
                "checked_workflow": scenario != "unchecked", "max_model_calls": model_limit}
        if body["checked_workflow"]:
            assert client.post("/api/runs", json=dict(body, repair_unknown_citations=True)).status_code == 422
        started = client.post("/api/runs", json=body)
        assert started.status_code == 202
        run_id = started.json()["id"]
        url = "/api/runs/" + run_id
        if scenario == "interrupted":
            assert started.json()["can_resume"]
            assert client.get(url + "/review.zip").status_code == 409
            assert client.post(url + "/review", json={}).status_code == 409
            resumed = client.post(url + "/resume")
            assert resumed.status_code == 202 and resumed.json()["id"] == run_id
            assert len(runs) == 2 and runs[0] == runs[1]
        result = client.get(url)
        assert result.status_code == 200
        detail = result.json()
        if scenario == "unchecked":
            assert detail["report"] and detail["status"] == "completed"
            assert detail["report_assurance"] == "citation_integrity_only" and not detail["can_review"]
            assert client.get(url + "/report.zip").status_code == 200
            assert client.get(url + "/review.zip").status_code == 409
            assert not repairs and checker.calls == 0
            return
        assert detail["model_limit"] == model_limit and detail["quality"]["human_review"] == "pending"
        assert detail["can_review"] and detail["report"]
        root = tmp_path / "jobs" / run_id / "workflow"
        workflow_state = json.loads((root / "workflow.json").read_text(encoding="utf-8"))
        assert workflow_state["plan"]["disable_generation_thinking"] is True
        for category, field in (("research", "source_run_id"), ("candidate", "candidate_run_id")):
            manifest = json.loads((root / category / workflow_state[field] / "run.json").read_text(encoding="utf-8"))
            assert manifest["model_settings"]["thinking"] == "disabled"
        summary = client.get(url + "/run-summary.json").json()
        assert summary["quality"] == detail["quality"]
        assert summary["report_assurance"] == detail["report_assurance"]
        if blocked:
            original_dir = root / "research" / workflow_state["source_run_id"]
            assert detail["report"] == (original_dir / "draft.md").read_text(encoding="utf-8")
            assert summary["citation_check"] == detail["citation_check"]
            assert detail["report_assurance"] == "review_only"
            assert not detail["can_resume"] and not detail["can_stop"]
            count = 1 if scenario == "budget" or oversized else 2
            assert detail["metrics"]["model_budget"] == {
                "limit": model_limit, "reserved": count, "remaining": model_limit - count,
            }
        exported = client.get(url + "/review.zip")
        assert exported.status_code == 200 and exported.headers["cache-control"] == "no-store"
        with ZipFile(BytesIO(exported.content)) as review:
            names = {"packet.json", "review.json", "reading.md", "citation-provenance.json"}
            if blocked:
                names.add("review-status.json")
                assert json.loads(review.read("review-status.json")) == {
                    "report_assurance": "review_only", "report_role": "original",
                    "semantic_verification": "incomplete",
                }
            assert set(review.namelist()) == names
            packet = json.loads(review.read("packet.json"))
            content = packet["content"]
            assert packet["sha256"] == fingerprint(content)
            provenance = json.loads(review.read("citation-provenance.json"))
            evidence_id, = content["tasks"][0]["evidence"]
            assert detail["evidence"][evidence_id]["source_origin"] == "local_document"
            assert provenance == {
                "report_sha256": content["report_sha256"],
                "sources_by_citation": {evidence_id: "local_document"},
            }
            assert json.loads(review.read("review.json")) == blank_review(content, packet["sha256"])
            task, = content["tasks"]
            if oversized:
                assert len(task["units"]) == (61 if scenario == "too_many_lines" else 1)
            assert task["report"] == detail["report"] and content["report_sha256"] == digest(detail["report"])
            assert task["question"] == body["question"]
            source, = task["sources"].values()
            assert source["location"] == "01-notes.md" and source["content"] == body["notes"]
            reading = review.read("reading.md").decode()
            if blocked:
                assert "模型语义核查未完成" in reading
            assert body["notes"] in reading and str(tmp_path) not in reading
            assert b"model_support_gate_passed" not in review.read("packet.json")
            submission = json.loads(review.read("review.json"))
        assert client.post(url + "/review", json=submission).status_code == 422
        submission.update(reviewer="Fixture reviewer", reviewed_at="2026-12-02T12:00:00+08:00")
        form_task, = submission["tasks"]
        for unit in form_task["units"]:
            unit.update(factual=True, reason="The report makes a factual claim.")
            for link in unit["links"]:
                link.update(verdict="supported", reason="The cited notes support the claim.")
        for criterion in form_task["criteria"]:
            criterion.update(passed=True, report_quote="Audit logs are supported.", reason="Fixture approval.")
        assert client.post(url + "/review", json=dict(submission, packet_sha256="0" * 64)).status_code == 422
        if scenario == "too_many_lines":
            removed = form_task["units"].pop()
            assert client.post(url + "/review", json=submission).status_code == 422
            form_task["units"].append(removed)
        original_state = (root / "workflow.json").read_bytes()
        accepted = client.post(url + "/review", json=submission)
        assert accepted.status_code == 200
        assert accepted.json()["status"] == detail["status"]
        quality = accepted.json()["quality"]
        assert quality["status"] == detail["quality"]["status"] and quality["human_review"] == "recorded"
        assert quality["human_review_result"] == {
            "business_passed": True, "citation_precision": 1.0, "evidence_coverage": 1.0,
        }
        assert (root / "workflow.json").read_bytes() == original_state
        assert client.get(url + "/run-summary.json").json()["quality"] == quality
        assert client.post(url + "/review", json=submission).json()["quality"] == quality
        assert client.post(url + "/review", json=dict(submission, reviewer="Different")).status_code == 409
        report = client.get(url + "/report.zip")
        if blocked:
            expected = {"budget": "budget_exhausted", "uncertain": "verification_outcome_uncertain"}
            expected = expected.get(scenario, "verification_input_too_large")
            assert detail["quality"]["status"] == expected and detail["quality"]["phase"] == "repair"
            assert report.status_code == 409
            assert checker.calls == (0 if scenario == "budget" or oversized else 1)
            assert client.get(url).json()["metrics"] == detail["metrics"]
            assert client.get(url).json()["report_assurance"] == "review_only"
            assert client.get(url).json()["quality"] == quality
            (original_dir / "report.md").write_text("Invalid original report.", encoding="utf-8")
            unusable = client.get(url).json()
            assert unusable["report"] is None and not unusable["can_review"]
            assert client.get(url + "/review.zip").status_code == 409
        elif scenario == "unsupported":
            assert detail["report_assurance"] == "review_only"
            assert detail["status"] == detail["quality"]["status"] == "needs_review"
            assert detail["quality"]["repair_rounds"] == 1 and checker.calls == 2
            assert "Audit logs" in detail["report"] and report.status_code == 409
        else:
            assert detail["report_assurance"] == "model_support_passed"
            assert detail["status"] == "completed" and detail["quality"]["status"] == "model_support_gate_passed"
            assert detail["quality"]["repair_rounds"] == 0 and checker.calls == 1
            assert "Audit logs" in detail["report"] and report.status_code == 200
            job = tmp_path / "jobs" / run_id
            receipt_path = job / "human-review.json"
            receipt = json.loads(receipt_path.read_bytes())
            alternate_result = dict(business_passed=False, citation_precision=0, evidence_coverage=0)
            atomic_text(receipt_path, json.dumps(dict(receipt, outcome=alternate_result)))
            assert client.get(url).json()["quality"] == quality
            assert client.get(url + "/run-summary.json").json()["quality"] == quality
            with ZipFile(BytesIO(client.get(url + "/report.zip").content)) as archive:
                assert json.loads(archive.read("run-summary.json"))["quality"] == quality
            assert client.post(url + "/review", json=submission).json()["quality"] == quality
            atomic_text(receipt_path, json.dumps(dict(receipt, packet_sha256="0" * 64)))
            assert client.get(url).json()["quality"]["human_review"] == "invalid"
            atomic_text(receipt_path, "{")
            history = client.get("/api/runs")
            assert history.status_code == 200 and history.json()["runs"][0]["quality"]["human_review"] == "invalid"
            assert client.get(url).json()["quality"]["human_review"] == "invalid"
            assert client.get(url + "/review.zip").status_code == 200
            assert client.post(url + "/review", json=submission).json()["quality"] == quality

            moved = tmp_path / "moved"
            copytree(job, moved / "jobs" / run_id)
            with TestClient(web.create_app(moved), base_url="http://127.0.0.1") as relocated:
                assert relocated.get(url).json()["quality"] == quality
                assert relocated.get(url + "/review.zip").status_code == 200
                assert relocated.get(url + "/report.zip").status_code == 200
            path = job / "workflow" / "workflow.json"
            state = json.loads(path.read_text(encoding="utf-8"))
            directory = Path(state["result"]["selected_report"]).parent
            legacy, _ = web.independent_review_packet(directory, legacy=True)
            legacy_hash = fingerprint(legacy)
            legacy_submission = dict(submission, packet_sha256=legacy_hash)
            atomic_text(receipt_path, json.dumps(dict(receipt, packet_sha256=legacy_hash,
                                                      submission=legacy_submission)))
            assert client.get(url).json()["quality"] == quality
            assert client.post(url + "/review", json=legacy_submission).status_code == 200
            state["result"]["report_sha256"] = "0" * 64
            atomic_text(path, json.dumps(state, ensure_ascii=False))
            assert client.get(url + "/report.zip").status_code == 409
            assert client.get(url + "/review.zip").status_code == 409
        assert len(repairs) == 1


def test_single_command_pipeline_and_completed_resume_do_not_repeat_models(workflow):
    root, research, calls = workflow
    checker, repairs = Checker(), []
    repair = repair_fixture(checker, repairs)
    state = run_workflow(root, research_runner=research, repair_runner=repair)
    assert state["status"] == "model_support_gate_passed" and state["last_returncode"] == 0
    assert state["human_review"] == state["result"]["human_review"] == "pending"
    assert state["result"]["repair_rounds"] == 0 and state["result"]["selected"] == "original"
    assert Path(state["diagnostics"], "selected.json").is_file()
    cached = run_workflow(root, research_runner=research, repair_runner=repair)
    assert cached == state and len(calls) == len(repairs) == checker.calls == 1
    (root / "summary.md").unlink()
    assert run_workflow(root, research_runner=research, repair_runner=repair) == state
    assert (root / "summary.md").is_file() and checker.calls == len(calls) == 1


def test_rejected_candidate_remains_needs_review_and_is_not_retried_until_pass(workflow):
    root, research, calls = workflow
    checker, repairs = Checker("unsupported"), []
    repair = repair_fixture(checker, repairs)
    state = run_workflow(root, research_runner=research, repair_runner=repair)
    assert state["status"] == "needs_review" and state["last_returncode"] == 3
    assert state["result"]["selected"] == "original" and state["result"]["repair_rounds"] == 1
    assert run_workflow(root, research_runner=research, repair_runner=repair) == state
    assert len(calls) == len(repairs) == 1 and checker.calls == 2


@pytest.mark.parametrize("verdict, expected_exit", [("supported", 0), ("unsupported", 3)])
def test_offline_result_checks_fallback_to_original_without_rewriting_state(workflow, tmp_path, verdict, expected_exit):
    root, research, _ = workflow
    state = run_workflow(root, research_runner=research, repair_runner=repair_fixture(Checker(verdict), []))
    raw = (root / "workflow.json").read_bytes()
    result = orchestration.check_result(root, tmp_path / "offline")
    assert result["exit_code"] == expected_exit == state["last_returncode"]
    assert result["selected"] == "original" and result["factuality_gate"]["status"] == "not_applicable"
    assert result["final_acceptance"] == "pending" and result["api_requests"] == 0
    assert (root / "workflow.json").read_bytes() == raw


@pytest.mark.parametrize("candidate_label, status, exit_code", [
    ("supported", "passed", 0),
    ("legacy_not_applicable", "review_required", 3),
    ("replacement_supported", "passed", 0),
    ("replacement_not_applicable", "not_applicable", 3),
    ("v2_replacement_not_applicable", "unknown", 3),
    ("unmatched", "unknown", 3),
    ("not_applicable", "not_applicable", 3),
    ("ambiguous", "not_applicable", 3),
    ("rewritten", "not_applicable", 3),
])
def test_offline_workflow_cli_rechecks_selected_candidate_factuality(
        workflow, tmp_path, monkeypatch, candidate_label, status, exit_code):
    root, research, _ = workflow

    class ChangingChecker(Checker):
        def __call__(self, payload):
            result = super().__call__(payload)
            first = result["units"][0]
            if self.calls == 1:
                first["links"][0]["verdict"] = "unsupported"
            elif candidate_label.endswith("not_applicable"):
                first["factual"] = False
                first["links"][0]["verdict"] = "not_applicable"
            return result

    def repair(source, destination, *, resume=False):
        def graph(ledger, *args, **kwargs):
            evidence_id = next(iter(ledger.evidence))
            text = "A different line." if candidate_label in {"unmatched", "rewritten"} else "A fact."
            lead_evidence = evidence_id
            if "replacement" in candidate_label:
                document, = ledger.sources.values()
                lead_evidence = ledger.add_evidence("Replacement citation", document["id"], "A fact.")["id"]
                assert lead_evidence != evidence_id
            lead = f"{text}[{lead_evidence}]"
            lines = [lead, f"Another line.[{evidence_id}]"]
            if candidate_label == "ambiguous":
                lines.insert(0, lead)
            return {"messages": [AIMessage(content="\n".join(lines))]}
        if candidate_label in {"unmatched", "legacy_not_applicable", "v2_replacement_not_applicable"} and not resume:
            fork_run(source, destination)
            state_path = destination / "repair-state.json"
            historical = json.loads(state_path.read_bytes())
            historical["version"] = 2 if candidate_label.startswith("v2_") else 1
            if candidate_label == "unmatched":
                historical.pop("fact_retention_policy")
            atomic_text(state_path, json.dumps(historical))
            resume = True
        return repair_run(source, destination, checker=ChangingChecker(), graph_runner=graph, resume=resume)

    state = run_workflow(root, research_runner=research, repair_runner=repair)
    rejected = {
        "rewritten": "original_factual_lines_changed",
        "not_applicable": "unchanged_unit_factuality_changed",
        "replacement_not_applicable": "unchanged_unit_factuality_changed",
        "ambiguous": "ambiguous_unchanged_units",
    }.get(candidate_label)
    if rejected:
        assert state["status"] == "needs_review" and state["result"]["selected"] == "original"
        assert state["result"]["repair_selection"]["reasons"] == [rejected]
        candidate_root = root / "candidate" / state["candidate_run_id"]
        scored_path = candidate_root / "revisions" / "candidate-quality.json"
        assert scored_path.is_file()
        if candidate_label == "rewritten":
            review_path = Path(state["diagnostics"]) / "repair-review.json"
            review = json.loads(review_path.read_bytes())
            assert review["status"] == "diagnostic_only"
            assert review["changed_fact_review"][0]["text"].startswith("A fact.")
            assert review["changed_fact_review"][0]["correction_leads"] == []
            assert review_path.with_suffix(".md").is_file()
        if candidate_label == "replacement_not_applicable":
            from researchdesk.repair_diagnostics import diagnose

            quality = json.loads(scored_path.read_bytes())["result"]["metrics"]
            assert quality["evidence_coverage"] == 1 and quality["factual_units"] == 1
            diagnostic = diagnose(candidate_root)["factuality_check"]
            assert diagnostic["scope"] == "text_without_citation_markers"
            assert diagnostic["status"] == "review_required"
            assert diagnostic["changes"][0]["original_factual"] is True
            assert diagnostic["changes"][0]["candidate_factual"] is False
        assert run_workflow(root, research_runner=research, repair_runner=repair) == state
    else:
        assert state["status"] == "model_support_gate_passed" and state["result"]["selected"] == "candidate"
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}

    def forbidden(*args, **kwargs):
        pytest.fail("The offline check must not load credentials or resume a workflow")

    monkeypatch.setattr(orchestration, "load_dotenv", forbidden)
    monkeypatch.setattr(orchestration, "run_workflow", forbidden)
    output = tmp_path / "check"
    monkeypatch.setattr(sys, "argv", ["workflow", "--check-result", str(root), "--output", str(output)])
    assert orchestration.main() == exit_code
    gate = json.loads((output / "gate.json").read_bytes())
    assert gate["status"] == ("passed" if exit_code == 0 else "review_required")
    assert gate["factuality_gate"]["status"] == status
    assert gate["model_support_gate"]["accepted"] == (rejected is None)
    if rejected is None:
        matched = 0 if candidate_label in {"unmatched", "v2_replacement_not_applicable"} else 1
        assert gate["factuality_gate"]["matched_units"] == matched
    assert before == {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert orchestration.main() == 1  # Existing results cannot be overwritten.


@pytest.mark.parametrize("mutation", ["report", "corpus", "unfinished"])
def test_workflow_check_rejects_changed_or_unfinished_inputs(workflow, tmp_path, mutation):
    root, research, _ = workflow
    if mutation != "unfinished":
        state = run_workflow(root, research_runner=research, repair_runner=repair_fixture(Checker(), []))
        path = (Path(state["result"]["selected_report"]) if mutation == "report"
                else root / state["plan"]["documents"][0]["path"])
        path.write_bytes(path.read_bytes() + b" changed")
    output = tmp_path / "check"
    with pytest.raises(RecoveryError):
        orchestration.check_result(root, output)
    assert not output.exists()


def test_report_changed_after_completion_cannot_reuse_cached_gate(workflow):
    root, research, calls = workflow
    state = run_workflow(root, research_runner=research, repair_runner=repair_fixture(Checker(), []))
    report = Path(state["result"]["selected_report"])
    report.write_text(report.read_text(encoding="utf-8")+"Changed appendix.", encoding="utf-8")
    state = run_workflow(root, research_runner=research, repair_runner=repair_fixture(Checker(), []))
    assert state["status"] == "needs_inspection" and state["last_returncode"] == 1 and len(calls) == 1


def test_interruption_between_phases_does_not_restart_research(workflow):
    root, research, calls = workflow
    def interrupted(*args, **kwargs):
        raise KeyboardInterrupt()
    state = run_workflow(root, research_runner=research, repair_runner=interrupted)
    assert state["status"] == "interrupted" and state["phase"] == "repair"
    state = run_workflow(root, research_runner=research, repair_runner=repair_fixture(Checker(), []))
    assert state["status"] == "model_support_gate_passed" and len(calls) == 1


def test_interrupted_research_resumes_the_existing_run_id(workflow):
    root, research, calls = workflow
    def interrupted(args, **kwargs):
        code = research(args, **kwargs)
        if len(calls) == 1:
            run = root / "research" / ("a" * 32)
            metadata = json.loads((run / "run.json").read_text(encoding="utf-8"))
            metadata["status"] = "interrupted"
            atomic_text(run / "run.json", json.dumps(metadata))
            return 130
        return code
    state = run_workflow(root, research_runner=interrupted, repair_runner=repair_fixture(Checker(), []))
    original = state["source_run_id"]
    assert state["phase"] == "research" and state["status"] == "interrupted"
    state = run_workflow(root, research_runner=interrupted, repair_runner=repair_fixture(Checker(), []))
    assert state["status"] == "model_support_gate_passed" and state["source_run_id"] == original
    assert calls[1][:2] == ["--resume", original] and len(list((root / "research").iterdir())) == 1


def test_cached_verification_for_other_input_is_rejected_without_regrading(workflow):
    root, research, calls = workflow
    checker = Checker()
    repair = repair_fixture(checker, [])
    state = run_workflow(root, research_runner=research, repair_runner=repair)
    path = root / "candidate" / state["candidate_run_id"] / "revisions" / "original-quality.json"
    cached = json.loads(path.read_text(encoding="utf-8"))
    cached["input_sha256"] = "different-input"
    atomic_text(path, json.dumps(cached))
    state = run_workflow(root, research_runner=research, repair_runner=repair)
    assert state["status"] == "needs_inspection" and checker.calls == len(calls) == 1


@pytest.mark.parametrize("unscored", ["\n```text\nUnverified assertion\n```", "\n## Evidence Ledger\nUnverified assertion"])
def test_unscored_sections_cannot_pass_by_hiding_from_line_verification(workflow, unscored):
    root, research, calls = workflow
    checker = Checker()
    def hidden(args, **kwargs):
        code = research(args, **kwargs)
        draft = root / "research" / ("a" * 32) / "draft.md"
        atomic_text(draft, draft.read_text(encoding="utf-8") + unscored)
        return code
    state = run_workflow(root, research_runner=hidden, repair_runner=repair_fixture(checker, []))
    assert state["status"] == "needs_inspection" and checker.calls == 0


def test_uncertain_verification_is_not_automatically_paid_again(workflow):
    root, research, calls = workflow
    class Broken(Checker):
        def __call__(self, payload):
            self.calls += 1
            raise RuntimeError("Fixture network outcome unknown")
    checker, repairs = Broken(), []
    repair = repair_fixture(checker, repairs)
    state = run_workflow(root, research_runner=research, repair_runner=repair)
    assert state["status"] == "verification_outcome_uncertain"
    state = run_workflow(root, research_runner=research, repair_runner=repair)
    assert state["status"] == "verification_outcome_uncertain" and checker.calls == 1 and len(calls) == 1


def test_frozen_document_changes_stop_before_model_execution(workflow):
    root, research, calls = workflow
    next((root / "corpus").iterdir()).write_text("Changed fact.", encoding="utf-8")
    state = run_workflow(root, research_runner=research)
    assert state["status"] == "needs_inspection" and calls == []


def test_unprepared_partial_fork_does_not_create_another_candidate(workflow):
    root, research, calls = workflow
    state = json.loads((root / "workflow.json").read_text(encoding="utf-8"))
    candidate = root / "candidate" / state["candidate_run_id"]
    candidate.mkdir(parents=True)
    state = run_workflow(root, research_runner=research)
    assert state["status"] == "needs_inspection"
    assert list((root / "candidate").iterdir()) == [candidate] and len(calls) == 1


def test_zero_model_budget_stops_workflow_and_resume_without_requests(tmp_path, monkeypatch):
    from test_agent import ScriptedToolModel
    doc = tmp_path / "source.md"
    doc.write_text("A fact.", encoding="utf-8")
    root = tmp_path / "workflow"
    create_workflow(root, "--doctor", [doc], model="fixture", local_only=True, maximum=0)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fixture")
    monkeypatch.setattr("researchdesk.cli.load_dotenv", lambda: None)
    monkeypatch.setattr("researchdesk.agent.ChatDeepSeek", lambda **kwargs: ScriptedToolModel(messages=iter([])))
    state = run_workflow(root)
    assert state["status"] == "budget_exhausted" and state["last_returncode"] == 4
    first = state["source_run_id"]
    state = run_workflow(root)
    assert state["status"] == "budget_exhausted" and state["source_run_id"] == first
    assert list((root / "research").iterdir()) == [root / "research" / first]
    assert state["diagnostics"] is not None
