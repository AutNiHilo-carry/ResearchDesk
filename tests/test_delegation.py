import json
from types import SimpleNamespace

from langchain_core.messages import ToolMessage
from langgraph.types import Command

from researchdesk.delegation import delegate, policy_spec
from researchdesk.ledger import Ledger
from researchdesk.model_budget import ModelCallBudget, subagent_task


def test_delegation_reuses_valid_results_and_preserves_unknown_tasks(tmp_path):
    ledger = Ledger(tmp_path / "run")
    try:
        ModelCallBudget(ledger.store, 8)
        policy = policy_spec("serial")
        calls = []
        def request(call_id):
            return SimpleNamespace(tool_call=dict(id=call_id, args=dict(
                subagent_type="researcher", description="Look up a source.")))
        def handler(req):
            calls.append(req.tool_call["id"])
            assert subagent_task.get() == req.tool_call["id"]
            return Command(update={"messages": [ToolMessage(
                content=json.dumps(dict(findings=["Fact"], evidence_ids=[],
                                        uncertainties=[], missing_information=[])),
                tool_call_id=req.tool_call["id"])]})
        args = (ledger, request("one"), handler, policy)
        assert json.loads(delegate(*args).content)["status"] == "completed"
        assert json.loads(delegate(*args).content)["status"] == "completed"
        with ledger.store.transaction() as conn:
            description_hash = ledger.store.records("delegation_task")[0]["assignment_sha256"]
            conn.execute("INSERT INTO records VALUES ('delegation_task','two',?)", (
                json.dumps(dict(status="started", assignment_sha256=description_hash)),))
        assert json.loads(delegate(ledger, request("two"), handler, policy).content)["status"] == "unknown"
        assert json.loads(delegate(ledger, request("three"), handler, policy).content)["status"] == "rejected"
        assert calls == ["one"]
    finally:
        ledger.store.close()

