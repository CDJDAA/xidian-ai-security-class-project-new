"""Fixed local launchers. Launching a UI never submits a model task."""
import ctypes
from ctypes import wintypes
import json
import hashlib
import math
import re
import os
from pathlib import Path
import subprocess
import threading
from datetime import datetime, timezone
from uuid import uuid4

import requests
from dotenv import dotenv_values
from api.services.paper_discovery import project_root

ROOT = Path(__file__).resolve().parents[2]
LOCK = threading.RLock()
PROCESSES = {}
ACTIVE_EXPORT = None
RESEARCHER_URL = 'http://127.0.0.1:7039'
DEEPTUTOR_STARTING_UNTIL = 0.0
DEEPTUTOR_FRONTEND_PORT = 3782


def cache():
    path = ROOT / 'cache/workflow_controls'
    path.mkdir(parents=True, exist_ok=True)
    return path


def now():
    return datetime.now(timezone.utc).isoformat()


def create_handoff(prompt: str) -> dict:
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 12000:
        raise ValueError('研究目标不能为空且不得超过 12000 字符。')
    from api.services.workflow_overview import snapshot
    overview = snapshot()
    reference_info = overview.get('reference') or {}
    if overview.get('warnings'):
        raise ValueError('流程总览存在错误：' + '；'.join(overview['warnings']))
    if reference_info.get('status') != 'current':
        raise ValueError('当前 Reference 尚未同步或校验失败，请先更新 Reference。')
    reference_path = Path(reference_info.get('path', '')).resolve(strict=True)
    vault_root = project_root().parent.resolve(strict=True)
    if not reference_path.is_relative_to(vault_root):
        raise ValueError('Reference 路径不在允许的 Obsidian Vault 内。')
    if not reference_path.is_file() or reference_path.stat().st_size <= 0 or reference_path.stat().st_size > 2_000_000:
        raise ValueError('Reference 文件不存在、为空或超过 2 MB。')
    reference = reference_path.read_text(encoding='utf-8-sig')
    if not reference.strip() or hashlib.sha256(reference.encode('utf-8')).hexdigest() != reference_info.get('sha256'):
        raise ValueError('Reference 为空或校验期间发生变化，请重新同步。')
    researcher_root = config('ai_researcher')[0]
    directory = researcher_root / 'cache' / 'workflow_handoffs'
    directory.mkdir(parents=True, exist_ok=True)
    with LOCK:
        current_time = datetime.now(timezone.utc).timestamp()
        for old_path in directory.glob('*.json'):
            try:
                if old_path.is_symlink() or not old_path.is_file() or old_path.stat().st_size > 2_100_000:
                    continue
                old = json.loads(old_path.read_text(encoding='utf-8'))
                if (isinstance(old, dict) and re.fullmatch(r'[a-f0-9]{32}', old_path.stem)
                        and old.get('token') == old_path.stem and isinstance(old.get('prompt'), str)
                        and isinstance(old.get('reference'), str) and type(old.get('expires_at')) in (int, float)
                        and math.isfinite(old['expires_at']) and old['expires_at'] < current_time):
                    old_path.unlink()
            except (OSError, ValueError, TypeError):
                continue
        token = uuid4().hex
        payload = {'token': token, 'prompt': prompt.strip(), 'reference': reference,
                   'created_at': current_time, 'expires_at': current_time + 600}
        target = directory / f'{token}.json'
        temporary = directory / f'.{token}.tmp'
        temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
        temporary.replace(target)
    return {'url': f'{RESEARCHER_URL}/?workflow_handoff={token}', 'reference_chars': len(reference),
            'expires_in_seconds': 600, 'mode': 'Obsidian Evidence-Grounded Ideation', 'auto_run': False}


def reference_environment(root):
    """Use the same real vault as 04's inventory, never its example vault."""
    env = {k: v for k, v in os.environ.items() if not k.startswith('OBSIDIAN_')}
    env.update({k: v for k, v in dotenv_values(root / '.env').items()
                if k.startswith('OBSIDIAN_') and v is not None})
    agent = project_root()
    relative = agent.name
    env.update(OBSIDIAN_VAULT_PATH=str(agent.parent),
        OBSIDIAN_SOURCE_DIRS=f'{relative}/10_Papers,{relative}/20_Themes',
        OBSIDIAN_REFERENCE_OUTPUT_DIR=f'{relative}/30_Projects/AI-Researcher/References',
        PYTHONUTF8='1', PYTHONIOENCODING='utf-8')
    return env


