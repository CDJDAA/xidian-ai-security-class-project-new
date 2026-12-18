"""Check host and container dependencies without invoking a language model."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent


def main():
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
    if "--full" in sys.argv:
        from scripts.check_features import check
        check()
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    subprocess.run([sys.executable, "-m", "pip", "check"], check=True)

    from research_agent import run_infer_plan, run_infer_idea
    from research_agent.inno.environment.browser_env import BrowserEnv
    from research_agent.inno.environment.docker_env import DockerEnv
    from research_agent.constant import BASE_IMAGES, COMPLETION_MODEL, GPUS
    from argparse import Namespace

    subprocess.run(["docker", "info", "--format", "{{.ServerVersion}}"], check=True)
    subprocess.run(["docker", "image", "inspect", BASE_IMAGES],
                   check=True, stdout=subprocess.DEVNULL)
    args = ["docker", "run", "--rm", "--network", "none"]
    if GPUS:
        args += ["--gpus", GPUS]
    check = "import torch,torchvision; print(torch.__version__,torchvision.__version__)"
    if GPUS:
        check += "; assert torch.cuda.is_available(); print(torch.ones(3,device='cuda').sum())"
    subprocess.run(args + [BASE_IMAGES, "python", "-c", check], check=True)

    task = ROOT / "benchmark/final" / os.environ["CATEGORY"] / (os.environ["INSTANCE_ID"] + ".json")
    record = json.loads(task.read_text())
    assert os.environ["TASK_LEVEL"] in record, "Task level does not exist"

    # Run the actual entry points with a temporary workspace. The only replaced
    # operation is the flow call, which would begin model requests and experiments.
    async def stop_before_model(self, *args, **kwargs):
        print("PASS: workflow initialized before model invocation", flush=True)

    with TemporaryDirectory(prefix="p01-environment-") as temp:
        folder = Path(temp)
        (folder / "benchmark").symlink_to(ROOT / "benchmark", target_is_directory=True)
        cwd = folder / "research_agent"
        cwd.mkdir()
        previous = Path.cwd()
        try:
            os.chdir(cwd)
            for module in (run_infer_plan, run_infer_idea):
                containers, browsers = [], []
                original_init = DockerEnv.init_container
                original_browser = BrowserEnv.__init__

                def init_container(env):
                    containers.append(env.container_name)
                    return original_init(env)

                def init_browser(env, *args, **kwargs):
                    browsers.append(env)
                    return original_browser(env, *args, **kwargs)

                with socket.socket() as sock:
                    sock.bind(("127.0.0.1", 0))
                    port = sock.getsockname()[1]
                config = Namespace(
                    instance_path=str(task), task_level=os.environ["TASK_LEVEL"],
                    category=os.environ["CATEGORY"], model=COMPLETION_MODEL,
                    container_name="p01-preflight-" + str(os.getpid()),
                    workplace_name="workplace", port=port, max_iter_times=0,
                    cache_path=str(folder / "cache"),
                )
                try:
                    with patch.object(module.InnoFlow, "__call__", stop_before_model), \
                         patch.object(DockerEnv, "init_container", init_container), \
                         patch.object(BrowserEnv, "__init__", init_browser):
                        if module is run_infer_plan:
                            module.main(config, "environment check", "")
                        else:
                            module.main(config, "")
                    print("PASS:", module.__name__, flush=True)
                finally:
                    for browser in browsers:
                        browser.close()
                    for name in containers:
                        subprocess.run(["docker", "rm", "-f", name], check=False,
                                       stdout=subprocess.DEVNULL)
        finally:
            os.chdir(previous)


if __name__ == "__main__":
    main()
