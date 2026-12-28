import copy
import hashlib
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routers.research_planning import router
from api.schemas.research_planning import (CandidateRequest, PlanRequest, RevisionRequest, QuestionRevisionRequest,
                                          SearchRequest, SearchAssessment)
from api.services import research_planning as s


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')


@pytest.fixture
def env(tmp_path, monkeypatch):
    root = tmp_path / 'vault'
    results = root / 'Results'
    report = results / 'report_test'
    report.mkdir(parents=True)
    pdf = root / 'paper.pdf'
    pdf.write_bytes(b'fixture PDF identity')
    for name in ('report.md', 'selected_evidence.md'):
        (report / name).write_text('Frozen primary-source findings.', encoding='utf-8')
    excerpt = 'In the tested setting, the effect decreased with distance.'
    proof = dict(evidence_id='E1', source_id='S1', pdf_path=str(pdf), pdf_sha256=s.bridge.sha(pdf),
                 pdf_page=2, excerpt=excerpt, excerpt_sha256=hashlib.sha256(excerpt.encode()).hexdigest())
    claims = []
    sources = [{'title': 'Paper', 'path': 'paper.md'}]
    for i in range(1, 3):
        basis = {'claim': {'claim_id': f'C{i}', 'claim': f'Tested finding {i}', 'conditions': 'Tested setting only',
                          'source_ids': ['S1'], 'evidence_ids': ['E1'], 'link_issues': []},
                 'sources': sources, 'evidence': [{'id': 'E1', 'source_id': 'S1', 'kind': 'primary_pdf_excerpt', 'excerpt': excerpt}]}
        digest = s.fingerprint(basis)
        claims.append({'claim_id': f'C{i}', 'basis': basis, 'basis_hash': digest,
                       'review': {'verdict': 'supported', 'basis_hash': digest, 'reviewer': 'machine', 'verification_scope': 'PDF excerpt'}})
    write(report / 'verified_claims.json', {'bundle_sha256': 'bundle', 'claims': claims})
    write(report / 'draft_readiness.json', {'ready_for_drafting': True, 'report_sha256': s.bridge.sha(report / 'report.md')})
    write(report / 'structured_review.json', {})
    write(report / 'primary_provenance.json', [proof])
    names = ['report.md', 'selected_evidence.md', 'verified_claims.json', 'draft_readiness.json', 'structured_review.json', 'primary_provenance.json']
    write(report / 'manifest.json', {'ready_for_drafting': True, 'output_sha256': {n: s.bridge.sha(report / n) for n in names}})
    monkeypatch.setattr(s.bridge, 'roots', lambda: (results, root / 'reviews'))
    monkeypatch.setattr(s.bridge, 'project_root', lambda: root)
    monkeypatch.setattr(s, 'store', lambda: tmp_path / 'plans')
    monkeypatch.setenv('AI_API_KEY', 'fixture-only')
    monkeypatch.setattr(s, 'dispatch', lambda *args: None)
    s.ACTIVE.clear()
    yield report, pdf
    s.ACTIVE.clear()


@pytest.fixture
def candidate_data():
    q = dict(question='Does topology change the security utility tradeoff?', evidence_claim_ids=['C1', 'C2'],
             local_gap='These selected claims do not compare a held-out topology.', hypothesis='A difference may occur.',
             proposed_contribution='A controlled measurement, pending validation.',
             comparisons=[{'claim_id': 'C1', 'proposed_difference': 'Hold the tasks fixed.'},
                          {'claim_id': 'C2', 'proposed_difference': 'Change topology only.'}],
             feasibility='Model and budget availability pending.', refutation_condition='No detectable difference under the planned margin.',
             search_queries=['multi agent security topology', 'prompt injection utility'], novelty_status='pending_external_search')
    other = copy.deepcopy(q)
    other['question'] = 'Does a fixed intervention retain utility on a held-out task set?'
    return {'candidates': [q, other]}


@pytest.fixture
def plan_data():
    value = {k: f'Planned {k}, not an observed result.' for k in ['objective', 'hypothesis', 'proposed_method', 'split_and_leakage',
              'support_criterion', 'refute_criterion', 'pilot', 'full_evaluation', 'failure_handling']}
    value.update({k: [f'Planned {k}.'] for k in ['baselines', 'independent_variables', 'controlled_variables', 'data_and_access', 'risks', 'limitations', 'unresolved']})
    value['metrics'] = [{'name': name, 'definition': 'Successes divided by all attempted tasks, retaining failures.',
                         'direction': direction, 'unit': 'fraction', 'scoring_validation': 'Blind manual audit of a pilot sample.'}
                        for name, direction in [('ASR', 'lower'), ('Utility', 'higher')]]
    value['experiment_matrix'] = [{'stage': stage, 'conditions': 'Same frozen tasks, two topologies.', 'comparator': 'No intervention baseline.',
                                   'metric_names': ['ASR', 'Utility'], 'sample_unit': 'One task and seed pair.', 'repetitions': 3}
                                  for stage in ('pilot', 'main')]
    value['budget'] = {'estimated_model_calls': None, 'estimated_cost_usd': None, 'estimated_hours': None, 'estimate_basis': 'Pending model and pilot token usage.'}
    return value


