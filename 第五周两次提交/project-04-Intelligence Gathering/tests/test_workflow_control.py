import json
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from api.services import workflow_control as s
from api.routers.workflow import router
REAL_HEALTH = s.researcher_health
REAL_REFERENCE_ENV = s.reference_environment
REAL_CONFIG = s.config


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(s, 'ROOT', tmp_path)
    monkeypatch.setattr(s, 'PROCESSES', {})
    monkeypatch.setattr(s, 'ACTIVE_EXPORT', None)
    monkeypatch.setattr(s, 'DEEPTUTOR_STARTING_UNTIL', 0.0)
    monkeypatch.setattr(s, 'config', lambda tool: (tmp_path, ['python', tool + '.py'], []))
    monkeypatch.setattr(s, 'agent_window', Mock(return_value=False))
    monkeypatch.setattr(s, 'researcher_health', lambda: 'stopped')
    monkeypatch.setattr(s, 'reference_environment', lambda root: {'PYTHONUTF8': '1'})
    return tmp_path


def test_get_and_routes_do_not_launch(setup, monkeypatch):
    launch = Mock(side_effect=AssertionError('GET must not launch'))
    monkeypatch.setattr(s.subprocess, 'Popen', launch)
    app = FastAPI(); app.include_router(router, prefix='/api')
    client = TestClient(app)
    assert client.get('/api/workflow/services').json()['model_calls'] == 0
    assert client.post('/api/workflow/services/unknown/start').status_code == 422
    assert not launch.called


def test_existing_service_is_reused(setup, monkeypatch):
    monkeypatch.setattr(s, 'researcher_health', lambda: 'ready')
    launch = Mock(); monkeypatch.setattr(s.subprocess, 'Popen', launch)
    result = s.start_service('ai_researcher')
    assert result['reused'] and result['url'].endswith('7039')
    assert not launch.called


def test_deeptutor_config_uses_explicit_root(setup, monkeypatch):
    root = setup / 'deeptutor'
    python = root / '.venv' / 'Scripts' / 'python.exe'
    entry = root / 'deeptutor_cli' / 'main.py'
    python.parent.mkdir(parents=True)
    python.touch()
    entry.parent.mkdir(parents=True)
    entry.touch()
    monkeypatch.setenv('WORKFLOW_DEEPTUTOR_ROOT', str(root))
    resolved, args, missing = REAL_CONFIG('deeptutor')
    assert resolved == root.resolve()
    assert not missing
    assert args == [str(python), '-m', 'deeptutor_cli.main', 'start', '--home', str(root), '--no-browser', '--detach']


def test_start_deeptutor_sets_runtime_home_and_reuses(setup, monkeypatch):
    monkeypatch.setattr(s, 'config', lambda tool: (setup, ['python', '-m', 'deeptutor_cli.main'], []))
    monkeypatch.setattr(s, 'deeptutor_health', lambda: 'stopped')
    process = Mock(); process.poll.return_value = None
    launch = Mock(return_value=process)
    monkeypatch.setattr(s.subprocess, 'Popen', launch)
    result = s.start_service('deeptutor')
    assert result['status'] == 'starting' and not result['reused']
    assert launch.call_args.kwargs['cwd'] == setup
    assert launch.call_args.kwargs['env']['DEEPTUTOR_HOME'] == str(setup)
    assert s.start_service('deeptutor')['reused']
    assert launch.call_count == 1


def test_launch_once_and_fixed_arguments(setup, monkeypatch):
    process = Mock(); process.poll.return_value = None
    launch = Mock(return_value=process); monkeypatch.setattr(s, 'launch_gui', launch)
    assert not s.start_service('agent_ifc')['reused']
    assert s.start_service('agent_ifc')['reused']
    assert launch.call_count == 1
    assert launch.call_args.args[0] == ['python', 'agent_ifc.py']
    assert launch.call_args.args[1] == setup


def test_existing_window_is_focused(setup):
    s.agent_window.return_value = True
    result = s.start_service('agent_ifc')
    assert result['reused'] and result['focused']
    s.agent_window.assert_called_with(focus=True)


def test_focus_failure_does_not_report_success_or_spawn_duplicate(setup, monkeypatch):
    s.agent_window.side_effect = [True, False]
    launch = Mock(); monkeypatch.setattr(s.subprocess, 'Popen', launch)
    result = s.start_service('agent_ifc')
    assert result['focused'] is False
    assert 'Alt+Tab' in result['message']
    assert not launch.called


