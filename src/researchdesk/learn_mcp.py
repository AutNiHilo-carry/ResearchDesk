"""One bounded Streamable HTTP integration for public Microsoft Learn search."""
import json
import time
from urllib.parse import urlsplit

import httpx

from .policy import ToolFailure

ENDPOINT = 'https://learn.microsoft.com/api/mcp'
TOOL = 'microsoft_docs_search'
PROTOCOL = '2025-03-26'
MAX_RESPONSE_BYTES = 512_000


def rpc(client, executor, message, *, session=None, protocol=PROTOCOL):
    headers = {'Accept': 'application/json, text/event-stream', 'MCP-Protocol-Version': protocol}
    if session:
        headers['Mcp-Session-Id'] = session
    timeout = executor.provider_timeout()
    deadline = time.monotonic() + timeout
    try:
        with client.stream('POST', ENDPOINT, headers=headers, json=message, timeout=timeout) as response:
            response.raise_for_status()
            chunks = bytearray()
            for chunk in response.iter_bytes():
                if time.monotonic() > deadline:
                    raise ToolFailure('timeout', 'MCP response timed out.', retryable=True)
                chunks.extend(chunk)
                if len(chunks) > MAX_RESPONSE_BYTES:
                    raise ToolFailure('invalid_result', 'MCP response exceeds the size limit.')
            if 'id' not in message:
                return {}, response.headers
            content_type = response.headers.get('content-type', '')
            if 'application/json' in content_type:
                values = [json.loads(chunks)]
            elif 'text/event-stream' in content_type:
                events = chunks.decode('utf-8').replace('\r\n', '\n').split('\n\n')
                values = [json.loads('\n'.join(line[5:].lstrip() for line in event.splitlines()
                           if line.startswith('data:'))) for event in events
                          if any(line.startswith('data:') for line in event.splitlines())]
            else:
                raise ValueError('unexpected content type')
            result, = [value['result'] for value in values if isinstance(value, dict)
                and value.get('jsonrpc') == '2.0' and value.get('id') == message['id'] and 'result' in value]
            if not isinstance(result, dict):
                raise ValueError('invalid envelope')
            return result, response.headers
    except httpx.TimeoutException:
        raise ToolFailure('timeout', 'MCP request timed out.', retryable=True) from None
    except httpx.TransportError:
        raise ToolFailure('network_error', 'MCP connection failed.', retryable=True) from None
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        raise ToolFailure(f'http_{status}', 'MCP returned an HTTP error.',
                          retryable=status in {429, 500, 502, 503, 504}) from None
    except (ValueError, TypeError, KeyError):
        raise ToolFailure('invalid_result', 'MCP response did not match the expected protocol.') from None


def discover(client, executor):
    init, headers = rpc(client, executor, dict(jsonrpc='2.0', id=1, method='initialize',
        params=dict(protocolVersion=PROTOCOL, capabilities={},
                    clientInfo=dict(name='ResearchDesk', version='0.1.0'))))
    protocol = init.get('protocolVersion')
    if protocol not in {PROTOCOL, '2025-06-18', '2025-11-25'}:
        raise ToolFailure('invalid_result', 'Unsupported MCP protocol version.')
    session = headers.get('mcp-session-id')
    rpc(client, executor, dict(jsonrpc='2.0', method='notifications/initialized'),
        session=session, protocol=protocol)
    response, _ = rpc(client, executor, dict(jsonrpc='2.0', id=2, method='tools/list'),
                      session=session, protocol=protocol)
    tools = response.get('tools')
    if not isinstance(tools, list):
        raise ToolFailure('invalid_result', 'MCP tool list is invalid.')
    expected = [tool.get('inputSchema') for tool in tools if isinstance(tool, dict) and tool.get('name') == TOOL]
    if len(expected) != 1 or not isinstance(expected[0], dict):
        raise ToolFailure('invalid_result', 'The allowed MCP search tool is unavailable.')
    schema = expected[0]
    properties = schema.get('properties')
    descriptor = properties.get('query') if isinstance(properties, dict) else None
    if (schema.get('type') != 'object' or not isinstance(descriptor, dict)
            or descriptor.get('type') not in ('string', ['string', 'null'], ['null', 'string'])
            or schema.get('required', []) not in ([], ['query'])):
        raise ToolFailure('invalid_result', 'The allowed MCP search schema changed.')
    executor.audit('mcp_discovered', tool='search_learn_mcp', protocol=protocol)
    return session, protocol


def search(query, executor):
    with httpx.Client(follow_redirects=False) as client:
        session, protocol = discover(client, executor)
        result, _ = rpc(client, executor, dict(jsonrpc='2.0', id=3, method='tools/call',
            params=dict(name=TOOL, arguments=dict(query=query))), session=session, protocol=protocol)
    try:
        if result.get('isError'):
            raise ValueError('server reported tool error')
        content, = result['content']
        if content['type'] != 'text':
            raise ValueError('non-text response')
        rows = json.loads(content['text'])['results']
        if not isinstance(rows, list) or not rows:
            raise ValueError('no usable results')
        sources = []
        for row in rows[:5]:
            title, url, body = (row[key] for key in ('title', 'contentUrl', 'content'))
            parsed = urlsplit(url)
            if not title.strip() or not body.strip() or parsed.scheme != 'https' or parsed.netloc != 'learn.microsoft.com':
                raise ValueError('unexpected source')
            sources.append((title[:500], url, body[:24000]))
        return sources
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ToolFailure('invalid_result', 'MCP search did not return validated Microsoft Learn snippets.') from None

