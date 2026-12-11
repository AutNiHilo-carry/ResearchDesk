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