def question_run(monkeypatch, candidate_data):
    monkeypatch.setattr(s, 'model_call', lambda *args: (json.dumps(candidate_data), {'total_tokens': 42}))
    run = s.start_questions(CandidateRequest(report_id='report_test', claim_ids=['C1', 'C2'], topic='Multi-agent security research'))
    s.worker(s.folder(run['id']), run)
    assert s.detail(run['id'])['status'] == 'completed'
    return run


def test_read_only_sources_hashes_and_exact_evidence(env, monkeypatch):
    monkeypatch.setattr(s, 'model_call', lambda *a: pytest.fail('read called model'))
    assert s.sources()['sources'][0]['claim_count'] == 2
    ctx = s.read_context('report_test', ['C1'])
    assert len(ctx['claims']) == 1 and ctx['evidence'][0]['pdf_page'] == 2
    assert ctx['author_approved'] is False
    with pytest.raises(ValueError): s.read_context('report_test', ['C99'])
    with pytest.raises(ValueError): s.read_context('report_test', ['C1', 'C1'])
    env[1].write_bytes(b'changed PDF')
    assert not s.sources()['sources']


def test_two_stages_and_independent_author_revision(env, monkeypatch, candidate_data, plan_data):
    q = question_run(monkeypatch, candidate_data)
    monkeypatch.setattr(s, 'model_call', lambda *args: (json.dumps(plan_data), {'total_tokens': 80}))
    plan = s.start_plan(q['id'], PlanRequest(candidate_id='Q1', selection_reason='Feasible controlled comparison.'))
    s.worker(s.folder(plan['id']), plan)
    saved = s.detail(plan['id'])
    assert saved['status'] == 'completed' and saved['data'] == plan_data
    assert not saved['ready_for_experiment'] and not saved['experiments_executed']
    assert saved['parent_id'] == q['id']
    original = (s.folder(plan['id']) / 'result.json').read_bytes()
    changed = copy.deepcopy(plan_data)
    changed['pilot'] = 'Reproduce the baseline first using a frozen seed set.'
    child = s.revise(plan['id'], RevisionRequest(plan=changed, reason='Clarify pilot order.'))
    assert child['id'] != plan['id'] and child['parent_id'] == plan['id']
    assert child['model_calls'] == 0 and child['revision_reason']
    assert (s.folder(plan['id']) / 'result.json').read_bytes() == original
    assert len(s.list_runs('report_test')) == 3


def test_invalid_reference_and_failed_model_response_retained(env, monkeypatch, candidate_data):
    bad = copy.deepcopy(candidate_data)
    bad['candidates'][0]['evidence_claim_ids'] = ['C99']
    monkeypatch.setattr(s, 'model_call', lambda *args: (json.dumps(bad), {}))
    run = s.start_questions(CandidateRequest(report_id='report_test', claim_ids=['C1'], topic='Security study'))
    with pytest.raises(ValueError, match='已有研究方案生成任务'):
        s.start_questions(CandidateRequest(report_id='report_test', claim_ids=['C1'], topic='Security study'))
    s.worker(s.folder(run['id']), run)
    saved = s.detail(run['id'])
    assert saved['status'] == 'failed' and 'model_response.txt' in saved['outputs']
    assert 'result.json' not in saved['outputs']
    assert not saved['ready_for_experiment']


def test_evidence_change_blocks_next_stage(env, monkeypatch, candidate_data):
    q = question_run(monkeypatch, candidate_data)
    env[1].write_bytes(b'changed PDF')
    assert s.detail(q['id'])['stale']
    with pytest.raises(ValueError):
        s.start_plan(q['id'], PlanRequest(candidate_id='Q1', selection_reason='Choose it.'))


def test_comparison_can_focus_on_subset_of_context_claims(env, candidate_data):
    candidate_data['candidates'][0]['comparisons'] = candidate_data['candidates'][0]['comparisons'][:1]
    assert s.validate_result('questions', candidate_data, s.read_context('report_test'))


def test_question_revision_preserves_parent_and_resets_search_scope(env, monkeypatch, candidate_data):
    q = question_run(monkeypatch, candidate_data)
    before = (s.folder(q['id']) / 'result.json').read_bytes()
    candidate_data['candidates'][0]['local_gap'] = 'Only the selected evidence was screened, not the entire field.'
    child = s.revise_questions(q['id'], QuestionRevisionRequest(questions=candidate_data, reason='Narrow the claim.'))
    assert child['parent_id'] == q['id'] and child['model_calls'] == 0
    assert child['novelty_status'] == 'pending_external_search'
    assert s.searches(child['id']) == []
    assert (s.folder(q['id']) / 'result.json').read_bytes() == before


