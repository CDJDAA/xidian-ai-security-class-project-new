from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from api.schemas.research_planning import (CandidateRequest, PlanRequest, RevisionRequest, QuestionRevisionRequest,
                                          SearchRequest, SearchAssessment)
from api.services import research_planning as service

router = APIRouter(prefix='/research-planning', tags=['research-planning'])


def call(fn, *args):
    try:
        return fn(*args)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        message = str(exc) if isinstance(exc, ValueError) else '方案或证据文件无法读取，请检查版本与目录'
        raise HTTPException(400, message) from exc


@router.get('/sources')
def sources():
    return call(service.sources)


@router.get('/runs')
def runs(report_id: str):
    return {'runs': call(service.list_runs, report_id)}


@router.get('/runs/{run_id}')
def detail(run_id: str):
    return call(service.detail, run_id)


@router.post('/questions')
def questions(body: CandidateRequest):
    return call(service.start_questions, body)


@router.post('/runs/{run_id}/plans')
def plan(run_id: str, body: PlanRequest):
    return call(service.start_plan, run_id, body)


@router.post('/runs/{run_id}/revisions')
def revision(run_id: str, body: RevisionRequest):
    return call(service.revise, run_id, body)


@router.post('/runs/{run_id}/question-revisions')
def question_revision(run_id: str, body: QuestionRevisionRequest):
    return call(service.revise_questions, run_id, body)


@router.get('/runs/{run_id}/searches')
def searches(run_id: str):
    return {'searches': call(service.searches, run_id), 'assessments': call(service.assessments, run_id)}


@router.post('/runs/{run_id}/searches')
async def search(run_id: str, body: SearchRequest):
    try:
        return await service.search(run_id, body)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(400, '无法关联检索任务，请检查候选问题与来源版本') from exc


@router.post('/runs/{run_id}/assessments')
def assess(run_id: str, body: SearchAssessment):
    return call(service.assess, run_id, body)


@router.get('/runs/{run_id}/export')
def export(run_id: str):
    path, meta = call(service.load_run, run_id)
    if meta['status'] != 'completed' or 'proposal.md' not in meta.get('outputs', {}):
        raise HTTPException(400, '任务尚无可导出的方案')
    return FileResponse(path / 'proposal.md', media_type='text/markdown', filename=f'research-{meta["kind"]}-{run_id[:8]}.md')
