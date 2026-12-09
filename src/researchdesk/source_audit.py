"""Read-only citation provenance from durable tool results, never semantic approval."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from .verification import CITATION, digest, evidence_context


ORIGIN_LABELS = {
    "local_document": "本地资料",
    "search_snippet": "搜索结果片段",
    "extracted_body": "网页正文抽取快照",
    "both": "搜索和正文抽取均返回同一快照",
    "unknown": "来源类型未确认",
}


def match_source_receipts(sources, receipts):
    origins = {}
    for tool, raw in receipts:
        if tool not in {"search_sources", "read_source"}:
            continue
        result = json.loads(raw)
        if not isinstance(result, dict) or "error" in result:
            continue
        rows = result.get("sources", []) if tool == "search_sources" else [result]
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            sid = row.get("id")
            source = sources.get(sid) if isinstance(sid, str) else None
            # Metadata-only / preview receipts cannot prove a complete body match.
            if source is None or not isinstance(row.get("content"), str):
                continue
            expected = digest(source["location"] + "\0" + source["content"])
            if (sid != "S" + expected[:16] or source.get("sha256") != expected
                    or row.get("location") != source["location"] or row["content"] != source["content"]):
                continue
            origins.setdefault(sid, set()).add(tool)
    return origins


def observed_origin(tools):
    if len(tools) == 2:
        return "both"
    if "read_source" in tools:
        return "extracted_body"
    if "search_sources" in tools:
        return "search_snippet"
    return "unknown"


def citation_origins(directory, citations, evidence, sources):
    """Label audited origins for an already loaded report and its exact snapshots."""
    valid_sources = {}
    labels = dict.fromkeys(citations, "unknown")
    for eid in labels:
        if evidence_context(eid, evidence, sources)["integrity"] != "valid":
            continue
        source = sources[evidence[eid]["source_id"]]
        if source["kind"] == "local":
            labels[eid] = "local_document"
        elif source["kind"] == "web":
            valid_sources[eid] = source
    origins = source_origins(directory, {s["id"]: s for s in valid_sources.values()})
    for eid, source in valid_sources.items():
        labels[eid] = origins[source["id"]]
    return labels


def source_origins(directory, sources):
    labels = {sid: "local_document" if source["kind"] == "local" else "unknown"
              for sid, source in sources.items()}
    web_sources = {sid: source for sid, source in sources.items() if source["kind"] == "web"}
    if not web_sources:
        return labels
    database = (directory / "application.sqlite3").resolve()
    try:
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as conn:
            if conn.execute("PRAGMA user_version").fetchone()[0] != 1:
                return labels
            receipts = list(conn.execute(
                "SELECT tool,result FROM dispatches WHERE result IS NOT NULL "
                "AND tool IN ('search_sources','read_source')"
            ))
        origins = match_source_receipts(web_sources, receipts)
    except (KeyError, TypeError, ValueError, OSError, sqlite3.Error):
        return labels
    for sid, tools in origins.items():
        labels[sid] = observed_origin(tools)
    return labels


def audit(directory):
    directory = Path(directory).resolve()
    draft = directory / "draft.md"
    body = (draft if draft.is_file() else directory / "report.md").read_text(encoding="utf-8")
    body = body.split("\n## Evidence Ledger\n", 1)[0]
    # A single transaction binds the records and dispatch receipts to one snapshot.
    with closing(sqlite3.connect((directory / "application.sqlite3").as_uri() + "?mode=ro", uri=True)) as conn:
        conn.execute("BEGIN")
        if conn.execute("PRAGMA user_version").fetchone()[0] != 1:
            raise ValueError("Unsupported recovery database version")
        sources = {row["id"]: row for (raw,) in conn.execute("SELECT payload FROM records WHERE kind='sources'")
                   for row in [json.loads(raw)]}
        evidence = {row["id"]: row for (raw,) in conn.execute("SELECT payload FROM records WHERE kind='evidence'")
                    for row in [json.loads(raw)]}
        receipts = list(conn.execute("SELECT tool,result FROM dispatches WHERE result IS NOT NULL"))
    origins = match_source_receipts(sources, receipts)
    rows = []
    for eid in sorted(set(CITATION.findall(body))):
        context = evidence_context(eid, evidence, sources)
        sid = evidence.get(eid, {}).get("source_id")
        tools = sorted(origins.get(sid, set())) if context["integrity"] == "valid" else []
        origin = observed_origin(tools)
        rows.append(dict(evidence_id=eid, source_id=sid, integrity=context["integrity"],
                         location=context.get("location"), observed_origin=origin, matching_tools=tools))
    return dict(version="citation-provenance-v1", body_sha256=digest(body), citations=rows,
        scope="saved snapshot matched to durable tool result; not chapter, authority or semantic verification",
        preview_receipts="not classified without full snapshot content", semantic_assessment="not_performed",
        report_consistency="body is outside database transaction; audit only stopped runs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.suffix != ".json" or args.output.exists():
        parser.error("Output must be a new .json file; existing artifacts cannot be overwritten")
    result = audit(args.directory)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
    print(f"Citation provenance: {args.output}")


if __name__ == "__main__":
    main()