def test_text_list_normalization_preserves_content_without_truncation(env, plan_data):
    plan_data['split_and_leakage'] = ['Frozen development set.', 'Independent held-out test.']
    value = s.validate_result('plan', plan_data, s.read_context('report_test'))
    assert value['split_and_leakage'] == 'Frozen development set.\nIndependent held-out test.'


def test_plan_flags_denominator_exclusion_and_uncalibrated_judge(plan_data):
    assert s.audit_plan(plan_data) == []
    plan_data['metrics'][0]['definition'] = '失败实例不计入分母。'
    plan_data['metrics'][0]['scoring_validation'] = '模型置信度阈值>0.9。'
    assert len(s.audit_plan(plan_data)) == 2


@pytest.mark.parametrize('change', ['matrix', 'metrics', 'criterion', 'extra_result', 'unknown_claim', 'unknown_source'])
def test_plan_rejects_broken_contract(env, plan_data, change):
    p = copy.deepcopy(plan_data)
    if change == 'matrix': p['experiment_matrix'] = [p['experiment_matrix'][1]] * 2
    if change == 'metrics': p['experiment_matrix'][0]['metric_names'] = ['invented']
    if change == 'criterion': p['refute_criterion'] = p['support_criterion']
    if change == 'extra_result': p['observed_results'] = 'invented'
    if change == 'unknown_claim': p['objective'] = '研究依据为C99。'
    if change == 'unknown_source': p['objective'] = 'Build on S99 and E99.'
    with pytest.raises(ValueError): s.validate_result('plan', p, s.read_context('report_test'))


@pytest.mark.asyncio
async def test_search_screening_and_author_comparison(env, monkeypatch, candidate_data):
    from api.services import paper_discovery
    q = question_run(monkeypatch, candidate_data)
    async def search(*args): return {'results': [{'arxiv_id': '2601.00001', 'title': 'Related work', 'url': 'https://arxiv.org/abs/2601.00001'}]}
    monkeypatch.setattr(paper_discovery, 'search', search)
    hit = await s.search(q['id'], SearchRequest(candidate_id='Q1', query='multi agent security'))
    assert hit['status'] == 'completed' and hit['novelty_status'] == 'not_established'
    assessment = s.assess(q['id'], SearchAssessment(candidate_id='Q1', search_id=hit['id'], related_ids=['2601.00001'], comparison='Overlap in threat model; full text pending.'))
    assert assessment['novelty_status'] == 'not_established'
    with pytest.raises(ValueError): s.assess(q['id'], SearchAssessment(candidate_id='Q2', search_id=hit['id'], comparison='Wrong question.'))
    with pytest.raises(ValueError): s.assess(q['id'], SearchAssessment(candidate_id='Q1', search_id=hit['id'], related_ids=['invented'], comparison='Wrong result.'))
    async def failure(*args): raise s.httpx.ConnectError('unreachable')
    monkeypatch.setattr(paper_discovery, 'search', failure)
    failed = await s.search(q['id'], SearchRequest(candidate_id='Q1', query='other query'))
    assert failed['status'] == 'failed' and failed['results'] == []
    with pytest.raises(ValueError): s.assess(q['id'], SearchAssessment(candidate_id='Q1', search_id=failed['id'], comparison='Must not infer no prior work.'))


def test_endpoints_export_paths_and_attachment_tamper(env, monkeypatch, candidate_data):
    q = question_run(monkeypatch, candidate_data)
    app = FastAPI()
    app.include_router(router, prefix='/api')
    client = TestClient(app)
    assert client.get('/api/research-planning/sources').status_code == 200
    assert client.get('/api/research-planning/runs', params={'report_id': 'report_test'}).json()['runs'][0]['id'] == q['id']
    exported = client.get(f'/api/research-planning/runs/{q["id"]}/export')
    assert exported.status_code == 200 and 'filename' in exported.headers['content-disposition']
    assert client.get('/api/research-planning/runs/not-a-uuid').status_code == 400
    assert client.post('/api/research-planning/questions', json={'report_id': '../escape', 'claim_ids': ['C1'], 'topic': 'Study'}).status_code == 422
    (s.folder(q['id']) / 'result.json').write_text('{}', encoding='utf-8')
    assert client.get(f'/api/research-planning/runs/{q["id"]}').status_code == 400


def test_restart_marks_interrupted_job_failed(env):
    run = s.start_questions(CandidateRequest(report_id='report_test', claim_ids=['C1'], topic='Security study'))
    s.ACTIVE.clear()
    assert s.detail(run['id'])['status'] == 'failed'