def test_focus_success_verifies_foreground(setup):
    user = Mock(); user.GetForegroundWindow.return_value = 123
    assert s.focus_window(user, 123)
    user.ShowWindow.assert_called_with(123, 9)
    user.SetForegroundWindow.assert_called_with(123)
    assert not user.AttachThreadInput.called


@pytest.mark.parametrize('state', ['port_conflict', 'unresponsive'])
def test_port_conflict_never_restarts_service(setup, monkeypatch, state):
    monkeypatch.setattr(s, 'researcher_health', lambda: state)
    launch = Mock(); monkeypatch.setattr(s.subprocess, 'Popen', launch)
    with pytest.raises(ValueError, match='7039'):
        s.start_service('ai_researcher')
    assert not launch.called


def test_missing_files_are_actionable(setup, monkeypatch):
    monkeypatch.setattr(s, 'config', lambda tool: (setup, [], ['missing.exe']))
    with pytest.raises(ValueError, match='missing.exe'):
        s.start_service('agent_ifc')


def test_export_persists_success_and_log(setup, monkeypatch):
    task = {'id': 'reference_test', 'status': 'running'}
    def run(*args, **kwargs):
        kwargs['stdout'].write('Selected: 7\nReference: evidence.md\n')
        return Mock(returncode=0)
    monkeypatch.setattr(s.subprocess, 'run', run)
    s.export_worker(task, setup, ['python', 'export.py'])
    result = s.export_status()
    assert result['status'] == 'completed'
    assert 'Selected: 7' in result['log']
    assert result['finished_at']


def test_export_failure_never_retries(setup, monkeypatch):
    run = Mock(side_effect=TimeoutError('timed out'))
    monkeypatch.setattr(s.subprocess, 'run', run)
    s.export_worker({'id': 'reference_test', 'status': 'running'}, setup, ['python'])
    assert s.export_status()['status'] == 'failed'
    assert run.call_count == 1


def test_duplicate_export_reuses_task(setup, monkeypatch):
    thread = Mock(); monkeypatch.setattr(s.threading, 'Thread', thread)
    first = s.start_export()
    second = s.start_export()
    assert first['id'] == second['id'] and second['reused']
    assert thread.call_count == 1


def test_restart_marks_task_interrupted(setup):
    s.save_export({'id': 'reference_old', 'status': 'running'})
    assert s.export_status()['status'] == 'interrupted'
    assert json.loads((s.cache() / 'reference.json').read_text(encoding='utf-8'))['status'] == 'interrupted'


def test_health_ignores_proxy_and_detects_wrong_app(setup, monkeypatch):
    session = Mock(); session.get.return_value.ok = True
    monkeypatch.setattr(s.requests, 'Session', lambda: session)
    session.get.return_value.json.return_value = {'components': [], 'title': 'AI-Researcher'}
    assert REAL_HEALTH() == 'ready'
    assert session.trust_env is False
    session.get.return_value.json.return_value = {'title': 'Other service'}
    assert REAL_HEALTH() == 'port_conflict'


def test_reference_ignores_parent_example_vault(setup, monkeypatch):
    agent = setup / 'real_vault/Agent-IFC'
    monkeypatch.setattr(s, 'project_root', lambda: agent)
    monkeypatch.setenv('OBSIDIAN_VAULT_PATH', 'knowledge/academic')
    monkeypatch.setenv('OBSIDIAN_SOURCE_DIRS', 'wrong/example')
    monkeypatch.setenv('OBSIDIAN_REFERENCE_OUTPUT_DIR', 'wrong/output')
    (setup / '.env').write_text('OBSIDIAN_ALLOWED_STATUSES=reviewed,published\n', encoding='utf-8')
    env = REAL_REFERENCE_ENV(setup)
    assert env['OBSIDIAN_VAULT_PATH'] == str(agent.parent)
    assert env['OBSIDIAN_SOURCE_DIRS'] == 'Agent-IFC/10_Papers,Agent-IFC/20_Themes'
    assert env['OBSIDIAN_REFERENCE_OUTPUT_DIR'] == 'Agent-IFC/30_Projects/AI-Researcher/References'
    assert env['OBSIDIAN_ALLOWED_STATUSES'] == 'reviewed,published'
    assert s.os.environ['OBSIDIAN_VAULT_PATH'] == 'knowledge/academic'
