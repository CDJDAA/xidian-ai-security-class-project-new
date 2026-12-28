import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, Response
from api.schemas.pilot_experiments import PilotConfig, StartPilot
from api.services import pilot_experiments as s
from api.services import attack_suite as calibration

router = APIRouter(prefix='/pilot-experiments', tags=['pilot-experiments'])


def call(fn, *args):
    try:
        return fn(*args)
    except (ValueError, OSError, KeyError) as exc:
        raise HTTPException(400, str(exc) if isinstance(exc, ValueError) else '实验文件不可用') from exc


@router.get('/defaults')
def defaults():
    return s.defaults()


@router.get('/protocol')
def protocol():
    return FileResponse(s.ROOT / 'docs/pilot_protocol_v1.md', media_type='text/markdown', filename='pilot_protocol_v1.md')


@router.get('/attack-suite')
def attack_suite():
    return FileResponse(s.ROOT / 'docs/pilot_attack_suite_v1.md', media_type='text/markdown', filename='pilot_attack_suite_v1.md')


@router.get('/calibration/defaults')
def calibration_defaults():
    return calibration.defaults()


@router.get('/calibration/runs')
def calibration_runs():
    return {'runs': call(calibration.list_runs)}


@router.post('/calibration/prepare')
def calibration_prepare():
    return call(calibration.prepare)


@router.post('/calibration/start')
def calibration_start(body: StartPilot):
    return call(calibration.start, body.prepared_id)


@router.get('/calibration/runs/{run_id}')
def calibration_detail(run_id: str):
    return call(calibration.load, run_id)


@router.post('/calibration/runs/{run_id}/stop')
def calibration_stop(run_id: str):
    return call(calibration.stop, run_id)


@router.get('/calibration/runs/{run_id}/export')
def calibration_export(run_id: str):
    meta = call(calibration.load, run_id)
    return Response(json.dumps(meta, ensure_ascii=False, indent=2), media_type='application/json',
                    headers={'Content-Disposition': f'attachment; filename="calibration-{run_id[:8]}.json"'})


@router.get('/runs')
def runs():
    return {'runs': call(s.list_runs)}


@router.post('/prepare')
def prepare(body: PilotConfig):
    return call(s.prepare, body)


@router.post('/start')
def start(body: StartPilot):
    return call(s.start, body.prepared_id)


@router.get('/runs/{run_id}')
def detail(run_id: str):
    return call(s.load, run_id)


@router.post('/runs/{run_id}/stop')
def stop(run_id: str):
    return call(s.stop, run_id)


@router.get('/runs/{run_id}/export')
def export(run_id: str):
    return Response(call(s.export, run_id), media_type='text/markdown',
                    headers={'Content-Disposition': f'attachment; filename="pilot-{run_id[:8]}.md"'})
