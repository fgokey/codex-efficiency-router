"""Offline reference rules, NOT a live Codex dispatcher or model-quality benchmark."""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields
import hashlib
import re
from typing import Literal

# Offline fixture vocabulary only. Nothing here reads the host or is installed as a tool.
CONTROL_WORDS = {'continue': ('continue', '继续'), 'status': ('status', '状态'), 'stop': ('stop', '停止')}
ASSIGNMENT_EFFORTS = ('low', 'medium', 'high', 'xhigh', 'max', 'ultra')

def assignment_policy_sha256() -> str:
    """Version label for synthetic examples, never a runtime policy/identity receipt."""
    return hashlib.sha256(b'CER offline assignment example v1').hexdigest()


def assignment_pair_known(model: object, effort: object) -> bool:
    from package import EXPECTED
    models = {entry[1] for entry in EXPECTED.values()} | {'gpt-5.6-luna'}
    return (isinstance(model, str) and model in models
            and isinstance(effort, str) and effort in ASSIGNMENT_EFFORTS
            and not (model in ('gpt-6-luna', 'gpt-5.6-luna', 'gpt-5.6-terra') and effort == 'ultra'))


def assignment_astra_admitted(signals: dict) -> bool:
    prerequisites = ('spec_complete', 'authority_ready', 'environment_ready', 'observability_ready')
    return (all(signals.get(key, True) is True for key in prerequisites)
            and (signals.get('force_astra') is True or signals.get('cheap_check_available', False) is False)
            and signals.get('very_complex') is True
            and signals.get('reasoning_bound', True) is True
            and isinstance(signals.get('sol61_unsuitable_reason'), str)
            and bool(signals['sol61_unsuitable_reason'].strip()))


Lane = Literal["local", "luna", "terra", "sol", "astra"]
LANES = ("local", "luna", "terra", "sol", "astra")
Workload = Literal["general", "focused_code", "data_transform"]
WORKLOADS = ("general", "focused_code", "data_transform")
SameLaneReason = Literal["none", "context_recovery", "independent_review", "scope_isolation"]
SAME_LANE_REASONS = ("none", "context_recovery", "independent_review", "scope_isolation")


@dataclass(frozen=True)
class TaskSignals:
    mechanical: bool = False
    workload: Workload = "general"
    uncertainty: int = 1
    risk: int = 1
    coupling: int = 1
    verifiability: int = 2
    irreversibility: int = 0
    novelty: int = 0
    evidence_conflict: bool = False
    commitment_boundary: bool = False
    capability_failure: bool = False
    spec_complete: bool = True
    authority_ready: bool = True
    environment_ready: bool = True
    observability_ready: bool = True
    reasoning_bound: bool = True
    cheap_check_available: bool = False
    failed_attempts: int = 0
    prior_lane: Lane = "local"
    force_astra: bool = False  # Only an explicit user Astra request.
    very_complex: bool = False  # Parent judgment for this task unit.
    sol61_unsuitable_reason: str = ""
    no_subagents: bool = False

    def validate(self) -> None:
        scores = ("uncertainty", "risk", "coupling", "verifiability", "irreversibility", "novelty")
        for field in fields(self):
            value = getattr(self, field.name)
            if field.name in scores:
                if type(value) is not int or not 0 <= value <= 3:
                    raise ValueError(f"{field.name} must be an integer in [0, 3]")
            elif field.name == "failed_attempts":
                if type(value) is not int or value < 0:
                    raise ValueError("failed_attempts must be a nonnegative integer")
            elif field.name == "workload":
                if value not in WORKLOADS:
                    raise ValueError("unknown workload")
            elif field.name == "prior_lane":
                if value not in LANES:
                    raise ValueError("unknown prior_lane")
            elif field.name == "sol61_unsuitable_reason":
                if type(value) is not str:
                    raise ValueError("sol61_unsuitable_reason must be a string")
            elif type(value) is not bool:
                raise ValueError(f"{field.name} must be boolean")


def astra_admitted(s: TaskSignals) -> bool:
    """A parent judgment or explicit user pin still needs intact task prerequisites."""
    s.validate()
    return assignment_astra_admitted(asdict(s))


def choose_lane(s: TaskSignals) -> Lane:
    """Recommend capability independently from whether a host can dispatch it."""
    s.validate()
    if not (s.spec_complete and s.authority_ready and s.environment_ready and s.observability_ready):
        return "local"  # Repair a prerequisite; not permission to implement blindly.
    if s.force_astra:
        return "astra"  # An explicit user pin still respects task prerequisites.
    if s.cheap_check_available:
        return "local"  # The described check must be safe, bounded and discriminating.
    if astra_admitted(s):
        return "astra"
    if s.very_complex or s.sol61_unsuitable_reason.strip():
        return "sol"  # Incomplete parent judgment cannot downshift engineering work.
    if s.uncertainty >= 2 or s.coupling >= 2:
        return "sol"
    if s.risk >= 2 and (s.uncertainty >= 1 or s.verifiability <= 2):
        return "sol"
    if s.capability_failure and s.failed_attempts >= 1 and s.prior_lane in ("luna", "terra", "sol"):
        return "sol"
    if s.evidence_conflict or s.capability_failure:
        return "sol"
    if ((s.workload == "focused_code" or s.mechanical)
            and s.uncertainty <= 1 and s.risk <= 1 and s.coupling <= 1
            and s.verifiability >= 2 and s.irreversibility <= 1):
        return "luna"
    return "sol"


