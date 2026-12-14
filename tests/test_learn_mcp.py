import json

import pytest
from researchdesk.ledger import Ledger
from researchdesk.policy import ToolLimits
from researchdesk.tools import ResearchTools


def test_mcp_uses_budget_and_replays_saved_receipt(tmp_path, monkeypatch):
    calls = []
    def upstream(query, executor):
        calls.append(query)
        for _ in range(4):
            executor.provider_timeout()
        return [('Microsoft', 'https://learn.microsoft.com/example', 'A' * 1000)]
    monkeypatch.setattr('researchdesk.learn_mcp.search', upstream)
    ledger = Ledger(tmp_path / 'run')
    try:
        (ledger.directory / 'run.json').write_text(json.dumps(
            dict(mcp_policy=dict(version='learn-search-v1'))))
        tools = ResearchTools(ledger, '', ToolLimits(max_provider_requests=4, max_retries=0),
                              allowed_tools=['search_learn_mcp', 'record_evidence'])
        tool = 'search_learn_mcp'
        args = {'query': 'Azure Storage'}
        found = tools.executor.execute(tool, args, operation_id='first')
        assert len(found['sources'][0]['preview']) == 600
        assert len(next(iter(ledger.sources.values()))['content']) == 1000
        assert tools.executor.execute(tool, args, operation_id='first') == found
        failure = tools.executor.execute(tool, {'query': 'other'}, operation_id='other')
        assert failure['error_code'] == 'request_budget_exceeded'
        assert tools.executor.provider_requests == 4
        assert tools.executor.execute('read_source', {'source_id': found['sources'][0]['id']})[
            'error_code'] == 'permission_denied'
        assert calls == ['Azure Storage', 'other']
    finally:
        ledger.store.close()


def test_invalid_mcp_source_is_rejected_before_ledger_write(tmp_path, monkeypatch):
    from researchdesk.learn_mcp import search
    from researchdesk.policy import ToolFailure
    monkeypatch.setattr('researchdesk.learn_mcp.discover', lambda *_: (None, '2025-03-26'))
    bad = dict(title='Unexpected', content='text', contentUrl='https://example.org/page')
    monkeypatch.setattr('researchdesk.learn_mcp.rpc', lambda *a, **k: (
        dict(content=[dict(type='text', text=json.dumps(dict(results=[bad])))]), {}))
    with pytest.raises(ToolFailure, match='validated Microsoft Learn'):
        search('Azure Storage', None)



def test_mcp_v2_pages_saved_excerpt_after_provider_budget_is_spent(tmp_path, monkeypatch):
    from researchdesk.context_policy import PAGE_CHARS

    quote = 'The decisive condition appears after the first page.'
    body = 'A' * PAGE_CHARS + quote
    def upstream(query, executor):
        for _ in range(4):
            executor.provider_timeout()
        return [('Microsoft', 'https://learn.microsoft.com/example', body)]

    monkeypatch.setattr('researchdesk.learn_mcp.search', upstream)
    directory = tmp_path / 'run'
    limits = ToolLimits(max_provider_requests=4, max_retries=0)
    allowed = ['search_learn_mcp', 'read_source', 'record_evidence']
    ledger = Ledger(directory)
    try:
        (directory / 'run.json').write_text(json.dumps(dict(mcp_policy=dict(version='learn-search-v2'))))
        executor = ResearchTools(ledger, '', limits, allowed_tools=allowed).executor
        result = executor.execute('search_learn_mcp', {'query': 'Azure Storage'}, operation_id='search')
        source, = result['sources']
        assert source['preview_truncated'] and quote not in source['preview']
        assert result['source_text_kind'] == 'provider_search_excerpt_not_full_document'
        source_id = source['id']
        first = executor.execute('read_source', dict(source_id=source_id, start=0))
        assert quote not in first['content'] and first['next_start'] == PAGE_CHARS
    finally:
        ledger.store.close()

    ledger = Ledger(directory, resume=True)
    try:
        executor = ResearchTools(ledger, '', limits, allowed_tools=allowed).executor
        assert executor.execute('search_learn_mcp', {'query': 'Azure Storage'}, operation_id='search') == result
        page = executor.execute('read_source', dict(source_id=source_id, start=first['next_start']))
        assert page['content'] == quote and page['next_start'] is None
        assert page['sha256'] == first['sha256']
        assert page['source_text_kind'] == result['source_text_kind']
        saved = executor.execute('record_evidence', dict(claim='Condition', source_id=source_id, snippet=quote))
        assert saved['snippet'] == quote
        assert executor.provider_requests == 4
    finally:
        ledger.store.close()