def config(tool):
    if tool == 'deeptutor':
        configured_root = os.getenv('WORKFLOW_DEEPTUTOR_ROOT')
        candidates = [Path(configured_root)] if configured_root else [ROOT.parent / 'project-03-deeptutor']
        if not configured_root:
            agent_python = Path(os.getenv('WORKFLOW_AGENT_IFC_PYTHON',
                r'D:\SecurityAi\xidian-ai-security-class-project-new\projects\project-03-deeptutor\.venv\Scripts\python.exe'))
            candidates.append(agent_python.parent.parent.parent)
        root = next((candidate.resolve() for candidate in candidates
                     if (candidate / '.venv' / 'Scripts' / 'python.exe').is_file()
                     and (candidate / 'deeptutor_cli' / 'main.py').is_file()), candidates[0].resolve())
        python = root / '.venv' / 'Scripts' / 'python.exe'
        required = [root / 'deeptutor_cli' / 'main.py']
        args = [str(python), '-m', 'deeptutor_cli.main', 'start', '--home', str(root), '--no-browser', '--detach']
    elif tool == 'agent_ifc':
        root = Path(os.getenv('WORKFLOW_AGENT_IFC_WORKSPACE', r'C:\Users\lishuwen\Documents\Codex\2026-10-10\wo-x'))
        python = Path(os.getenv('WORKFLOW_AGENT_IFC_PYTHON', r'D:\SecurityAi\xidian-ai-security-class-project-new\projects\project-03-deeptutor\.venv\Scripts\python.exe'))
        required = [root / 'agent_ifc/__main__.py', root / 'agent-ifc.json']
        args = [str(python), '-m', 'agent_ifc', '--config', str(root / 'agent-ifc.json')]
    elif tool in ('ai_researcher', 'reference'):
        root = ROOT.parent / 'project-01-ai-researcher'
        python = root / '.venv/Scripts/python.exe'
        script = root / ('web_ai_researcher.py' if tool == 'ai_researcher' else 'export_obsidian_reference.py')
        required = [script]
        args = [str(python), str(script)]
    else:
        raise ValueError('未知的流程入口')
    missing = [str(p) for p in [python, *required] if not p.is_file()]
    return root, args, missing


def launch_gui(args, root, env, log):
    if os.name == 'nt':
        from api.services.interactive_process import launch
        return launch(args, root, env, log)
    return subprocess.Popen(args, cwd=root, env=env, stdin=subprocess.DEVNULL,
        stdout=log, stderr=subprocess.STDOUT)


def focus_window(user, hwnd):
    """Return whether the requested window actually became the foreground window."""
    user.ShowWindow(hwnd, 9)
    user.BringWindowToTop(hwnd)
    user.SetForegroundWindow(hwnd)
    if user.GetForegroundWindow() == hwnd:
        return True
    # Windows restricts background apps from changing the foreground window.
    current = ctypes.windll.kernel32.GetCurrentThreadId()
    foreground = user.GetForegroundWindow()
    thread = user.GetWindowThreadProcessId(foreground, None) if foreground else 0
    attached = bool(thread and thread != current and user.AttachThreadInput(current, thread, True))
    try:
        user.BringWindowToTop(hwnd)
        user.SetForegroundWindow(hwnd)
    finally:
        if attached:
            user.AttachThreadInput(current, thread, False)
    focused = user.GetForegroundWindow() == hwnd
    if not focused:
        user.FlashWindow(hwnd, True)
    return focused


