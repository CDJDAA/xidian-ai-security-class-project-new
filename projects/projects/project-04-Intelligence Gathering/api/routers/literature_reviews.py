from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from api.services import review_bridge as service
from api.services import research_quality, local_review_runner
from api.services import chapter_drafts
from api.services import manuscript_outline
from api.services import manuscript_export
from api.services import reference_verification
from api.services import manuscript_versions
from api.services import manuscript_auto_revision
from fastapi.responses import FileResponse

router=APIRouter(prefix='/literature-reviews', tags=['literature-review'])

class OutlineSection(BaseModel):
    title: str = Field(min_length=1,max_length=160)
    purpose: str = Field(min_length=1,max_length=1500)

class OutlineRequest(BaseModel):
    model: str = Field(default='qwen3.7-flash',pattern=r'^[A-Za-z0-9_./:-]{1,100}$')
    outline: list[OutlineSection] = Field(min_length=2,max_length=8)
    terminology: str = Field(default='',max_length=4000)

class ManuscriptExportRequest(BaseModel):
    draft_ids: list[str] = Field(min_length=2,max_length=8)
    references: list[dict] = Field(default_factory=list,max_length=200)
    semantic: bool = False
    model: str = Field(default='qwen3.7-flash',pattern=r'^[A-Za-z0-9_./:-]{1,100}$')
    version_id: str | None = Field(default=None,pattern=r'^[0-9a-f]{32}$')

class ManuscriptVersionRequest(BaseModel):
    draft_ids: list[str] = Field(min_length=2,max_length=8)
    references: list[dict] = Field(default_factory=list,max_length=200)
    note: str = Field(min_length=1,max_length=4000)
    expected_current: str | None = Field(default=None,pattern=r'^[0-9a-f]{32}$')

class AutoRevisionRequest(BaseModel):
    version_id: str = Field(pattern=r'^[0-9a-f]{32}$')
    export_id: str = Field(pattern=r'^[0-9a-f]{32}$')
    model: str = Field(default='qwen3.7-flash',pattern=r'^[A-Za-z0-9_./:-]{1,100}$')
    round: int = Field(ge=1,le=2)

@router.post('/reports/{report_id}/manuscript-outlines/{run_id}/auto-revisions')
def auto_revision(report_id:str,run_id:str,body:AutoRevisionRequest):
    return call(manuscript_auto_revision.revise,report_id,run_id,body.version_id,body.export_id,body.model,body.round)

@router.get('/reports/{report_id}/manuscript-outlines/{run_id}/versions')
def manuscript_version_list(report_id:str,run_id:str):
    return call(manuscript_versions.list_versions,report_id,run_id)

@router.post('/reports/{report_id}/manuscript-outlines/{run_id}/versions')
def manuscript_version_save(report_id:str,run_id:str,body:ManuscriptVersionRequest):
    return call(manuscript_versions.save,report_id,run_id,body.draft_ids,body.references,body.note,body.expected_current)

class AdoptVersionRequest(BaseModel):
    expected_current: str | None = Field(default=None,pattern=r'^[0-9a-f]{32}$')

@router.post('/reports/{report_id}/manuscript-outlines/{run_id}/versions/{version_id}/adopt')
def manuscript_version_adopt(report_id:str,run_id:str,version_id:str,body:AdoptVersionRequest):
    return call(manuscript_versions.adopt,report_id,run_id,version_id,body.expected_current)

class ReferenceVerificationRequest(BaseModel):
    references: list[dict] = Field(min_length=1,max_length=10)

@router.post('/reports/{report_id}/reference-verifications')
def verify_references(report_id:str,body:ReferenceVerificationRequest):
    return call(reference_verification.verify,report_id,body.references)

@router.post('/reports/{report_id}/manuscript-outlines/{run_id}/citation-trace')
def citation_trace(report_id:str,run_id:str,body:ManuscriptExportRequest):
    directory,_,chapters,_=call(manuscript_export.assemble,report_id,run_id,body.draft_ids)
    if body.references:call(reference_verification.validate_references,body.references)
    return call(reference_verification.trace,directory,chapters,body.references)

@router.post('/reports/{report_id}/manuscript-outlines/{run_id}/exports')
def manuscript_create_export(report_id:str,run_id:str,body:ManuscriptExportRequest):
    if not body.version_id:raise HTTPException(400,'请先保存整稿版本，再针对该版本检查和导出')
    return call(manuscript_export.create,report_id,run_id,body.draft_ids,body.references,body.semantic,body.model,body.version_id)

@router.get('/reports/{report_id}/manuscript-exports/{export_id}/review-packet')
def manuscript_review_packet(report_id: str, export_id: str):
    return call(manuscript_export.review_packet, report_id, export_id)


