"""Compile the upstream paper agent's LaTeX projects."""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


def compile_latex_project(project_dir, main_tex_file):
    project = Path(project_dir).resolve()
    main = Path(main_tex_file)
    if main.name != main_tex_file or main.suffix != ".tex":
        raise ValueError("Specify the name of a .tex file in the project directory.")
    log = []
    pdf = project / main.with_suffix(".pdf")

    def run(args, cwd, *, record=True):
        result = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                                errors="replace", timeout=180)
        if record:
            log.append(result.stdout + result.stderr)
        if result.returncode:
            raise RuntimeError(f"{Path(args[0]).name} exited with code {result.returncode}")
        return result.stdout.strip()

    try:
        if shutil.which("pdflatex"):
            command = ["pdflatex", "-no-shell-escape", "-halt-on-error",
                       "-interaction=nonstopmode", main.name]
            run(command, project)
            aux = project / main.with_suffix(".aux")
            if aux.exists() and r"\bibdata" in aux.read_text(encoding="utf-8", errors="replace"):
                run(["bibtex", main.stem], project)
            for _ in range(2):
                run(command, project)
        elif engine := shutil.which("tectonic"):
            run([engine, "--untrusted", "--keep-logs", main.name], project)
        elif engine := shutil.which("tectonic.exe"):
            windows_temp = run(["cmd.exe", "/d", "/c", "echo %TEMP%"], Path("/mnt/c"), record=False)
            wsl_temp = run(["wslpath", "-u", windows_temp], project, record=False)
            with TemporaryDirectory(prefix="airesearcher-", dir=wsl_temp) as temporary:
                stage = Path(temporary)
                shutil.copytree(project, stage, dirs_exist_ok=True,
                                ignore=shutil.ignore_patterns("paper.pdf", "compile.log"))
                windows_main = run(["wslpath", "-w", str(stage / main)], project, record=False)
                run([engine, "--untrusted", "--keep-logs", windows_main], stage)
                shutil.copy2(stage / pdf.name, pdf)
        else:
            raise RuntimeError("Install pdfLaTeX and BibTeX, or Tectonic.")
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        log.append(str(error))
        (project / "compile.log").write_text("\n".join(log), encoding="utf-8")
        return False

    (project / "compile.log").write_text("\n".join(log), encoding="utf-8")
    return pdf.is_file() and pdf.stat().st_size > 0