def agent_window(focus=False):
    """Find an already visible review window, including one opened outside 04."""
    if os.name != 'nt':
        return False
    user = ctypes.windll.user32
    # HWND is pointer-sized on 64-bit Windows. Default ctypes int truncates it.
    user.GetForegroundWindow.restype = wintypes.HWND
    for name in ('IsWindowVisible', 'ShowWindow', 'BringWindowToTop', 'SetForegroundWindow', 'FlashWindow'):
        getattr(user, name).argtypes = [wintypes.HWND] + ([ctypes.c_int] if name in ('ShowWindow', 'FlashWindow') else [])
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user.OpenDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    user.OpenDesktopW.restype = wintypes.HANDLE
    user.CloseDesktop.argtypes = [wintypes.HANDLE]
    found = []
    callback_type = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
    def visit(hwnd, _):
        if user.IsWindowVisible(ctypes.c_void_p(hwnd)):
            title = ctypes.create_unicode_buffer(512)
            user.GetWindowTextW(ctypes.c_void_p(hwnd), title, 512)
            window_class = ctypes.create_unicode_buffer(128)
            user.GetClassNameW(ctypes.c_void_p(hwnd), window_class, 128)
            if title.value == 'Agent-IFC · 单篇论文阅读与审核' and window_class.value == 'TkTopLevel':
                found.append(hwnd)
        return True
    # The API may itself live on CodexSandboxDesktop. Enumerating its own
    # desktop falsely reports a GUI that the user cannot see or Alt+Tab to.
    desktop = user.OpenDesktopW('Default', 0, False, 1)  # DESKTOP_READOBJECTS
    if not desktop:
        return False
    user.EnumDesktopWindows.argtypes = [wintypes.HANDLE, callback_type, wintypes.LPARAM]
    try:
        if not user.EnumDesktopWindows(desktop, callback_type(visit), 0):
            return False
    finally:
        user.CloseDesktop(desktop)
    if found and focus:
        return focus_window(user, found[-1])
    return bool(found)


def researcher_health():
    session = requests.Session()
    session.trust_env = False
    try:
        response = session.get(RESEARCHER_URL + '/config', timeout=1.5)
        value = response.json()
        if response.ok and isinstance(value, dict) and 'components' in value and 'ai-researcher' in json.dumps(value).lower():
            return 'ready'
        return 'port_conflict'
    except requests.ConnectionError:
        return 'stopped'
    except (requests.RequestException, ValueError):
        return 'unresponsive'
    finally:
        session.close()


def service_status(tool):
    _, _, missing = config(tool)
    process = PROCESSES.get(tool)
    alive = process is not None and process.poll() is None
    if tool == 'agent_ifc':
        state = 'ready' if agent_window() else ('starting' if alive else 'stopped')
    elif tool == 'deeptutor':
        state = deeptutor_health()
        if state == 'stopped' and (alive or datetime.now().timestamp() < DEEPTUTOR_STARTING_UNTIL):
            state = 'starting'
    else:
        state = researcher_health()
        if state == 'stopped' and alive:
            state = 'starting'
    if state == 'stopped' and process is not None:
        state = 'exited'
    log = cache() / (tool + '.log')
    url = (f'http://127.0.0.1:{DEEPTUTOR_FRONTEND_PORT}' if tool == 'deeptutor' and state == 'ready'
           else RESEARCHER_URL if tool == 'ai_researcher' and state == 'ready' else None)
    return {'id': tool, 'status': state, 'configured': not missing, 'missing': missing,
            'url': url,
            'log': log.read_text(encoding='utf-8', errors='replace')[-8000:] if log.is_file() else '',
            'exit_code': process.poll() if process is not None else None}


def services():
    return {'services': [service_status(t) for t in ('agent_ifc', 'ai_researcher', 'deeptutor')],
            'reference': export_status(), 'model_calls': 0}


def deeptutor_health():
    global DEEPTUTOR_FRONTEND_PORT
    root, _, missing = config('deeptutor')
    if missing:
        return 'stopped'
    settings = root / 'data' / 'user' / 'settings' / 'system.json'
    backend_port = 8001
    frontend_port = 3782
    try:
        values = json.loads(settings.read_text(encoding='utf-8')) if settings.is_file() else {}
        backend_port = int(values.get('backend_port') or backend_port)
        frontend_port = int(values.get('frontend_port') or frontend_port)
    except (OSError, ValueError, TypeError):
        pass
    DEEPTUTOR_FRONTEND_PORT = frontend_port
    session = requests.Session()
    session.trust_env = False
    try:
        response = session.get(f'http://127.0.0.1:{backend_port}/openapi.json', timeout=1.5)
        if response.ok and 'deeptutor' in response.text.lower():
            return 'ready'
        if response.status_code < 500:
            return 'port_conflict'
        return 'unresponsive'
    except requests.ConnectionError:
        return 'stopped'
    except requests.RequestException:
        return 'unresponsive'
    finally:
        session.close()


