"""Offline joint-selection contracts; these tests do not run Codex models."""
from dataclasses import replace
from itertools import product
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from effort_reference import (Configuration as C, Context, EffortEvidence, RoleBinding, PRESETS,
                              plan, recommend, check_observation, check_existing_assignment)
from policy_reference import TaskSignals as S
from profiles import Profile
from package import EXPECTED

ADAPTIVE = Profile('adaptive')
MECHANICAL = S(mechanical=True, uncertainty=0, risk=1, coupling=0, verifiability=3)
DATA_TRANSFORM = replace(MECHANICAL, workload='data_transform')
SOL = S(uncertainty=2, risk=1, coupling=1)
ASTRA = S(uncertainty=3, risk=3, coupling=2, very_complex=True,
          sol61_unsuitable_reason='Sol61 cannot resolve conflicting owner-lifetime guarantees across clients')


def context(**overrides):
    args = dict(current=C('sol', 'medium'), current_sufficient=False,
                host_supports_routing=True, host_can_set_effort=True,
                roles={r: RoleBinding(m, None) for r, m, _ in EXPECTED.values()},
                catalog={m: frozenset(('low', 'medium', 'high', 'xhigh', 'max'))
                         for _, m, _ in EXPECTED.values()},
                safe_boundary=True)
    args.update(overrides)
    return Context(**args)