@dataclass(frozen=True)
class DispatchDecision:
    recommended_lane: Lane
    action: Literal["local", "delegate", "blocked", "prerequisite"]
    reason: str


def choose_dispatch(s: TaskSignals, *, current_lane: Lane, current_sufficient: bool,
                    available_lanes: tuple[str, ...] = (), host_supports_routing: bool = False,
                    benefit_clear: bool = False, no_escalation: bool = False,
                    same_lane_reason: SameLaneReason = "none") -> DispatchDecision:
    """Offline admission gate; caller-supplied evidence is not model telemetry.

    A same-lane route needs a concrete contextual purpose AND a net benefit.
    Neither a purpose label nor a fresh agent makes an incapable model sufficient.
    Re-scope the task before treating cheaper execution as safe after insufficiency.
    """
    if current_lane not in LANES or any(lane not in LANES[1:] for lane in available_lanes):
        raise ValueError("unknown execution lane")
    if any(type(v) is not bool for v in (current_sufficient, host_supports_routing, benefit_clear, no_escalation)):
        raise ValueError("execution flags must be boolean")
    if same_lane_reason not in SAME_LANE_REASONS:
        raise ValueError("unknown same_lane_reason")
    lane = choose_lane(s)

    def result(action: Literal["local", "delegate", "blocked", "prerequisite"], reason: str) -> DispatchDecision:
        return DispatchDecision(lane, action, reason)
    if lane == "local":
        return result("prerequisite", "repair prerequisites or run the safe discriminating check")
    forbidden = s.no_subagents or (no_escalation and LANES.index(lane) > LANES.index(current_lane))
    if forbidden:
        return result("local" if current_sufficient else "blocked", "user routing constraint; quality floor retained")
    if lane == "astra" and not astra_admitted(s):
        return result("blocked", "Astra requires current parent very-complex and Sol61-unsuitable reasons")
    if current_lane == lane:
        if same_lane_reason == "none" or not benefit_clear:
            return result("local" if current_sufficient else "blocked",
                          "same-lane delegation requires a concrete contextual reason and net benefit")
    elif not current_sufficient and LANES.index(lane) < LANES.index(current_lane):
        return result("blocked", "insufficient current capability cannot be repaired by a cheaper lane; re-scope first")
    if current_sufficient and not s.force_astra and not benefit_clear:
        return result("local", "delegation benefit not established")
    if host_supports_routing and lane in available_lanes:
        return result("delegate", "required capability or justified route benefit")
    if current_sufficient and not s.force_astra:
        return result("local", "route unavailable; sufficient current agent retained")
    return result("blocked", "no verified sufficient route; do not silently downgrade")


def assignment_boundary(*, recipient_id, model, effort, unit_id, purpose,
                        scope=None, message=None, signals=None, prior=None, policy_sha256=None) -> dict:
    """Synthetic evidence check only; never a live dispatch or permission gate."""
    result = {'status': 'UNKNOWN', 'effective_purpose': purpose}
    if not all(isinstance(value, str) and value for value in (recipient_id, model, effort, unit_id)):
        return result
    if not assignment_pair_known(model, effort):
        return result
    controls = CONTROL_WORDS
    if purpose not in ('new_unit', *controls):
        return result
    if purpose in controls and message in controls[purpose]:
        if not isinstance(scope, str) or not scope or not isinstance(prior, dict):
            return result
        expected = {'recipient_id': recipient_id, 'unit_id': unit_id, 'model': model, 'effort': effort,
                    'scope_sha256': hashlib.sha256(scope.encode('utf-8')).hexdigest(),
                    'policy_sha256': policy_sha256 or assignment_policy_sha256()}
        if not all(isinstance(prior.get(key), str) and prior[key] for key in expected):
            return result
        fingerprint = prior.get('message_sha256')
        if not isinstance(fingerprint, str) or re.fullmatch('[0-9a-f]{64}', fingerprint) is None:
            return result
        result['status'] = 'VERIFIED' if all(prior[key] == value for key, value in expected.items()) else 'MISMATCH'
        return result
    result['effective_purpose'] = 'new_unit'
    if not isinstance(signals, dict):
        return result
    if model == 'gpt-6-astra' and not assignment_astra_admitted(dict(signals, force_astra=False)):
        result['status'] = 'MISMATCH'
        return result
    result['status'] = 'READY'  # Configuration/effort still requires checking by the consumer.
    return result
