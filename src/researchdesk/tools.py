"""Research tools behind the application-side Tool Policy layer."""
import json
from .context_policy import PAGE_CHARS, verify_durable_context
from urllib.parse import urlsplit
import httpx
from langchain_core.tools import tool
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from .policy import ToolExecutor, ToolFailure, ToolSpec
from .search_context import bind_policy,render_search_sources
from .draft_inspection import bind_policy as bind_inspection, inspect as inspect_draft


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    @field_validator("*", mode="after")
    @classmethod
    def nonblank(cls, value):
        if isinstance(value, str) and not value.strip():
            raise ValueError("Blank argument")
        return value


class SearchArgs(Arguments):
    query: str = Field(min_length=1, max_length=1000)


class ReadArgs(Arguments):
    source_id: str = Field(pattern=r"^S[0-9a-f]{16}$")


class PageArgs(ReadArgs):
    start: int = Field(default=0, ge=0)


class EvidenceArgs(ReadArgs):
    claim: str = Field(min_length=1, max_length=4000)
    snippet: str = Field(min_length=1, max_length=24000)


class DraftArgs(Arguments):
    report: str = Field(min_length=1,max_length=12000)


class SearchHit(BaseModel):
    model_config = ConfigDict(strict=True)
    title: str = ""
    url: str
    content: str = Field(min_length=1)

    @field_validator("url")
    @classmethod
    def web_url(cls, value):
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Not an HTTP URL")
        return value

    @field_validator("content")
    @classmethod
    def text_content(cls, value):
        if not value.strip():
            raise ValueError("Empty content")
        return value


class SearchResponse(BaseModel):
    model_config = ConfigDict(strict=True)
    results: list[SearchHit] = Field(min_length=1, max_length=5)


class ExtractHit(BaseModel):
    model_config = ConfigDict(strict=True)
    url: str
    raw_content: str = Field(min_length=1)


class ExtractResponse(BaseModel):
    model_config = ConfigDict(strict=True)
    results: list[ExtractHit] = Field(min_length=1, max_length=1)


