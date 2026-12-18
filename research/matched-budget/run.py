"""Run the matched-budget review in four independent Python environments."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
PROJECTS = ROOT / "projects"
DATA = ROOT.parent / "current"
DEFAULT_LAB = PROJECTS / "project-05-transfer-budget-lab"
if not (DEFAULT_LAB / "examples/completed_run").is_dir():
    DEFAULT_LAB = DATA / "transfer-budget-lab/fulllab/transfer-budget-lab"
MODULES = {4: "pipeline.literature", 3: "deeptutor.matched_budget",
           2: "ai_scientist.budget", 1: "paper_agent.audit"}


def build_pdfs(paper, output):
    work = output / "tex"
    work.mkdir()
    for name in ("main.tex", "main_zh.tex", "references.bib"):
        shutil.copy2(paper / name, work / name)
    for name in ("figures", "tables"):
        shutil.copytree(paper / name, work / name)
    env = os.environ.copy()
    local = ROOT.parent / ".venvs/matched-tex/bin/x86_64-linux"
    if local.is_dir():
        env["PATH"] = str(local) + os.pathsep + env["PATH"]
    for stem, engine in (("main", "-pdf"), ("main_zh", "-xelatex")):
        log = work / (stem + ".build.log")
        with log.open("w") as stream:
            subprocess.run(["latexmk", engine, "-interaction=nonstopmode", "-halt-on-error",
                            stem + ".tex"], cwd=work, env=env, stdout=stream,
                           stderr=subprocess.STDOUT, check=True)
        report = (work / (stem + ".log")).read_text(errors="replace")
        if "undefined references" in report or "undefined citations" in report or "Missing character:" in report:
            raise ValueError(f"Check references and fonts in {stem}.log")
        print((work / (stem + ".pdf")).resolve(strict=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper", type=Path, default=DATA / "ourpapers")
    parser.add_argument("--pdf-dir", type=Path, default=DATA / "paperandppts")
    parser.add_argument("--lab", type=Path, default=DEFAULT_LAB)
    parser.add_argument("--envs", type=Path, default=Path.home() / "miniforge3/envs")
    parser.add_argument("--output", type=Path, default=DATA / "matched-budget-results")
    parser.add_argument("--online", action="store_true", help="Use the configured text models")
    parser.add_argument("--compile", action="store_true", help="Build both PDFs with latexmk")
    args = parser.parse_args()
    os.umask(0o077)
    paper, output = args.paper.resolve(), args.output.resolve()
    if output.is_relative_to(ROOT) or output.is_relative_to(paper):
        parser.error("Use an output directory outside the repository and manuscript")
    started = datetime.now(timezone.utc)
    # Keep previous model answers and unfinished runs separate.
    if output.exists() and any(output.iterdir()):
        output /= started.strftime("%Y%m%dT%H%M%S.%fZ")
    output.mkdir(parents=True, exist_ok=True)
    print("Output:", output, flush=True)
    inputs = {4: ["--pdf-dir", args.pdf_dir.resolve()], 2: ["--lab", args.lab.resolve()]}
    interpreters = {i: (args.envs / f"ai-security-p{i:02d}/bin/python").resolve(strict=True)
                    for i in MODULES}
    for i, module in MODULES.items():
        project, = PROJECTS.glob(f"project-{i:02d}-*")
        cmd = [interpreters[i], "-m", module, "--paper", paper, "--output", output,
               *inputs.get(i, [])]
        if args.online:
            cmd.append("--online")
        print(f"Project {i:02d} · {module}", flush=True)
        subprocess.run(cmd, check=True, cwd=project, timeout=240)
    if args.compile:
        build_pdfs(paper, output)
    record = dict(started=started.isoformat(), finished=datetime.now(timezone.utc).isoformat(),
                  online=args.online, compiled=args.compile, modules=MODULES,
                  revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())
    (output / "run.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    main()