@router.get('/reports/{report_id}/manuscript-exports/{export_id}/{format}')
def manuscript_download(report_id:str,export_id:str,format:str):
    path=call(manuscript_export.download,report_id,export_id,format)
    return FileResponse(path,filename=path.name,media_type='text/markdown; charset=utf-8' if format=='md' else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document')

@router.post('/reports/{report_id}/manuscript-outlines')
def outline_start(report_id:str,body:OutlineRequest):
    return call(manuscript_outline.start,report_id,body.model,[s.model_dump() for s in body.outline],body.terminology)

@router.get('/reports/{report_id}/manuscript-outlines')
def outline_list(report_id:str):
    return {'runs':call(manuscript_outline.list_runs,report_id)}

@router.get('/reports/{report_id}/preflight')
def preflight(report_id: str):
    directory, _, _ = call(service.report_files,report_id)
    return call(service.inspect_report,directory)

class Request(BaseModel):
    report_id: str = Field(min_length=1,max_length=160)
    model: str = Field(default='qwen3.7-flash',pattern=r'^[A-Za-z0-9_./:-]{1,100}$')

class LocalRequest(Request):
    claim_ids: list[str] = Field(min_length=1,max_length=100)

class BindingRequest(BaseModel):
    bindings: list[dict] = Field(min_length=1,max_length=100)

class IssueRequest(BaseModel):
    model: str = Field(default='qwen3.7-flash',pattern=r'^[A-Za-z0-9_./:-]{1,100}$')
    event: dict

@router.post('/local/start')
def local_start(body: LocalRequest):
    return call(local_review_runner.start,body.report_id,body.model,body.claim_ids)

@router.get('/reports/{report_id}/research-quality')
def research_records(report_id: str):
    directory,_,_=call(service.report_files,report_id)
    return {'bindings':call(research_quality.read_bound,directory,'primary_source_bindings.json'),
            'issue_history':call(research_quality.history,directory),'model_calls':0}

@router.post('/reports/{report_id}/source-bindings')
def source_bindings(report_id: str,body: BindingRequest):
    directory,_,_=call(service.report_files,report_id)
    with service.LOCK:
        return call(research_quality.save_bindings,directory,body.bindings,service.project_root().parent)

@router.post('/reports/{report_id}/issue-history')
def issue_event(report_id: str,body: IssueRequest):
    directory,_,_=call(service.report_files,report_id)
    review=call(service.cached_review,report_id,body.model)
    if not review:raise HTTPException(400,'需要当前版本完整有效审核')
    with service.LOCK:
        return call(research_quality.record_issue,directory,review['id'],review['review'],body.event)

class RevisionRequest(BaseModel):
    markdown: str = Field(min_length=1,max_length=500000)
    change_log: str = Field(min_length=1,max_length=12000)

class ChapterDraftRequest(BaseModel):
    model: str = Field(default='qwen3.7-flash',pattern=r'^[A-Za-z0-9_./:-]{1,100}$')
    section: str = Field(min_length=1,max_length=160)
    focus: str = Field(default='',max_length=2000)

class ChapterAuthorRevision(BaseModel):
    verification_id: str = Field(min_length=1,max_length=100)
    decisions: list[dict] = Field(min_length=1,max_length=500)

@router.post('/reports/{report_id}/chapter-drafts/{draft_id}/author-revision')
def chapter_author_revision(report_id: str,draft_id: str,body: ChapterAuthorRevision):
    return call(chapter_drafts.revise_verified_draft,report_id,draft_id,body.verification_id,body.decisions)

@router.get('/reports/{report_id}/chapter-drafts')
def chapter_draft_list(report_id: str):
    return {'drafts': call(chapter_drafts.list_drafts, report_id), 'model_calls': 0}

@router.post('/reports/{report_id}/chapter-drafts/{draft_id}/verify')
def chapter_draft_verify(report_id: str, draft_id: str, body: Request):
    return call(chapter_drafts.verify_draft, report_id, draft_id, body.model)

@router.get('/reports/{report_id}/chapter-drafts/{draft_id}/verifications')
def chapter_verifications(report_id: str, draft_id: str):
    return {'verifications': call(chapter_drafts.verifications, report_id, draft_id)}

@router.post('/reports/{report_id}/chapter-drafts')
def chapter_draft_create(report_id: str, body: ChapterDraftRequest):
    return call(chapter_drafts.generate, report_id, body.model, body.section, body.focus)

class ConfirmationRequest(BaseModel):
    model: str = Field(default='qwen3.7-flash',pattern=r'^[A-Za-z0-9_./:-]{1,100}$')
    expected_hashes: dict[str,str]
    confirmed: bool

class DispositionRequest(BaseModel):
    model: str = Field(default='qwen3.7-flash',pattern=r'^[A-Za-z0-9_./:-]{1,100}$')
    issue_ids: list[str]
    rationale: dict[str,str]

@router.post('/reports/{report_id}/review-disposition')
def review_disposition(report_id: str, body: DispositionRequest):
    return call(service.save_review_disposition,report_id,body.model,body.issue_ids,body.rationale)

@router.post('/reports/{report_id}/revision')
def revision(report_id: str, body: RevisionRequest):
    return call(service.create_revision,report_id,body.markdown,body.change_log)

@router.post('/reports/{report_id}/confirm')
def confirm(report_id: str, body: ConfirmationRequest):
    return call(service.confirm_author,report_id,body.model,body.expected_hashes,body.confirmed)

def call(fn,*args):
    try:
        return fn(*args)
    except (ValueError,OSError) as exc:
        raise HTTPException(400,str(exc)) from exc

@router.get('/reports')
def reports(model: str='qwen3.7-flash'):
    return {'reports':call(service.reports,model)}

@router.get('/reports/{report_id}/result')
def result(report_id: str, model: str='qwen3.7-flash'):
    return {'result':call(service.display_review,report_id,model)}

@router.get('/reports/{report_id}/document')
def document(report_id: str):
    _, report, _ = call(service.report_files,report_id)
    return {'markdown':report.read_text(encoding='utf-8-sig'),'model_calls':0}

@router.post('/start')
def start(request: Request):
    return call(service.start,request.report_id,request.model)

@router.get('/tasks/{task_id}')
def task(task_id: str):
    return call(service.get_task,task_id)

@router.post('/open/{kind}')
def open_folder(kind: str, request: Request):
    return call(service.open_folder,request.report_id,kind,request.model)