class EffortPolicyTests(unittest.TestCase):
    def test_existing_assignment_preserves_checked_model_and_effort_pins(self):
        s=S()
        selection=plan(s,context(current=C('luna','high')),ADAPTIVE,
                       explicit_model='gpt-6.1-sol',explicit_effort='medium')
        self.assertEqual(check_existing_assignment(s,selection.requested,recipient_id='pinned-sol61',
            unit_id='unit-b',purpose='new_unit',selection=selection),'VERIFIED')
        self.assertEqual(check_existing_assignment(s,selection.requested,recipient_id='pinned-sol61',
            unit_id='unit-b',purpose='new_unit'),'UNKNOWN')
        pinned=S(force_astra=True)
        selection=plan(pinned,context(),ADAPTIVE,explicit_effort='medium')
        self.assertEqual(selection.action,'blocked')
        self.assertIsNone(selection.requested)
        self.assertEqual(check_existing_assignment(pinned,C('astra','medium'),recipient_id='pinned-astra',
            unit_id='unit-b',purpose='new_unit'),'MISMATCH')

    def test_luna_and_terra_ultra_cannot_pass_new_or_cached_offline_assignment(self):
        import hashlib
        from policy_reference import assignment_pair_known, assignment_policy_sha256
        for lane,model in (('luna','gpt-6-luna'),('luna','gpt-5.6-luna'),('terra','gpt-5.6-terra')):
            with self.subTest(model=model):
                self.assertFalse(assignment_pair_known(model,'ultra'))
                self.assertTrue(assignment_pair_known(model,'high'))
                prior={'recipient_id':'child','unit_id':'unit','model':model,'effort':'ultra',
                       'scope_sha256':hashlib.sha256(b'scope').hexdigest(),
                       'message_sha256':hashlib.sha256(b'work').hexdigest(),
                       'policy_sha256':assignment_policy_sha256()}
                for purpose,message in (('new_unit','work'),('continue','continue'),('status','status'),('stop','stop')):
                    result=check_existing_assignment(MECHANICAL,C(lane,'ultra',model),recipient_id='child',
                        unit_id='unit',purpose=purpose,scope='scope',message=message,prior_assignment=prior)
                    self.assertEqual(result,'UNKNOWN')

    def test_old_simple_selection_cannot_certify_new_hard_unit(self):
        for old in (S(),S(uncertainty=0,risk=1,coupling=1,verifiability=3)):
            with self.subTest(old=old):
                selection=plan(old,context(current=C('luna','high')),ADAPTIVE,
                               explicit_model='gpt-6.1-sol',explicit_effort='medium')
                harder=S(uncertainty=2,risk=3,coupling=2)
                self.assertEqual(check_existing_assignment(harder,selection.requested,recipient_id='pinned-sol61',
                    unit_id='new-hard-unit',purpose='new_unit',selection=selection),'MISMATCH')

    def test_old_hard_judgment_floor_survives_without_automatic_astra(self):
        for changes in ({'irreversibility':3},
                        {'commitment_boundary':True,'irreversibility':2},
                        {'novelty':3,'verifiability':1},
                        {'capability_failure':True,'failed_attempts':1,'prior_lane':'sol'}):
            with self.subTest(changes=changes):
                s=S(uncertainty=2,risk=1,coupling=0,**changes)
                self.assertEqual(recommend(s),C('sol','high'))
                self.assertEqual(plan(s,context(),ADAPTIVE,explicit_effort='medium').action,'blocked')
                self.assertEqual(plan(replace(s,force_astra=True),context(),ADAPTIVE,
                                      explicit_effort='medium').action,'blocked')

    def test_readonly_tasks_and_retained_astra_need_admission_for_new_unit(self):
        for signals in (S(),S(very_complex=True),
                        S(sol61_unsuitable_reason='conflicting owner lifetimes'),
                        S(very_complex=True,sol61_unsuitable_reason=' \t')):
            with self.subTest(signals=signals):
                c=context(current=C('astra','high'),current_sufficient=True,
                          keep_model=True,benefit_clear=True,same_config_reason='independent_review')
                d=plan(signals,c,ADAPTIVE)
                self.assertEqual(d.action,'local')
                self.assertIsNone(d.requested)
                self.assertEqual(plan(signals,replace(c,current_sufficient=False),ADAPTIVE).action,'blocked')
                d=plan(signals,context(diagnosis_only=True,failure_kind='unexplained'),ADAPTIVE)
                self.assertNotEqual(d.requested.lane if d.requested else None,'astra')

    def test_retained_astra_can_dispatch_admitted_new_readonly_unit_without_trial(self):
        c=context(current=C('astra','high'),current_sufficient=True,keep_model=True,
                  benefit_clear=True,same_config_reason='independent_review')
        d=plan(replace(ASTRA,failed_attempts=0),c,ADAPTIVE)
        self.assertEqual((d.action,d.requested),('delegate',C('astra','high')))

    def test_sol61_high_preference_defaults_high_when_difficulty_is_unknown(self):
        self.assertEqual(recommend(S()), C('sol', 'high'))

    def test_sol61_high_preference_only_confirmed_simple_work_uses_medium(self):
        simple = S(uncertainty=0, risk=1, coupling=1, novelty=0, verifiability=3)
        self.assertEqual(recommend(simple), C('sol', 'medium'))
        for changes in ({'uncertainty': 1}, {'risk': 2}, {'coupling': 2},
                        {'novelty': 1}, {'verifiability': 1}, {'failed_attempts': 1},
                        {'evidence_conflict': True}):
            with self.subTest(changes=changes):
                self.assertEqual(recommend(replace(simple, **changes)), C('sol', 'high'))

    def test_sol61_effort_selection_never_reenables_retired_sol_pins(self):
        for model in ('gpt-6-sol', 'gpt-5.6-sol'):
            catalog = dict(context().catalog)
            catalog[model] = frozenset(('medium', 'high'))
            roles = dict(context().roles)
            roles[EXPECTED['sol-engineer.toml'][0]] = RoleBinding(model, None)
            with self.assertRaises(ValueError):
                plan(S(), context(roles=roles, catalog=catalog), ADAPTIVE, explicit_model=model)
        result = plan(S(), context(current=C('astra', 'high'), current_sufficient=True,
                                  benefit_clear=True), ADAPTIVE, explicit_effort='medium')
        self.assertEqual(result.requested, C('sol', 'medium'))
        current = C('sol', 'high', 'gpt-6.1-sol')
        result = plan(S(), context(current=current, current_sufficient=True, keep_model=True), ADAPTIVE)
        self.assertEqual(result.action, 'local')
        self.assertIsNone(result.requested)

    def test_defaults_preserve_quality(self):
        for signals, expected in ((MECHANICAL, C('luna', 'high')),
                                  (DATA_TRANSFORM, C('luna', 'medium')),
                                  (S(), C('sol', 'high')),
                                  (SOL, C('sol', 'high')),
                                  (ASTRA, C('astra', 'high'))):
            self.assertEqual(recommend(signals), expected)

    def test_deep_reasoning_in_suitable_model_selects_high(self):
        result = plan(SOL, context(), ADAPTIVE, deep_reasoning=True)
        self.assertEqual(result.action, 'delegate')
        self.assertEqual(result.requested, C('sol', 'high'))

    def test_medium_to_high_is_not_identical_configuration_retry(self):
        c = context(benefit_clear=False, same_config_reason='none')
        self.assertEqual(plan(SOL, c, ADAPTIVE, deep_reasoning=True).action, 'delegate')
        self.assertEqual(plan(SOL, c, ADAPTIVE, explicit_effort='medium').action, 'blocked')

    def test_explicit_high_same_model_does_not_need_new_model(self):
        result = plan(SOL, context(keep_model=True), ADAPTIVE, explicit_effort='high')
        self.assertEqual(result.requested, C('sol', 'high'))

    def test_no_compulsory_cheap_or_effort_ladder(self):
        result = plan(ASTRA, context(current=C('terra', 'medium')), ADAPTIVE)
        self.assertEqual(result.requested, C('astra', 'high'))

    def test_prerequisites_cannot_be_overridden_by_expensive_effort(self):
        for flag in ('spec_complete', 'authority_ready', 'environment_ready', 'observability_ready'):
            signals = replace(ASTRA, force_astra=True, **{flag: False})
            result = plan(signals, context(), ADAPTIVE, explicit_effort='max')
            self.assertEqual(result.action, 'prerequisite')
            self.assertIsNone(result.requested)

    def test_cheap_check_before_more_reasoning(self):
        self.assertIsNone(recommend(replace(ASTRA, cheap_check_available=True), deep_reasoning=True))

    def test_auto_low_requires_opt_in(self):
        self.assertEqual(recommend(DATA_TRANSFORM).effort, 'medium')
        self.assertEqual(recommend(DATA_TRANSFORM, allow_low=True).effort, 'low')

    def test_low_gate_rejects_every_individual_risk_signal(self):
        bad = dict(uncertainty=1, risk=2, coupling=2, verifiability=2,
                   irreversibility=2, novelty=1, evidence_conflict=True,
                   commitment_boundary=True, failed_attempts=1, capability_failure=True,
                   mechanical=False)
        for name, value in bad.items():
            with self.subTest(name=name):
                self.assertNotEqual(recommend(replace(DATA_TRANSFORM, **{name: value}), allow_low=True).effort, 'low')

    def test_deep_request_cannot_auto_low(self):
        self.assertEqual(recommend(MECHANICAL, allow_low=True, deep_reasoning=True).effort, 'high')

    def test_low_only_uses_confirmed_catalog_entry(self):
        c = context(current=C('sol', 'high'), current_sufficient=True, benefit_clear=True)
        result = plan(DATA_TRANSFORM, c, Profile('adaptive', True))
        self.assertEqual(result.requested, C('luna', 'low'))
        denied = dict(c.catalog); denied[PRESETS['luna'][1]] = frozenset(('medium', 'high'))
        result = plan(DATA_TRANSFORM, replace(c, catalog=denied), Profile('adaptive', True))
        self.assertEqual(result.action, 'local')
        self.assertIn('catalog', result.reason)
        self.assertIsNone(result.requested)

    def test_unknown_or_mismatched_observation_disables_future_auto_low(self):
        c = context(current=C('sol', 'high'), current_sufficient=True, benefit_clear=True)
        for status in ('UNKNOWN', 'MISMATCH'):
            result = plan(DATA_TRANSFORM, replace(c, last_observation=status), Profile('adaptive', True))
            self.assertEqual(result.recommended, C('luna', 'medium'))
        self.assertEqual(plan(DATA_TRANSFORM, c, Profile('adaptive', True)).recommended.effort, 'low')

    def test_default_recommendation_never_raises_above_high_without_evidence(self):
        for u, r, v in product(range(4), repeat=3):
            self.assertNotIn(recommend(S(uncertainty=u, risk=r, verifiability=v)).effort, ('xhigh', 'max'))

    def test_explicit_max_requires_support(self):
        c = context()
        self.assertEqual(plan(ASTRA, c, ADAPTIVE, explicit_effort='max').requested, C('astra', 'max'))
        catalog = dict(c.catalog); catalog[PRESETS['astra'][1]] = frozenset(('high',))
        result = plan(ASTRA, replace(c, catalog=catalog), ADAPTIVE, explicit_effort='max')
        self.assertEqual(result.action, 'blocked'); self.assertIsNone(result.requested)

    def test_explicit_medium_cannot_reduce_deep_quality_floor(self):
        self.assertEqual(plan(SOL, context(current=C('terra', 'medium')), ADAPTIVE, deep_reasoning=True,
                              explicit_effort='medium').action, 'blocked')

    def test_explicit_low_cannot_bypass_safety(self):
        for signals in (SOL, ASTRA, replace(MECHANICAL, verifiability=1), S(force_astra=True),
                        replace(MECHANICAL, force_astra=True)):
            self.assertEqual(plan(signals, context(), ADAPTIVE, explicit_effort='low').action, 'blocked')

    def test_explicit_low_on_safe_mechanical_task_can_be_requested(self):
        c = context(current=C('sol', 'high'), current_sufficient=True)
        self.assertEqual(plan(DATA_TRANSFORM, c, ADAPTIVE, explicit_effort='low').requested, C('luna', 'low'))

    def test_explicit_astra_pin_cannot_replace_parent_reasons(self):
        s = S(force_astra=True)
        self.assertEqual(recommend(s).effort, 'high')
        self.assertEqual(plan(s, context(), ADAPTIVE, explicit_effort='medium').action,'blocked')
        self.assertEqual(plan(s, context(), ADAPTIVE).action,'blocked')
        self.assertEqual(plan(replace(ASTRA, force_astra=True), context(), ADAPTIVE,
                              explicit_effort='medium').action, 'blocked')

    def test_fixed_role_cannot_be_overridden(self):
        bindings = {r: RoleBinding(m, e) for r, m, e in PRESETS.values()}
        bindings['sol61_engineer'] = RoleBinding('gpt-6.1-sol', 'medium')
        c = context(roles=bindings)
        result = plan(SOL, c, Profile(), deep_reasoning=True)
        self.assertEqual(result.action, 'blocked'); self.assertIsNone(result.requested)
        result = plan(S(), replace(c, current=C('luna','high'), current_sufficient=True,
                                   benefit_clear=True), Profile(), explicit_effort='medium')
        self.assertEqual(result.requested, C('sol', 'medium'))

    def test_pinned_adaptive_role_is_a_configuration_error_even_when_value_matches(self):
        c = context(roles={PRESETS['astra'][0]: RoleBinding(PRESETS['astra'][1], 'high')})
        result = plan(ASTRA, c, ADAPTIVE)
        self.assertEqual(result.action, 'blocked'); self.assertIn('exact role', result.reason)

    def test_adaptive_requires_native_effort_field(self):
        self.assertEqual(plan(ASTRA, context(host_can_set_effort=False), ADAPTIVE).action, 'blocked')

    def test_host_role_and_catalog_are_three_independent_gates(self):
        for kwargs in ({'host_supports_routing': False}, {'roles': {}}, {'catalog': {}},
                       {'roles': {PRESETS['astra'][0]: RoleBinding('different-model', None)}}):
            result = plan(ASTRA, context(**kwargs), ADAPTIVE)
            self.assertEqual(result.action, 'blocked'); self.assertIsNone(result.requested)

    def test_configuration_normalizes_sol61_and_rejects_retired_identities(self):
        self.assertEqual(C('sol', 'medium'), C('sol', 'medium', 'gpt-6.1-sol'))
        for retired in ('gpt-6-sol', 'gpt-5.6-sol'):
            with self.assertRaises(ValueError): C('sol', 'medium', retired)
            self.assertEqual(check_observation(C('sol','medium'),retired,'medium'),'MISMATCH')

    def test_exact_sol61_pin_is_preserved_and_unavailable_pin_fails_closed(self):
        pinned = C('sol', 'medium', 'gpt-6.1-sol')
        roles = {EXPECTED['sol61-engineer.toml'][0]: RoleBinding(pinned.model, None)}
        catalog = {pinned.model: frozenset(('medium', 'high'))}
        c = context(current=C('luna', 'high'), roles=roles, catalog=catalog)
        result = plan(S(), c, ADAPTIVE, explicit_model=pinned.model, explicit_effort='medium')
        self.assertEqual((result.action, result.requested), ('delegate', pinned))
        result = plan(S(), replace(c, unavailable_models={pinned.model: 'host rejected model'}),
                      ADAPTIVE, explicit_model=pinned.model, explicit_effort='medium')
        self.assertEqual(result.action, 'blocked'); self.assertIsNone(result.requested)

    def test_explicit_stronger_model_is_allowed_but_astra_keeps_its_admission_gate(self):
        self.assertEqual(plan(DATA_TRANSFORM, context(current=C('luna', 'high'), current_sufficient=True),
                              ADAPTIVE, explicit_model='gpt-6.1-sol').requested.model, 'gpt-6.1-sol')
        self.assertEqual(plan(DATA_TRANSFORM, context(), ADAPTIVE,
                              explicit_model='gpt-6-astra').action, 'blocked')

    def test_workload_label_does_not_bypass_conflict_risk_or_coupling(self):
        for signals in (replace(DATA_TRANSFORM, evidence_conflict=True),
                        replace(DATA_TRANSFORM, capability_failure=True),
                        replace(DATA_TRANSFORM, coupling=2), replace(DATA_TRANSFORM, risk=2)):
            with self.subTest(signals=signals):
                self.assertEqual(recommend(signals).lane, 'sol')

    def test_explicit_terra_only_covers_ordinary_bounded_work(self):
        bindings = {PRESETS['terra'][0]: RoleBinding('gpt-5.6-terra', None)}
        catalog = {'gpt-5.6-terra': frozenset(('medium', 'high'))}
        c = context(current=C('sol', 'medium'), current_sufficient=True,
                    roles=bindings, catalog=catalog)
        self.assertEqual(plan(S(), c, ADAPTIVE, explicit_model='gpt-5.6-terra').requested.model,
                         'gpt-5.6-terra')
        coupled = S(reasoning_bound=False, coupling=2)
        self.assertEqual(plan(coupled, c, ADAPTIVE, explicit_model='gpt-5.6-terra').action,
                         'blocked')

    def test_explicit_legacy_luna_medium_is_allowed_only_below_real_high_floor(self):
        old = 'gpt-5.6-luna'
        bindings = {PRESETS['luna'][0]: RoleBinding(old, None)}
        catalog = {old: frozenset(('medium', 'high'))}
        c = context(current=C('sol', 'medium'), current_sufficient=True,
                    roles=bindings, catalog=catalog)
        result = plan(MECHANICAL, c, ADAPTIVE, explicit_model=old, explicit_effort='medium')
        self.assertEqual(result.requested, C('luna', 'medium', old))
        risky = replace(MECHANICAL, uncertainty=2, coupling=2)
        self.assertEqual(plan(risky, c, ADAPTIVE, explicit_model=old,
                              explicit_effort='medium').action, 'blocked')

    def test_model_lock_keeps_sol61_while_effort_increases(self):
        model = 'gpt-6.1-sol'
        bindings = {EXPECTED['sol61-engineer.toml'][0]: RoleBinding(model, None)}
        catalog = {model: frozenset(('medium', 'high'))}
        c = context(current=C('sol', 'medium', model), current_sufficient=False,
                    keep_model=True, roles=bindings, catalog=catalog)
        result = plan(SOL, c, ADAPTIVE, deep_reasoning=True)
        self.assertEqual(result.requested, C('sol', 'high', model))

    def test_automatic_xhigh_and_max_need_specific_high_insufficiency_evidence(self):
        c = context(current=C('luna','high'), current_sufficient=False)
        for effort in ('xhigh','max'):
            self.assertEqual(plan(SOL,c,ADAPTIVE,automatic_effort=effort).action,'blocked')
            vague=EffortEvidence(bottleneck='cross-module lifetime proof',high_insufficient=True)
            self.assertEqual(plan(SOL,c,ADAPTIVE,automatic_effort=effort,
                                  effort_evidence=vague).action,'blocked')
            evidence=EffortEvidence(bottleneck='cross-module lifetime proof',
                high_limit='high cannot retain all ownership alternatives',
                extra_effort_value='the chosen effort can compare the surviving alternatives',
                high_insufficient=True)
            result=plan(SOL,c,ADAPTIVE,automatic_effort=effort,effort_evidence=evidence)
            self.assertEqual(result.requested,C('sol',effort))
            self.assertIn(evidence.bottleneck,result.reason)

    def test_automatic_luna_max_is_allowed_with_exact_support_and_evidence(self):
        evidence=EffortEvidence(bottleneck='dense deterministic conversion proof',
            high_limit='high cannot retain every verified mapping invariant',
            extra_effort_value='max checks the complete mapping without changing model',
            high_insufficient=True)
        c=context(current=C('luna','high'),current_sufficient=False)
        result=plan(MECHANICAL,c,ADAPTIVE,automatic_effort='max',effort_evidence=evidence)
        self.assertEqual(result.requested,C('luna','max'))

    def test_ultra_requires_one_verified_coordinator_and_disjoint_parallel_units(self):
        evidence=EffortEvidence(bottleneck='three independent protocol proofs',
            high_limit='high serializes evidence that can be checked independently',
            extra_effort_value='ultra coordinates the disjoint proofs once',
            high_insufficient=True,independent_units=3,disjoint_ownership=True,net_benefit=True,
            coordinator_authorized=True,coordinator_contract_verified=True,single_coordinator=True,
            capacity_available=True,shared_limits_retained=True)
        c=context(current=C('luna','high'),current_sufficient=False)
        catalog=dict(c.catalog);catalog['gpt-6.1-sol']=frozenset(('medium','high','ultra'))
        result=plan(SOL,replace(c,catalog=catalog),ADAPTIVE,
                    automatic_effort='ultra',effort_evidence=evidence)
        self.assertEqual(result.requested,C('sol','ultra'))
        for field in ('disjoint_ownership','net_benefit','coordinator_authorized',
                      'coordinator_contract_verified','single_coordinator','capacity_available',
                      'shared_limits_retained'):
            with self.subTest(field=field):
                bad=replace(evidence,**{field:False})
                self.assertEqual(plan(SOL,replace(c,catalog=catalog),ADAPTIVE,
                                      automatic_effort='ultra',effort_evidence=bad).action,'blocked')

    def test_ultra_rejects_luna_no_subagents_and_missing_catalog_support(self):
        evidence=EffortEvidence(bottleneck='independent conversion sets',
            high_limit='high cannot compare every disjoint result in one bounded unit',
            extra_effort_value='ultra coordinates the independent checks once',
            high_insufficient=True,independent_units=2,disjoint_ownership=True,net_benefit=True,
            coordinator_authorized=True,coordinator_contract_verified=True,single_coordinator=True,
            capacity_available=True,shared_limits_retained=True)
        c=context(current=C('sol','medium'),current_sufficient=False)
        catalog=dict(c.catalog);catalog['gpt-6-luna']=frozenset(('medium','high','ultra'))
        self.assertEqual(plan(MECHANICAL,replace(c,catalog=catalog),ADAPTIVE,
                              automatic_effort='ultra',effort_evidence=evidence).action,'blocked')
        self.assertEqual(plan(SOL,c,ADAPTIVE,automatic_effort='ultra',
                              effort_evidence=evidence).action,'blocked')
        catalog['gpt-6.1-sol']=frozenset(('medium','high','ultra'))
        self.assertEqual(plan(replace(SOL,no_subagents=True),replace(c,catalog=catalog),ADAPTIVE,
                              automatic_effort='ultra',effort_evidence=evidence).action,'blocked')

    def test_explicit_ultra_does_not_grant_coordinator_authority(self):
        c=context(current=C('luna','high'),current_sufficient=False)
        catalog=dict(c.catalog);catalog['gpt-6.1-sol']=frozenset(('medium','high','ultra'))
        c=replace(c,catalog=catalog)
        self.assertEqual(plan(SOL,c,ADAPTIVE,explicit_effort='ultra').action,'blocked')
        evidence=EffortEvidence(independent_units=2,disjoint_ownership=True,net_benefit=True,
            coordinator_authorized=True,coordinator_contract_verified=True,single_coordinator=True,
            capacity_available=True,shared_limits_retained=True)
        self.assertEqual(plan(SOL,c,ADAPTIVE,explicit_effort='ultra',
                              effort_evidence=evidence).requested,C('sol','ultra'))

    def test_higher_effort_never_renews_retry_history(self):
        evidence=EffortEvidence(bottleneck='surviving ownership hypotheses',
            high_limit='high cannot retain the competing lifetime paths',
            extra_effort_value='max compares the remaining paths without another trial',
            high_insufficient=True)
        s=replace(SOL,failed_attempts=2)
        self.assertEqual(plan(s,context(),ADAPTIVE,automatic_effort='max',
                              effort_evidence=evidence).action,'blocked')
        self.assertEqual(s.failed_attempts,2)

    def test_no_subagent_causal_positive_control(self):
        for sufficient in (False, True):
            c = context(current_sufficient=sufficient, benefit_clear=True)
            self.assertEqual(plan(ASTRA, c, ADAPTIVE).action, 'delegate')
            result = plan(replace(ASTRA, no_subagents=True), c, ADAPTIVE)
            self.assertEqual(result.action, 'local' if sufficient else 'blocked')
            self.assertIsNone(result.requested)

    def test_no_escalation_prohibits_model_or_effort_increase(self):
        for s, current, deeper in ((ASTRA, C('sol', 'high'), False),
                                   (SOL, C('sol', 'medium'), True),
                                   (S(), C('astra', 'low'), False)):
            c = context(current=current, current_sufficient=True, benefit_clear=True)
            self.assertEqual(plan(s, c, ADAPTIVE, deep_reasoning=deeper).action, 'delegate')
            self.assertEqual(plan(s, replace(c, no_escalation=True), ADAPTIVE,
                                  deep_reasoning=deeper).action, 'local')

    def test_no_effort_escalation_is_separate_from_model_lock(self):
        c = context(current=C('sol', 'medium'), no_effort_escalation=True)
        self.assertEqual(plan(ASTRA, c, ADAPTIVE).action, 'blocked')
        c = replace(c, current=C('sol', 'high'))
        self.assertEqual(plan(ASTRA, c, ADAPTIVE).requested, C('astra', 'high'))
        self.assertEqual(plan(ASTRA, replace(c, keep_model=True), ADAPTIVE).action, 'blocked')

    def test_explicit_max_does_not_bypass_user_limits(self):
        c = context(no_escalation=True)
        self.assertEqual(plan(ASTRA, c, ADAPTIVE, explicit_effort='max').action, 'blocked')

    def test_unknown_current_identity_cannot_verify_no_upgrade(self):
        for flag in ('no_escalation', 'no_effort_escalation', 'keep_model'):
            c = context(current=None, **{flag: True})
            self.assertEqual(plan(ASTRA, c, ADAPTIVE).action, 'blocked')

    def test_safe_justified_downshift_after_phase_change(self):
        c = context(current=C('sol', 'high'), current_sufficient=True, keep_model=True,
                    no_escalation=True, benefit_clear=True, change_event='phase')
        simple = S(uncertainty=0, risk=1, coupling=1, novelty=0, verifiability=3)
        self.assertEqual(plan(simple, c, ADAPTIVE).requested, C('sol', 'medium'))
        self.assertEqual(plan(simple, replace(c, benefit_clear=False), ADAPTIVE).action, 'local')

    def test_unresolved_insufficiency_cannot_downgrade_effort_or_model(self):
        c = context(current=C('sol', 'high'), benefit_clear=True)
        for s in (SOL, S()):
            self.assertEqual(plan(s, c, ADAPTIVE).action, 'blocked')

    def test_active_or_unsafe_boundary_defers_even_explicit_max(self):
        for kwargs in ({'worker_active': True}, {'safe_boundary': False}):
            self.assertEqual(plan(ASTRA, context(**kwargs), ADAPTIVE,
                                  explicit_effort='max').action, 'defer')

    def test_no_event_prevents_churn(self):
        c = context(change_event='none')
        self.assertEqual(plan(SOL, c, ADAPTIVE, deep_reasoning=True).action, 'blocked')
        self.assertEqual(plan(SOL, replace(c, current_sufficient=True), ADAPTIVE,
                              deep_reasoning=True).action, 'local')

    def test_identical_pair_needs_both_reason_and_benefit(self):
        for sufficient, benefit, reason in product((False, True), (False, True), ('none', 'independent_review')):
            c = context(current_sufficient=sufficient, benefit_clear=benefit, same_config_reason=reason)
            expected = 'delegate' if benefit and reason != 'none' else 'local' if sufficient else 'blocked'
            self.assertEqual(plan(SOL, c, ADAPTIVE, explicit_effort='medium').action, expected)

    def test_unknown_route_retains_sufficient_parent_without_claiming_request(self):
        c = context(current_sufficient=True, benefit_clear=True, roles={})
        result = plan(S(), c, ADAPTIVE)
        self.assertEqual(result.action, 'local'); self.assertIsNone(result.requested)
        self.assertEqual(plan(S(), c, ADAPTIVE, explicit_effort='high').action, 'blocked')

    def test_pair_is_not_observed_by_recommendation_or_request(self):
        p = C('astra', 'high')
        self.assertEqual(check_observation(p, None, None), 'UNKNOWN')
        self.assertEqual(check_observation(p, p.model, None), 'UNKNOWN')
        self.assertEqual(check_observation(p, p.model, 'medium'), 'MISMATCH')
        self.assertEqual(check_observation(p, 'wrong', None), 'MISMATCH')
        self.assertEqual(check_observation(p, p.model, 'high'), 'VERIFIED')

    def test_effort_increase_does_not_renew_exhausted_repair_budget(self):
        s = replace(SOL, failed_attempts=2)
        c = context()
        self.assertEqual(plan(s, c, ADAPTIVE, deep_reasoning=True).action, 'blocked')
        self.assertEqual(plan(s, c, ADAPTIVE, explicit_effort='max').action, 'blocked')
        self.assertEqual(plan(s, replace(c, diagnosis_only=True), ADAPTIVE,
                              deep_reasoning=True).action, 'delegate')
        self.assertEqual(plan(s, replace(c, repair_extension_reason='parent: new evidence narrows repair', repair_attempt_limit=3),
                              ADAPTIVE, deep_reasoning=True).action, 'delegate')
        self.assertEqual(s.failed_attempts, 2)

    def test_strict_inputs_and_no_budget_side_effects(self):
        for kwargs in ({'current_sufficient': 1}, {'safe_boundary': 'true'}, {'current': 'sol'},
                       {'same_config_reason': 'just retry'}, {'change_event': 'every tool'},
                       {'last_observation': 'probably high'}, {'catalog': {'m': 'high'}},
                       {'roles': {'sol': 'high'}}):
            with self.assertRaises(ValueError): plan(S(), context(**kwargs), ADAPTIVE)
        for effort in ('none', 'extreme', 1, [], ''):
            with self.assertRaises(ValueError): plan(S(), context(), ADAPTIVE, explicit_effort=effort)
        with self.assertRaises(ValueError):
            plan(S(),context(),ADAPTIVE,automatic_effort='high')
        with self.assertRaises(ValueError):
            plan(S(),context(),ADAPTIVE,explicit_effort='max',automatic_effort='max')
        s = replace(SOL, failed_attempts=1)
        before = s.__dict__.copy()
        plan(s, context(), ADAPTIVE, deep_reasoning=True)
        self.assertEqual(s.__dict__, before)
        self.assertEqual(s.failed_attempts, 1)


if __name__ == '__main__':
    unittest.main()
