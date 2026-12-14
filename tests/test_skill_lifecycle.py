import json

from researchdesk.skill_lifecycle import rollback
from researchdesk.skills_policy import NAMES, freeze
from researchdesk.verification import digest


def test_rollback_changes_new_snapshots_but_not_an_existing_run(tmp_path, monkeypatch):
    registry = tmp_path / "registry"
    registry.mkdir()
    name = NAMES[1]
    record = dict(active="candidate", active_sha256=digest("candidate"),
                  previous="original", previous_sha256=digest("original"))
    (registry / f"{name}.json").write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setenv("RESEARCHDESK_SKILL_REGISTRY", str(registry))
    old_run = tmp_path / "before-rollback"
    old_run.mkdir()
    before = freeze(old_run, "on-demand", "Explain the mechanism.")
    rollback(registry, name)
    new_run = tmp_path / "after-rollback"
    new_run.mkdir()
    after = freeze(new_run, "on-demand", "Explain the mechanism.")
    assert before["hashes"][name] == digest("candidate")
    assert after["hashes"][name] == digest("original")
    assert (old_run / "skills" / name / "SKILL.md").read_text() == "candidate"



def test_agent_can_read_only_the_selected_skill(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from langchain_core.messages import ToolMessage
    from researchdesk import agent
    from researchdesk.ledger import Ledger

    captured = {}

    def capture(**kwargs):
        captured.update(kwargs)

    monkeypatch.delenv("RESEARCHDESK_SKILL_REGISTRY", raising=False)
    monkeypatch.setattr(agent, "ChatDeepSeek", lambda **kwargs: SimpleNamespace(callbacks=[]))
    monkeypatch.setattr(agent, "create_deep_agent", capture)
    ledger = Ledger(tmp_path / "run")
    try:
        selected = "mechanism-research"
        spec = freeze(ledger.directory, "on-demand", "Explain the mechanism.")
        (ledger.directory / "run.json").write_text(json.dumps({"skills_policy": spec}))
        agent.build_agent(ledger, allowed_tools=["read_source", "record_evidence"])
        model, tool = captured["middleware"]
        model_request = SimpleNamespace(
            tools=[SimpleNamespace(name=name) for name in ("read_file", "write_file")],
            override=lambda **kwargs: kwargs,
        )
        visible = model.wrap_model_call(model_request, lambda request: request)["tools"]
        assert [entry.name for entry in visible] == ["read_file"]

        def read(path):
            request = SimpleNamespace(tool_call=dict(name="read_file", id="call", args={"file_path": path}))
            return tool.wrap_tool_call(request, lambda _: ToolMessage(content="Skill content", tool_call_id="call"))

        assert read(f"/{selected}/SKILL.md").content == "Skill content"
        for path in ("/technology-comparison/SKILL.md", f"/{selected}/../SKILL.md", "/.env"):
            assert json.loads(read(path).content)["error_code"] == "permission_denied"
        with ledger.store.transaction() as db:
            events = [json.loads(raw) for raw, in db.execute("SELECT payload FROM events")]
        events = [row for row in events if row["event"] == "skill_file_read"]
        assert [row["skill"] for row in events] == [selected]
    finally:
        ledger.store.close()
