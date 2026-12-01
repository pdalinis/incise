"""Strict SSE capture for local provider diagnostics; preserve faults and partial text."""
import json


def read_sse(lines, on_line=None):
    result = {'sse_lines': [], 'content': '', 'tool_calls': [], 'finish_reasons': [],
              'usage': None, 'protocol_error': None, 'done': False}
    content = []
    try:
        for raw in lines:
            text = (raw.decode() if isinstance(raw, bytes) else raw).rstrip('\r\n')
            result['sse_lines'].append(text)
            if on_line: on_line(text)
            if text == 'data: [DONE]':
                result['done'] = True
                break
            if not text.startswith('data: '): continue
            try:
                event = json.loads(text[6:])
            except ValueError as failure:
                result['protocol_error'] = {'message': f'Invalid SSE JSON: {failure}'}
                break
            if event.get('error'):
                result['protocol_error'] = event['error']
                break
            if event.get('usage'): result['usage'] = event['usage']
            for choice in event.get('choices', []):
                if choice.get('finish_reason'): result['finish_reasons'].append(choice['finish_reason'])
                delta = choice.get('delta', {})
                if delta.get('content'): content.append(delta['content'])
                if delta.get('tool_calls'): result['tool_calls'].extend(delta['tool_calls'])
    except Exception as failure:
        result['protocol_error'] = {'message': f'{type(failure).__name__}: {failure}'}
    result['content'] = ''.join(content)
    if result['protocol_error'] is None and (not result['done'] or not result['finish_reasons']):
        result['protocol_error'] = {'message': 'SSE ended without a finish reason and [DONE] terminator'}
    return result
