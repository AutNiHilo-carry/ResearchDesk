import json
import sqlite3
from io import BytesIO
from zipfile import ZipFile
from contextlib import closing

import pytest
from langchain_core.messages import AIMessage

from researchdesk import citation_repair, cli, recovery
from researchdesk.final_body_gate import verify_completed
from researchdesk.ledger import Ledger
from researchdesk.model_budget import model_budget_for
from researchdesk.storage import RecoveryError
from researchdesk.verification import SYSTEM_PROMPT_V2, digest


@pytest.mark.parametrize("scenario", [
    "valid", "invalid_mapping", "no_budget", "resume", "interrupted_request", "default", "fenced",
    "workbench", "workbench_capped", "unrelated_evidence", "missing_judgment", "interrupted_verification",
    "uncapped_fenced",
])
def test_cli_publication_repair(tmp_path, monkeypatch, scenario):
    source_file = tmp_path / "source.md"
    source = ("The library exports CSV." if scenario == "unrelated_evidence"
              else "The system supports audit logs.")
    source_file.write_text(source, encoding="utf-8")
    output = tmp_path / "runs"
    unknown = "E0000000000000000"
    requests = []
    judgments = []
    monkeypatch.setenv("DEEPSEEK_API_KEY", "offline-fixture")
    monkeypatch.setattr(cli, "load_dotenv", lambda: None)

    def fake_graph(ledger, *_args, **_kwargs):
        source, = ledger.sources.values()
        evidence = ledger.add_evidence("Audit logs", source["id"], source["content"])
        budget = model_budget_for(ledger)
        if not budget.store.records("fixture_generation"):
            budget.admit("initial", "generation")
            budget.finish("initial", "completed")
            budget.store.save_record("fixture_generation", {"id": "initial"})
        body = f"Audit logs are supported.[{unknown}]"
        if scenario == "fenced":
            body = "```\n" + body + "\n```"
        if scenario == "uncapped_fenced":
            body += f"\n```\nexample [{unknown}]\n```"
        if scenario == "workbench":
            body = "Additional report context. " * 10 + "\n" + body
        if scenario == "workbench_capped":
            body = body.replace(unknown, evidence["id"])
        return {"messages": [AIMessage(content=body)]}

    def fake_mapping(_model, raw):
        payload = json.loads(raw)
        assert payload["unknown_ids"] == [unknown]
        known, = payload["evidence"]
        requests.append(payload)
        if scenario == "interrupted_request":
            raise KeyboardInterrupt
        replacement = unknown if scenario == "invalid_mapping" else known
        return AIMessage(content=json.dumps({unknown: replacement}))

    monkeypatch.setattr(recovery, "run_graph", fake_graph)
    monkeypatch.setattr(citation_repair, "request_mapping", fake_mapping)

    class FixtureJudge:
        prompt_version = "report-quote-v2"
        prompt_sha256 = digest(SYSTEM_PROMPT_V2)
        usage = None

        def __init__(self, _model, *, prompt_version):
            assert prompt_version == "v2"

        def __call__(self, payload):
            judgments.append(payload)
            if scenario == "interrupted_verification":
                raise KeyboardInterrupt
            if scenario == "missing_judgment":
                return {"units": []}
            unit, = payload["units"]
            evidence, = payload["evidence"]
            assert unit["citations"] == [evidence["evidence_id"]]
            decision = "unsupported" if scenario == "unrelated_evidence" else "supported"
            return {"units": [dict(unit_id=unit["unit_id"], factual=True, reason="fixture",
                links=[dict(evidence_id=evidence["evidence_id"], verdict=decision, reason="fixture")])]}

    monkeypatch.setattr(citation_repair, "ModelJudge", FixtureJudge)

    if scenario in {"workbench", "workbench_capped"}:
        pytest.importorskip("fastapi")
        from fastapi.testclient import TestClient
        from researchdesk import web

        monkeypatch.setattr(web.Runs, "launch", lambda self, job, action: web.worker(
            self.root, job.name, action))
        with TestClient(web.create_app(output, allow_live=True), base_url="http://127.0.0.1") as client:
            page = client.get("/").text
            assert 'id="repair-unknown-citations"' in page and 'id="citation-repair"' in page
            assert 'id="final-body-limit"' in page
            assert client.post("/api/runs", json={"repair_unknown_citations": True}).status_code == 422
            assert client.post("/api/runs", json={"final_body_limit": 200}).status_code == 422
            capped = scenario == "workbench_capped"
            start = client.post("/api/runs", json={
                "mode": "local", "question": "Does it support logs?",
                "notes": "The system supports audit logs.", "max_model_calls": 3,
                "repair_unknown_citations": not capped, "final_body_limit": 5 if capped else None,
            })
            assert start.status_code == 202
            url = "/api/runs/" + start.json()["id"]
            run = client.get(url).json()
            directory = output / "research" / run["id"]
            receipt = json.loads((directory / "final-body-check.json").read_text(encoding="utf-8"))
            if capped:
                assert run["status"] == "failed" and not requests and not judgments
                assert receipt["body_constraints"]["reasons"] == ["body_too_long"]
                assert receipt["body_constraints"]["policy"]["max_chars"] == 5
                assert receipt["citation_structure"] == "passed"
                return
            assert run["status"] == "completed" and len(requests) == len(judgments) == 1
            assert run["report_assurance"] == "citation_integrity_only" and not run["can_review"]
            assert len(run["report"]) > 200 and receipt["body_constraints"] is None
            assert unknown not in run["report"]
            repair = {"request_state": "completed", "replacement_count": 1}
            assert run["metrics"]["citation_repair"] == repair
            summary = client.get(url + "/run-summary.json").json()
            assert summary["metrics"] == run["metrics"]
            assert summary["report_assurance"] == "citation_integrity_only"
            assert run["metrics"]["model_calls"] == 2
            assert run["metrics"]["model_budget"] == {"limit": 3, "reserved": 3, "remaining": 0}
            download = client.get(url + "/report.zip")
            assert download.status_code == 200
            with ZipFile(BytesIO(download.content)) as archive:
                assert json.loads(archive.read("run-summary.json")) == summary
                assert archive.read("report.md").decode("utf-8").startswith(run["report"])
            verify_completed(directory)

            receipt_file = directory / "final-body-check.json"
            receipt["publication"] = "unexpected"
            receipt_file.write_text(json.dumps(receipt), encoding="utf-8")
            assert client.get(url + "/report.zip").status_code == 409
            assert client.get(url + "/run-summary.json").json()["citation_check"] is None
        return

    if scenario == "resume":
        save_report = Ledger.save_report
        interrupted = False

        def interrupted_save(self, report):
            nonlocal interrupted
            if unknown not in report and not interrupted:
                interrupted = True
                raise KeyboardInterrupt
            return save_report(self, report)

        monkeypatch.setattr(Ledger, "save_report", interrupted_save)

    limit = "2" if scenario == "no_budget" else "3"
    args = ["Does it support logs?", "--document", str(source_file), "--local-only",
            "--output", str(output), "--max-model-calls", limit]
    if scenario != "uncapped_fenced":
        args.extend(["--final-body-limit", "200"])
    if scenario != "default":
        args.append("--repair-unknown-citations")
    code = cli.main(args)
    run, = output.iterdir()
    if scenario in {"resume", "interrupted_request", "interrupted_verification"}:
        assert code == 130
        assert not (run / "report.md").exists()
        code = cli.main(["--resume", run.name, "--output", str(output)])

    if scenario in {"valid", "resume"}:
        assert code == 0 and len(requests) == len(judgments) == 1
        report = (run / "report.md").read_text(encoding="utf-8")
        assert report.startswith("Audit logs are supported.[E")
        assert unknown not in report
        verify_completed(run)
        if scenario == "valid":
            candidate = run / "citation-repair-candidate.md"
            original = candidate.read_bytes()
            candidate.write_text("Changed.", encoding="utf-8")
            with pytest.raises(RecoveryError, match="archived input or replacements"):
                verify_completed(run)
            candidate.write_bytes(original)
            with closing(sqlite3.connect(run / "application.sqlite3")) as connection, connection:
                connection.execute("DELETE FROM model_call_reservations WHERE call_id=?",
                                   (citation_repair.VERIFY_ID,))
            with pytest.raises(RecoveryError, match="completed model reservations"):
                verify_completed(run)
    elif scenario in {"unrelated_evidence", "missing_judgment", "interrupted_verification", "no_budget", "uncapped_fenced"}:
        assert code == 3 and not (run / "report.md").exists()
        assert json.loads((run / "run.json").read_text(encoding="utf-8"))["status"] == "needs_review"
        if scenario == "no_budget":
            assert not requests and not judgments
        else:
            assert len(requests) == 1
            assert len(judgments) == (0 if scenario == "uncapped_fenced" else 1)
            candidate = (run / "citation-repair-candidate.md").read_text(encoding="utf-8")
            assert candidate.startswith("Audit logs are supported.") and unknown not in candidate
            if scenario == "unrelated_evidence":
                assert judgments[0]["evidence"][0]["snippet"] == "The library exports CSV."
    else:
        assert code == 1 and not (run / "report.md").exists()
        assert unknown in (run / "draft.md").read_text(encoding="utf-8")
        assert len(requests) == (1 if scenario in {"invalid_mapping", "interrupted_request"} else 0)
