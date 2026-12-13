"""Render a closed-evidence manuscript; table content is never executable TeX."""

from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


ESCAPES = {
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "#": r"\#",
    "$": r"\$", "%": r"\%", "&": r"\&", "_": r"\_", "^": r"\textasciicircum{}",
    "~": r"\textasciitilde{}",
}


def tex(text):
    return "".join(ESCAPES.get(c, c) for c in text)


def write_paper(out, title, sections, sources):
    """Return Markdown and XeLaTeX versions from the same section data."""
    md = [f"# {title}"]
    latex = [
        r"\documentclass[UTF8,a4paper]{ctexart}",
        r"\usepackage[unicode,hidelinks]{hyperref}",
        r"\title{" + tex(title) + "}", r"\date{}",
        r"\begin{document}", r"\maketitle",
    ]
    for heading, paragraphs in sections:
        md.extend([f"## {heading}", *paragraphs])
        latex.extend([r"\section*{" + tex(heading) + "}", *map(tex, paragraphs)])
    if sources:
        md.append("## 参考文献与证据定位")
        latex.append(r"\section*{参考文献与证据定位}")
        for label, url, locations in sources:
            md.append(f"- **{label}**：<{url}>。{locations}")
            latex.append(tex(label + "：") + r"\url{" + tex(url) + "}。" + tex(locations))
    latex.append(r"\end{document}")
    paths = out / "paper.md", out / "paper.tex"
    for path, blocks in zip(paths, (md, latex)):
        path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
    return paths


def compile_pdf(tex_path: Path):
    """Compile trusted template + escaped input in an isolated output directory."""
    xelatex = shutil.which("xelatex")
    if not xelatex:
        raise ValueError("没有找到 XeLaTeX；已生成 paper.tex 和 paper.md。")
    with TemporaryDirectory() as directory:
        work = Path(directory)
        shutil.copyfile(tex_path, work / "paper.tex")
        command = [xelatex, "-no-shell-escape", "-halt-on-error",
                   "-interaction=nonstopmode", "paper.tex"]
        try:
            result = subprocess.run(command, cwd=work, capture_output=True,
                                    encoding="utf-8", errors="replace", timeout=90)
        except subprocess.TimeoutExpired as err:
            raise ValueError("XeLaTeX 编译超时；已保留论文源码。") from err
        if result.returncode or not (work / "paper.pdf").is_file():
            (tex_path.parent / "xelatex.log").write_text(
                result.stdout + result.stderr, encoding="utf-8")
            raise ValueError("XeLaTeX 编译未完成；请检查 xelatex.log（需要 ctex）。")
        pdf = tex_path.with_suffix(".pdf")
        shutil.copyfile(work / "paper.pdf", pdf)
    return pdf
