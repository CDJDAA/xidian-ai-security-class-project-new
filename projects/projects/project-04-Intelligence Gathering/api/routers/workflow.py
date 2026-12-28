from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, ConfigDict, field_validator
from api.services.workflow_overview import snapshot

router=APIRouter(prefix='/workflow',tags=['workflow-overview'])

from api.services.runtime_identity import identity

@router.get('/identity')
def service_identity():
    return identity()

@router.get('/overview')
def overview():
    try:return snapshot()
    except (OSError,ValueError) as exc:raise HTTPException(400,str(exc)) from exc


from typing import Literal
from api.services import workflow_control as control

class HandoffRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    prompt: str = Field(min_length=1, max_length=12000)

    @field_validator('prompt')
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError('研究目标不能为空')
        return value

@router.post('/handoff')
def create_workflow_handoff(body: HandoffRequest):
    try: return control.create_handoff(body.prompt)
    except (OSError, ValueError) as exc: raise HTTPException(400, str(exc)) from exc

@router.get('/services')
def local_services():
    return control.services()

@router.post('/services/{tool}/start')
def start_local_service(tool: Literal['agent_ifc', 'ai_researcher', 'deeptutor']):
    try: return control.start_service(tool)
    except (OSError, ValueError) as exc: raise HTTPException(400, str(exc)) from exc

@router.post('/reference/export')
def export_reference():
    try: return control.start_export()
    except (OSError, ValueError) as exc: raise HTTPException(400, str(exc)) from exc
