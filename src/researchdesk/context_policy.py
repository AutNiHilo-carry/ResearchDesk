"""Application source presentation policy; framework context primitives stay unchanged."""
import json
import sqlite3
from .storage import RecoveryError
from .verification import VerificationError, digest

POLICY_VERSION = "imported-sources-v1"
STRATEGIES = ("full", "catalog", "enhanced")
ENHANCED_VERSION = "imported-source-pages-v1"
PAGE_CHARS = 4000
ENHANCED_HINT = (
    "Imported source bodies remain in the evidence ledger. Use read_source(source_id, start) "
    "to read bounded ranges. Start is a zero-based character offset. Use next_start to continue. "
    "Only cite exact excerpts from the saved source. Read adjacent pages when a fact crosses a boundary."
)


def version_for(strategy):
    return ENHANCED_VERSION if strategy == "enhanced" else POLICY_VERSION


def prepare_input(question, documents, strategy="full"):
    if strategy not in STRATEGIES or (strategy != "full" and not documents):
        raise VerificationError("Catalog and enhanced context require imported sources.")
    entries = documents
    if strategy == "catalog":
        entries = [dict(id=row["id"], title=row["title"], kind=row["kind"], sha256=row["sha256"],
                        content_chars=len(row["content"]), read_via="read_source") for row in documents]
    if strategy == "enhanced":
        entries = [dict(id=row["id"], title=row["title"], kind=row["kind"], location=row["location"],
                        sha256=row["sha256"], content_chars=len(row["content"]),
                        page_chars=PAGE_CHARS, read_via="read_source") for row in documents]
    initial = {"messages": [{"role": "user", "content":
        (question or "") + "\nImported sources:\n" + json.dumps(entries, ensure_ascii=False)}]}
    encoded = json.dumps(initial, ensure_ascii=False)
    return initial, dict(strategy=strategy, policy_version=version_for(strategy), input_sha256=digest(encoded),
        initial_chars=len(encoded), source_count=len(documents), source_content_chars=sum(len(row["content"]) for row in documents))


def verify_saved_input(initial, policy):
    if policy is not None and (policy.get("policy_version") != version_for(policy.get("strategy"))
            or policy.get("strategy") not in STRATEGIES
            or policy.get("input_sha256") != digest(json.dumps(initial, ensure_ascii=False))):
        raise RecoveryError("Saved context policy or prepared input changed.")


def verify_durable_context(connection, spec, *, bind=False):
    row = connection.execute(
        "SELECT payload FROM records WHERE kind='imported_context_policy' AND id='singleton'"
    ).fetchone()
    enhanced = isinstance(spec, dict) and spec.get('strategy') == 'enhanced'
    if row is not None:
        if not enhanced or json.loads(row[0]) != spec:
            raise RecoveryError("Enhanced context differs from its durable binding.")
    elif enhanced:
        if not bind:
            raise RecoveryError("Enhanced context is missing its durable binding.")
        connection.execute("INSERT INTO records VALUES ('imported_context_policy','singleton',?)",
                           (json.dumps(spec, sort_keys=True),))
    return enhanced


def verify_completed_context(directory, spec):
    database = directory / "application.sqlite3"
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as connection:
        verify_durable_context(connection, spec)
    if isinstance(spec, dict) and spec.get("strategy") == "enhanced":
        initial = json.loads((directory / "input.json").read_text(encoding="utf-8"))
        verify_saved_input(initial, spec)
