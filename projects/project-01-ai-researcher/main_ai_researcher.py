import argparse
import os
import asyncio
from contextlib import chdir
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock

from dotenv import load_dotenv


PROJECT = Path(__file__).resolve().parent
OFFLINE_REVIEW = "Matched-Budget Paper Review (Offline)"
_run_lock = Lock()


def _review_paper():
    """Run the repository's existing offline checks in an isolated output folder."""
    workflow = PROJECT.parents[1] / "research" / "matched-budget" / "run.py"
    if not workflow.is_file():
        raise RuntimeError("未找到 research/matched-budget/run.py，请从完整仓库运行。")
    with TemporaryDirectory(prefix="paper-review-") as output:
        result = subprocess.run(
            [sys.executable, str(workflow), "--output", output],
            cwd=workflow.parent, capture_output=True, text=True, timeout=1000,
        )
        if result.returncode:
            detail = result.stderr.strip().splitlines()
            cause = next((line for line in detail if line.startswith(
                ("FileNotFoundError:", "ModuleNotFoundError:", "ValueError:"))),
                detail[-1] if detail else "请检查四个环境和本地论文、实验数据。")
            raise RuntimeError(f"论文核对失败，{cause}")
        return (Path(output) / "audit.md").read_text(encoding="utf-8")


def get_args_research():
    parser = argparse.ArgumentParser()
    parser.add_argument("--instance_path", type=str, default="benchmark/gnn.json")
    parser.add_argument('--container_name', type=str, default='paper_eval')
    parser.add_argument("--task_level", type=str, default="task1")
    parser.add_argument("--model", type=str, default="gpt-4o-2024-08-06")
    parser.add_argument("--workplace_name", type=str, default="workplace")
    parser.add_argument("--cache_path", type=str, default="cache")
    parser.add_argument("--port", type=int, default=12345)
    parser.add_argument("--max_iter_times", type=int, default=0)
    parser.add_argument("--category", type=str, default="recommendation")
    return parser.parse_args([])


def main_ai_researcher(input, reference, mode):
    # The upstream workflows use relative paths. Never leave the web server
    # in research_agent/ or silently skip a retry after an import failure.
    if not _run_lock.acquire(blocking=False):
        raise RuntimeError("已有任务正在运行，请稍后再试。")
    try:
        if mode == OFFLINE_REVIEW:
            return _review_paper()
        load_dotenv(PROJECT / ".env")
        if mode == "Paper Generation Agent":
            from paper_agent import writing
            return asyncio.run(writing.writing(os.getenv("CATEGORY"), os.getenv("INSTANCE_ID")))
        if mode not in ("Detailed Idea Description", "Reference-Based Ideation"):
            raise ValueError(f"Unknown mode: {mode}")
        if not shutil.which("docker"):
            raise RuntimeError(
                "该模式需要 Docker 和完整科研依赖（python -m pip install -e .）。"
                f"本机未找到 docker。核对现有论文请选择 {OFFLINE_REVIEW}。"
            )

        with chdir(PROJECT / "research_agent"):
            from research_agent.constant import COMPLETION_MODEL
            args = get_args_research()
            args.category = os.getenv("CATEGORY")
            args.instance_path = f"../benchmark/final/{args.category}/{os.getenv('INSTANCE_ID')}.json"
            args.task_level = os.getenv("TASK_LEVEL")
            args.model = COMPLETION_MODEL
            args.container_name = os.getenv("CONTAINER_NAME")
            args.workplace_name = os.getenv("WORKPLACE_NAME")
            args.cache_path = os.getenv("CACHE_PATH")
            args.port = int(os.getenv("PORT"))
            args.max_iter_times = int(os.getenv("MAX_ITER_TIMES"))

            if mode == "Detailed Idea Description":
                from research_agent import run_infer_plan
                return run_infer_plan.main(args, input, reference)
            from research_agent import run_infer_idea
            return run_infer_idea.main(args, reference)
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            f"科研代理缺少 {exc.name}。请在项目 01 目录用当前环境执行 "
            "python -m pip install -e .，然后重启网页。"
        ) from exc
    finally:
        _run_lock.release()
