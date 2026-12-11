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