class ResearchTools:
    def __init__(self, ledger, api_key, limits=None, allowed_tools=None, **executor_options):
        self.ledger, self.api_key = ledger, api_key
        self.search_context_policy = bind_policy(ledger)
        self.inspection_policy = bind_inspection(ledger)
        manifest_path = ledger.directory / "run.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        mcp_policy = manifest.get("mcp_policy")
        self.learn_mcp_pages = mcp_policy == {"version": "learn-search-v2"}
        self.learn_mcp = self.learn_mcp_pages or mcp_policy == {"version": "learn-search-v1"}
        with ledger.store.transaction() as connection:
            setting = connection.execute("SELECT payload FROM records WHERE kind='mcp_policy' AND id='singleton'").fetchone()
            if (setting is not None and (not self.learn_mcp or json.loads(setting[0]) != manifest["mcp_policy"])
                    or setting is None and "mcp_policy" in manifest and not self.learn_mcp):
                raise ToolFailure("invalid_result", "MCP policy differs from its saved version.")
            if self.learn_mcp and setting is None:
                from .storage import RecoveryError
                if any(json.loads(row[0]).get("event") == "model_started"
                       for row in connection.execute("SELECT payload FROM events")):
                    raise RecoveryError("Cannot enable MCP after model execution.")
                connection.execute("INSERT INTO records VALUES ('mcp_policy','singleton',?)",
                                   (json.dumps(manifest["mcp_policy"]),))
            self.enhanced_context = verify_durable_context(connection, manifest.get("context_policy"))
        self.paged_read = self.enhanced_context or self.learn_mcp_pages
        specs = {
            "search_sources": ToolSpec(SearchArgs, self.search, read_only=True, cacheable=True),
            "read_source": ToolSpec(PageArgs if self.paged_read else ReadArgs,
                                    self.read_page if self.paged_read else self.read,
                                    read_only=True, cacheable=True),
            "record_evidence": ToolSpec(EvidenceArgs, self.record, read_only=False),
        }
        if self.inspection_policy is not None:
            specs['inspect_report']=ToolSpec(DraftArgs,self.inspect_report,read_only=True,cacheable=False)
        if self.learn_mcp:
            specs["search_learn_mcp"] = ToolSpec(SearchArgs, self.search_learn, read_only=True, cacheable=True)
        self.executor = ToolExecutor(ledger.directory,specs, limits, allowed_tools, store=ledger.store, **executor_options)

    def inspect_report(self,report):
        spec=bind_inspection(self.ledger)
        try:
            result = inspect_draft(report,self.ledger.evidence,self.ledger.sources,spec['max_chars'])
        except ValueError:
            raise ToolFailure('invalid_draft','Draft format or feedback size is invalid; no semantic judgment was made.') from None
        from .final_body_gate import manifest_policy
        if 'overflow_policy' in (manifest_policy(self.ledger.directory) or {}):
            result['checked_draft'] = report
            if len(json.dumps(result, ensure_ascii=False)) > 60000:
                raise ToolFailure('invalid_draft', 'Draft feedback and exact body exceed the size limit.')
        return result

    def request(self, endpoint, payload):
        if not self.api_key:
            raise ToolFailure("missing_credentials", "Tavily credentials are not configured.")
        timeout = self.executor.provider_timeout()
        try:
            with httpx.Client(timeout=httpx.Timeout(timeout, connect=min(5, timeout))) as client:
                response = client.post("https://api.tavily.com/" + endpoint,
                    headers={"Authorization": "Bearer " + self.api_key}, json=payload)
                response.raise_for_status()
                return response.json()
        except httpx.TimeoutException:
            raise ToolFailure("timeout", "Provider request timed out.", retryable=True) from None
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            raise ToolFailure("http_" + str(status), "Provider returned HTTP " + str(status) + ".",
                              retryable=status in {408, 429, 500, 502, 503, 504}) from None
        except httpx.TransportError:
            raise ToolFailure("network_error", "Provider connection failed.", retryable=True) from None
        except ValueError:
            raise ToolFailure("invalid_result", "Provider did not return valid JSON.") from None

    def search(self, query):
        data = self.request("search", {"query": query, "max_results": 5,
                                      "search_depth": "basic", "include_answer": False})
        try:
            rows = SearchResponse.model_validate(data).results
        except ValidationError:
            raise ToolFailure("invalid_result", "Search returned no usable or valid results.") from None
        # Validation of ALL rows precedes ledger mutation.
        sources = [self.ledger.add_source(row.title, row.url, row.content[:12000]) for row in rows]
        return render_search_sources(sources,self.search_context_policy)

    def read(self, source_id):
        source = self.ledger.sources.get(source_id)
        if source is None:
            raise ToolFailure("unknown_source", "Unknown source ID; search first.")
        if source["kind"] == "local":
            return source
        if source["kind"] == "learn_mcp":
            raise ToolFailure("permission_denied", "Use the Learn search preview as the saved MCP excerpt.")
        data = self.request("extract", {"urls": [source["location"]]})
        try:
            row = ExtractResponse.model_validate(data).results[0]
        except ValidationError:
            raise ToolFailure("invalid_result", "No valid extract; saved search snippet remains usable.") from None
        if row.url != source["location"] or not row.raw_content.strip():
            raise ToolFailure("invalid_result", "Extract URL or content does not match the requested source.")
        return self.ledger.add_source(source["title"], source["location"], row.raw_content[:24000])

    def search_learn(self, query):
        from .learn_mcp import search
        sources = [self.ledger.add_source(title, url, body, kind="learn_mcp")
                   for title, url, body in search(query, self.executor)]
        from .search_context import policy_spec
        result = render_search_sources(sources, policy_spec("preview"))
        if self.learn_mcp_pages:
            result.update(source_text_kind="provider_search_excerpt_not_full_document",
                          body_read_action="read_source_pages_saved_excerpt_without_provider_requests")
        return result

    def read_page(self, source_id, start=0):
        source = self.ledger.sources.get(source_id)
        if source is None or (source["kind"] != "local" and
                              not (self.learn_mcp_pages and source["kind"] == "learn_mcp")):
            raise ToolFailure("unknown_source", "Use a source ID with a saved excerpt or imported document.")
        body = source["content"]
        if start >= len(body):
            raise ToolFailure("invalid_offset", "Start must be within the saved source.")
        end = min(start + PAGE_CHARS, len(body))
        # Keep a nearby line boundary when it does not result in a tiny page.
        if end < len(body):
            boundary = body.rfind("\n", start + PAGE_CHARS // 2, end)
            if boundary != -1:
                end = boundary + 1
        result = dict(id=source_id, sha256=source["sha256"], title=source["title"], start=start,
                      end=end, total_chars=len(body), next_start=end if end < len(body) else None,
                      content=body[start:end])
        if source["kind"] == "learn_mcp":
            result["source_text_kind"] = "provider_search_excerpt_not_full_document"
        return result

    def record(self, claim, source_id, snippet):
        try:
            return self.ledger.add_evidence(claim, source_id, snippet)
        except ValueError:
            raise ToolFailure("invalid_evidence", "Use a known source and a nonempty exact quote.") from None


def build_tools(ledger, api_key, *, runtime=None):
    runtime = runtime or ResearchTools(ledger, api_key)

    @tool
    def search_sources(query: str) -> dict:
        """Search web sources. Identical successful requests reuse this run's saved snapshots."""
        return runtime.executor.execute("search_sources", {"query": query})

    @tool
    def read_source(source_id: str) -> dict:
        """Read a known source. Return a fuller web snapshot or an explicitly imported document."""
        return runtime.executor.execute("read_source", {"source_id": source_id})

    @tool
    def record_evidence(claim: str, source_id: str, snippet: str) -> dict:
        """Save a claim with an exact quote. Copy the returned full evidence id for report citations."""
        return runtime.executor.execute("record_evidence", {
            "claim": claim, "source_id": source_id, "snippet": snippet})

    @tool
    def inspect_report(report: str) -> dict:
        """Inspect complete draft length and show cited quotes. Never proves support or saves a report."""
        return runtime.executor.execute('inspect_report',{'report':report})

    @tool("read_source")
    def read_source_page(source_id: str, start: int = 0) -> dict:
        """Read a bounded fragment by source ID and zero-based character offset."""
        return runtime.executor.execute("read_source", {"source_id": source_id, "start": start})

    @tool
    def search_learn_mcp(query: str) -> dict:
        """Search public Microsoft Learn docs. The result gives previews and source IDs."""
        return runtime.executor.execute("search_learn_mcp", {"query": query})

    reader = read_source_page if runtime.paged_read else read_source
    mcp_tools = [search_learn_mcp] if runtime.learn_mcp else []
    return [search_sources, reader, record_evidence]+mcp_tools+([inspect_report] if runtime.inspection_policy is not None else [])

