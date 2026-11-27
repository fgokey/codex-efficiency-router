"""Optional official-host PreToolUse checks for exposed native spawn pins only.

Missing/opaque parameters pass through. Empty output grants no permission and
cannot attest user authorization, live child identity or workflow compliance.
"""
from __future__ import annotations
import json
import re
import sys

VERSION = '0.8.5'
EFFORTS = frozenset(('low', 'medium', 'high', 'xhigh', 'max', 'ultra'))
RETIRED_MODELS = frozenset(('gpt-6-sol', 'gpt-5.6-sol'))
DISPATCH_TOOLS = frozenset(('spawn_agent',))
DISPATCH_ALIASES = {name: 'spawn_agent' for name in (
    'spawn_agent', 'collaboration.spawn_agent', 'collaborationspawn_agent',
    'functions.spawn_agent', 'Agent', 'collaboration.Agent', 'functions.Agent')}
DISPATCH_MATCHER = '^(?:' + '|'.join(re.escape(name) for name in sorted(DISPATCH_ALIASES)) + ')$'


def deny(reason: str) -> dict:
    return {'hookSpecificOutput': {'hookEventName': 'PreToolUse',
            'permissionDecision': 'deny', 'permissionDecisionReason': 'CER spawn pins: ' + reason}}


def validate_spawn(data: object) -> None:
    if not isinstance(data, dict):
        return  # The host did not expose a mechanical parameter schema.
    model, effort, role = (data.get(key) for key in ('model', 'reasoning_effort', 'agent_type'))
    if role not in (None, '', 'default'):
        return  # A named role overlay wins; its actual configuration is unobserved.
    # These checks concern visible request fields, never the final child identity.
    if isinstance(model, str) and model in RETIRED_MODELS:
        raise ValueError('retired Sol model request; select the current Sol model')
    if effort is not None and effort != 'inherit' and (not isinstance(effort, str) or effort not in EFFORTS):
        raise ValueError('invalid explicit reasoning_effort request')
    if model in ('gpt-6-luna', 'gpt-5.6-luna', 'gpt-5.6-terra') and effort == 'ultra':
        raise ValueError('unsupported explicit model/effort request')


def decide(event: object) -> dict:
    if not isinstance(event, dict) or event.get('hook_event_name') != 'PreToolUse':
        return {}
    name = event.get('tool_name')
    if not isinstance(name, str) or name not in DISPATCH_ALIASES:
        return {}  # Public chats, writes and followups retain official permissions.
    try:
        validate_spawn(event.get('tool_input'))
    except ValueError as exc:
        return deny(str(exc))
    return {}


def main() -> int:
    try:
        raw = sys.stdin.buffer.read(1024 * 1024 + 1)
        event = json.loads(raw) if len(raw) <= 1024 * 1024 else None
        output = decide(event)
    except (ValueError, TypeError, RecursionError):
        output = {}  # Unexposed input is outside this optional guard's coverage.
    if output:
        print(json.dumps(output, separators=(',', ':'), ensure_ascii=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