def start_service(tool):
    global DEEPTUTOR_STARTING_UNTIL
    if tool not in ('agent_ifc', 'ai_researcher', 'deeptutor'):
        raise ValueError('未知的服务')
    with LOCK:
        status = service_status(tool)
        if status['status'] in ('ready', 'starting'):
            if tool == 'agent_ifc' and status['status'] == 'ready':
                focused = agent_window(focus=True)
                return {**status, 'reused': True, 'focused': focused,
                    'message': '已有阅读窗口已切到前台，无需新建。' if focused else
                        '检测到已有阅读窗口，但 Windows 未允许切到前台。请按 Alt+Tab 选择「Agent-IFC · 单篇论文阅读与审核」，或点击任务栏中闪烁的 Python 窗口。'}
            return {**status, 'reused': True}
        if status['status'] in ('port_conflict', 'unresponsive'):
            port = '7039' if tool == 'ai_researcher' else '8001'
            raise ValueError(f'{port} 端口有其他服务或未响应，请先检查原服务。04 不会停止已有进程。')
        root, args, missing = config(tool)
        if missing:
            raise ValueError('启动文件不存在：' + '；'.join(missing))
        env = {**os.environ, 'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8'}
        if tool == 'deeptutor':
            env['DEEPTUTOR_HOME'] = str(root)
        with (cache() / (tool + '.log')).open('w', encoding='utf-8') as log:
            if tool == 'agent_ifc':
                PROCESSES[tool] = launch_gui(args, root, env, log)
            else:
                PROCESSES[tool] = subprocess.Popen(args, cwd=root, env=env, stdin=subprocess.DEVNULL,
                    stdout=log, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if tool == 'deeptutor':
            DEEPTUTOR_STARTING_UNTIL = datetime.now().timestamp() + 90
        return {'id': tool, 'status': 'starting', 'reused': False, 'model_calls': 0}


def save_export(value):
    path = cache() / 'reference.json'
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
    temporary.replace(path)


def export_status():
    with LOCK:
        path = cache() / 'reference.json'
        if not path.is_file():
            return None
        value = json.loads(path.read_text(encoding='utf-8'))
        if value['status'] == 'running' and ACTIVE_EXPORT != value['id']:
            value.update(status='interrupted', finished_at=now(), error='04 已重启，上次任务状态未知；请刷新流程状态后手动重试。')
            save_export(value)
        log = cache() / (value['id'] + '.log')
        value['log'] = log.read_text(encoding='utf-8', errors='replace')[-16000:] if log.is_file() else ''
        return value


def export_worker(task, root, args):
    global ACTIVE_EXPORT
    try:
        with (cache() / (task['id'] + '.log')).open('w', encoding='utf-8') as log:
            result = subprocess.run(args, cwd=root, stdin=subprocess.DEVNULL, stdout=log,
                stderr=subprocess.STDOUT, timeout=180,
                env=reference_environment(root),
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        task.update(status='completed' if result.returncode == 0 else 'failed', exit_code=result.returncode)
    except Exception as exc:
        task.update(status='failed', error=str(exc))
    finally:
        with LOCK:
            task['finished_at'] = now()
            save_export(task)
            ACTIVE_EXPORT = None


def start_export():
    global ACTIVE_EXPORT
    with LOCK:
        current = export_status()
        if current and current['status'] == 'running':
            return {**current, 'reused': True}
        root, args, missing = config('reference')
        if missing:
            raise ValueError('导出文件不存在：' + '；'.join(missing))
        task = {'id': 'reference_' + uuid4().hex, 'status': 'running', 'started_at': now(), 'model_calls': 0}
        ACTIVE_EXPORT = task['id']
        save_export(task)
        threading.Thread(target=export_worker, args=(task.copy(), root, args), daemon=True).start()
        return task
