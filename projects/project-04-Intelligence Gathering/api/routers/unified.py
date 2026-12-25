# -*- coding: utf-8 -*-
"""Unified API Router connecting all four AI Security course projects."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from pipeline import unified_orchestrator as orch

router = APIRouter(prefix="/unified", tags=["unified"])


class SafetyTestRequest(BaseModel):
    text: str = Field(default="", max_length=20000)


class SafeRagAskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    use_safety: bool = True
    injected_doc: str = Field(default="", max_length=10000)
    limit: int = Field(default=5, ge=1, le=8)


class ScriptPreviewRequest(BaseModel):
    preset: str = Field(default="pipeline_end2end_eval", pattern="^(pipeline_end2end_eval|rag_safety_bench|evidence_audit_bench|custom_idea)$")
    idea_title: str = Field(default="", max_length=300)
    hypothesis: str = Field(default="", max_length=2000)
    experiments_plan: str = Field(default="", max_length=3000)
    use_ai_codegen: bool = False


class RunExperimentRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    preset: str = Field(default="pipeline_end2end_eval", pattern="^(pipeline_end2end_eval|rag_safety_bench|evidence_audit_bench|custom_idea)$")
    script: str = Field(min_length=10, max_length=60000)
    idea_file: str = Field(default="", max_length=500)
    idea_idx: int = Field(default=0, ge=0)
    idea_snapshot: dict[str, Any] | None = None


class CreatePipelineRequest(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    theme: str = Field(default="", max_length=100)


class Stage2SanitizeRequest(BaseModel):
    custom_probe: str = Field(default="", max_length=10000)


class SelectIdeaRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    hypothesis: str = Field(default="", max_length=3000)
    abstract: str = Field(default="", max_length=4000)
    experiments: str = Field(default="", max_length=4000)
    related_work: str = Field(default="", max_length=4000)
    risks: str = Field(default="", max_length=3000)
    idea_file: str = Field(default="", max_length=500)
    idea_idx: int = Field(default=0, ge=0)
    source: str = Field(default="idea_studio", max_length=80)


class GeneratePaperRequest(BaseModel):
    experiment_id: str = Field(default="", max_length=120)
    custom_title: str = Field(default="", max_length=300)
    idea_snapshot: dict[str, Any] | None = None
    simulate_hallucination: bool = False


class ReverifyPaperRequest(BaseModel):
    candidate_claims_json: str = Field(min_length=2, max_length=50000)


class LlmGlobalUpdate(BaseModel):
    provider: str | None = None
    base_url: str | None = None
    model: str | None = None
    api_key: str | None = None


class LlmStageUpdate(BaseModel):
    override: bool | None = None
    provider: str | None = None
    base_url: str | None = None
    model: str | None = None
    api_key: str | None = None


class LlmConfigUpdateRequest(BaseModel):
    global_config: LlmGlobalUpdate | None = Field(default=None, alias="global")
    stages: dict[str, LlmStageUpdate] | None = None

    model_config = {"populate_by_name": True}


class LlmTestRequest(BaseModel):
    stage: str = Field(default="global", max_length=40)
    base_url: str = Field(default="", max_length=500)
    model: str = Field(default="", max_length=200)
    api_key: str | None = Field(default=None, max_length=500)


@router.get("/dashboard")
def get_dashboard() -> dict[str, Any]:
    return orch.dashboard_summary()


@router.get("/pipeline/current")
def get_current_pipeline() -> dict[str, Any]:
    return {
        "active": orch.get_or_create_active_pipeline(),
        "pipelines": orch.list_pipelines(20),
    }


@router.post("/pipelines")
def create_new_pipeline(request: CreatePipelineRequest) -> dict[str, Any]:
    created = orch.create_pipeline(name=request.name, theme=request.theme)
    return {"active": created, "pipelines": orch.list_pipelines(20)}


@router.post("/pipelines/{pipeline_id}/activate")
def activate_existing_pipeline(pipeline_id: str) -> dict[str, Any]:
    pipe = orch.activate_pipeline(pipeline_id)
    if not pipe:
        raise HTTPException(status_code=404, detail="找不到该研究课题流水线")
    return {"active": pipe, "pipelines": orch.list_pipelines(20)}


@router.post("/pipeline/sync-stage1")
def sync_stage1() -> dict[str, Any]:
    return {"active": orch.sync_pipeline_stage1()}


@router.post("/pipeline/run-stage2-sanitize")
def run_stage2_sanitize(request: Stage2SanitizeRequest | None = None) -> dict[str, Any]:
    probe = request.custom_probe if request else ""
    return {"active": orch.run_pipeline_stage2_sanitize(custom_probe=probe)}


@router.post("/pipeline/select-idea")
def select_stage3_idea(request: SelectIdeaRequest) -> dict[str, Any]:
    return {"active": orch.select_pipeline_idea(request.model_dump())}


@router.get("/llm-config")
def get_llm_config() -> dict[str, Any]:
    return orch.get_public_llm_config()


@router.put("/llm-config")
def save_llm_config(request: LlmConfigUpdateRequest) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    if request.global_config is not None:
        payload["global"] = request.global_config.model_dump(exclude_none=True)
    if request.stages is not None:
        payload["stages"] = {
            sid: st.model_dump(exclude_none=True)
            for sid, st in request.stages.items()
        }
    return orch.update_llm_config(payload)


@router.post("/llm-config/test")
def test_llm_config(request: LlmTestRequest) -> dict[str, Any]:
    return orch.test_llm_connection(
        stage=request.stage,
        base_url_override=request.base_url,
        model_override=request.model,
        api_key_override=request.api_key,
    )


@router.get("/experiments/env-status")
def get_experiment_env_status() -> dict[str, Any]:
    return orch.experiment_env_diagnostics()


@router.post("/experiments/init-bfts")
def init_bfts_environment() -> dict[str, Any]:
    return orch.init_bfts_workspace()


@router.post("/experiments/import-bfts/{task_id}")
def import_bfts_experiment(task_id: str) -> dict[str, Any]:
    try:
        return orch.import_bfts_task_as_experiment(task_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/safety/cases")
def get_p03_cases() -> dict[str, Any]:
    return orch.load_p03_benchmark_info()


@router.post("/safety/test")
def test_prompt_safety(request: SafetyTestRequest) -> dict[str, Any]:
    return orch.inspect_prompt_safety(request.text)


@router.post("/safety/audit-kb")
def audit_kb_safety() -> dict[str, Any]:
    return orch.audit_knowledge_base_safety()


@router.post("/rag/ask")
def rag_ask(request: SafeRagAskRequest) -> dict[str, Any]:
    return orch.safe_rag_qa(
        question=request.question,
        use_safety=request.use_safety,
        injected_doc=request.injected_doc,
        limit=request.limit,
    )


@router.get("/experiments/presets")
def get_experiment_presets() -> dict[str, Any]:
    return {"presets": orch.list_experiment_presets()}


@router.post("/experiments/script-preview")
def preview_experiment_script(request: ScriptPreviewRequest) -> dict[str, Any]:
    return orch.build_experiment_script(
        preset=request.preset,
        idea_title=request.idea_title,
        hypothesis=request.hypothesis,
        experiments_plan=request.experiments_plan,
        use_ai_codegen=request.use_ai_codegen,
    )


@router.post("/experiments/run")
def run_experiment(request: RunExperimentRequest) -> dict[str, Any]:
    return orch.start_experiment_run(
        title=request.title,
        preset=request.preset,
        script=request.script,
        idea_file=request.idea_file,
        idea_idx=request.idea_idx,
        idea_snapshot=request.idea_snapshot,
    )


@router.get("/experiments")
def list_experiments() -> dict[str, Any]:
    return {"experiments": orch.list_experiments(50)}


@router.get("/experiments/{exp_id}")
def get_experiment(exp_id: str) -> dict[str, Any]:
    item = orch.get_experiment(exp_id)
    if not item:
        raise HTTPException(status_code=404, detail="找不到该实验记录")
    return {**item, "log": orch.read_experiment_log(exp_id)}


@router.delete("/experiments/{exp_id}")
def remove_experiment(exp_id: str) -> dict[str, Any]:
    if not orch.delete_experiment(exp_id):
        raise HTTPException(status_code=404, detail="找不到该实验记录")
    return {"deleted": True, "id": exp_id}


@router.post("/papers/generate")
def generate_paper(request: GeneratePaperRequest) -> dict[str, Any]:
    return orch.generate_verified_paper(
        experiment_id=request.experiment_id,
        custom_title=request.custom_title,
        idea_snapshot=request.idea_snapshot,
        simulate_hallucination=request.simulate_hallucination,
    )


@router.get("/papers")
def list_papers() -> dict[str, Any]:
    return {"papers": orch.list_papers(50)}


@router.get("/papers/{paper_id}")
def get_paper(paper_id: str) -> dict[str, Any]:
    item = orch.get_paper(paper_id)
    if not item:
        raise HTTPException(status_code=404, detail="找不到该论文记录")
    return item


@router.post("/papers/{paper_id}/audit")
def reverify_paper(paper_id: str, request: ReverifyPaperRequest) -> dict[str, Any]:
    updated = orch.reverify_paper_claims(paper_id, request.candidate_claims_json)
    if not updated:
        raise HTTPException(status_code=404, detail="找不到该论文记录")
    return updated


@router.get("/papers/{paper_id}/download/{kind}")
def download_paper_artifact(paper_id: str, kind: str) -> FileResponse:
    paper = orch.get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="找不到该论文记录")
    out_dir = Path(str(paper.get("output_dir") or ""))
    mapping = {
        "tex": ("paper.tex", "application/x-tex"),
        "md": ("paper.md", "text/markdown; charset=utf-8"),
        "audit": ("result_evidence_audit.json", "application/json"),
        "evidence": ("result_evidence.json", "application/json"),
    }
    if kind not in mapping:
        raise HTTPException(status_code=400, detail="不支持的下载类型")
    filename, media_type = mapping[kind]
    file_path = out_dir / filename
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail=f"找不到产物文件：{filename}")
    return FileResponse(path=str(file_path), filename=f"{paper_id}_{filename}", media_type=media_type)


@router.delete("/papers/{paper_id}")
def remove_paper(paper_id: str) -> dict[str, Any]:
    if not orch.delete_paper(paper_id):
        raise HTTPException(status_code=404, detail="找不到该论文记录")
    return {"deleted": True, "id": paper_id}
