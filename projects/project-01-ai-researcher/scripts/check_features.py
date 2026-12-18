"""Exercise the installed local document, search and code tools."""
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


def check():
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
    from research_agent.inno.memory.rag_memory import Memory
    from research_agent.inno.memory.code_tree.code_parser import CodeParser

    for executable in ("git", "gcc", "ffmpeg", "pdftotext", "tesseract", "pdflatex", "bibtex"):
        if not shutil.which(executable):
            raise RuntimeError(f"Missing system tool: {executable}")
    parser = CodeParser("python", ["function_definition"], "")
    assert parser.parse_file(b"def sample():\n    return 42\n", "sample.py")
    print("PASS: Python source parsing", flush=True)

    with TemporaryDirectory(prefix="p01-features-") as work:
        memory = Memory(project_path=work, platform="default")
        memory.add_query([{"query": "gradient budget", "response": "equal gradient counts"}],
                         collection="example")
        result = memory.query(["gradient budget"], collection="example", n_results=1)
        assert result["metadatas"][0][0]["response"] == "equal gradient counts"
        print("PASS: local embeddings and Chroma insert/query", flush=True)

        folder = Path(work)
        from PIL import Image, ImageDraw, ImageFont
        image = Image.new("RGB", (1000, 200), "white")
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 42)
        draw.text((20, 60), "Matched gradient budget", fill="black", font=font)
        import easyocr
        reader = easyocr.Reader(["en"], gpu=False,
                                model_storage_directory=str(Path(os.environ["DOCLING_ARTIFACTS_PATH"]) / "EasyOcr"),
                                download_enabled=False, verbose=False)
        words = reader.readtext(__import__("numpy").array(image), detail=0)
        assert "budget" in " ".join(words).lower(), words
        print("PASS: image OCR", flush=True)

        # Create a real, one-page text PDF with the installed TeX compiler.
        (folder / "sample.tex").write_text(
            "\\documentclass{article}\n\\begin{document}\nMatched gradient budget.\\end{document}\n")
        subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "sample.tex"],
                       cwd=folder, check=True, stdout=subprocess.DEVNULL)
        from research_agent.inno.environment.markdown_browser.mdconvert import MarkdownConverter
        converter = MarkdownConverter()
        converted = converter.convert_local(str(folder / "sample.pdf"))
        assert "budget" in converted.text_content.lower()
        print("PASS: PDF layout/table/OCR pipeline", flush=True)
        (folder / "sample.html").write_text("<h1>Budget test</h1><p>Evidence.</p>")
        assert "Budget test" in converter.convert_local(str(folder / "sample.html")).text_content
        from docx import Document
        document = Document()
        document.add_paragraph("Budget test")
        document.save(folder / "sample.docx")
        assert "Budget test" in converter.convert_local(str(folder / "sample.docx")).text_content
        from pptx import Presentation
        slides = Presentation()
        slide = slides.slides.add_slide(slides.slide_layouts[0])
        slide.shapes.title.text = "Budget test"
        slides.save(folder / "sample.pptx")
        assert "Budget test" in converter.convert_local(str(folder / "sample.pptx")).text_content
        print("PASS: HTML, DOCX and PPTX conversion", flush=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                        "sine=frequency=440:duration=0.2", str(folder / "sample.wav")], check=True)
        import speech_recognition as sr
        with sr.AudioFile(str(folder / "sample.wav")) as audio:
            assert sr.Recognizer().record(audio).frame_data
        print("PASS: media decoding", flush=True)


if __name__ == "__main__":
    check()
