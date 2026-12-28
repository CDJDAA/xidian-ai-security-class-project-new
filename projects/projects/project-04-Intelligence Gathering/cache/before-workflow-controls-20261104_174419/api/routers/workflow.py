from fastapi import APIRouter, HTTPException
from api.services.workflow_overview import snapshot

router=APIRouter(prefix='/workflow',tags=['workflow-overview'])

@router.get('/overview')
def overview():
    try:return snapshot()
    except (OSError,ValueError) as exc:raise HTTPException(400,str(exc)) from exc
