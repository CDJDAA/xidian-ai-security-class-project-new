"""Discover papers without changing the reading workflow or review status."""
import asyncio
import hashlib
import os
import re
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx
import yaml

ROOT = Path(__file__).resolve().parents[2]
MAX_PDF_BYTES = 30 * 1024 * 1024
IMPORT_LOCK = asyncio.Lock()
ARXIV_API_URLS = ("https://export.arxiv.org/api/query", "http://export.arxiv.org/api/query")
ARXIV_ID = re.compile(r"(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?", re.I)


def project_root():
    value = os.getenv("PAPER_DISCOVERY_AGENT_ROOT", "")
    if not value:
        raise ValueError("请在 .env 配置 PAPER_DISCOVERY_AGENT_ROOT 为现有 Agent-IFC 目录")
    root = Path(value).resolve()
    if not (root / "10_Papers").is_dir() or not (root / "90_Attachments").is_dir():
        raise ValueError("Agent-IFC 目录必须包含 10_Papers 和 90_Attachments")
    return root


def arxiv_id(value):
    found = ARXIV_ID.search(str(value or ""))
    return re.sub(r"v\d+$", "", found.group(), flags=re.I).lower() if found else ""


def normalized_title(value):
    return "".join(c for c in unicodedata.normalize("NFKC", str(value)).casefold() if c.isalnum())


def inventory():
    root = project_root()
    papers, warnings = [], []
    for path in sorted((root / "10_Papers").rglob("*.md")):
        try:
            text = path.read_text(encoding="utf-8-sig")
            front = re.match(r"\A---\s*\n(.*?)\n---(?:\s*\n|$)", text, re.S)
            if not front:
                warnings.append(f"{path.name}：缺少 YAML，未纳入去重")
                continue
            meta = yaml.safe_load(front.group(1))
            if not isinstance(meta, dict) or meta.get("type") != "paper":
                continue
            papers.append({"title": str(meta.get("title") or path.stem),
                           "arxiv_id": arxiv_id(meta.get("arxiv_id") or meta.get("paper_id") or meta.get("source_url")),
                           "status": str(meta.get("status") or "未标记"),
                           "path": path.relative_to(root).as_posix()})
        except (OSError, UnicodeError, yaml.YAMLError) as exc:
            warnings.append(f"{path.name}：读取失败 ({type(exc).__name__})")
    return {"root": str(root), "inbox": str(root / "90_Attachments"), "papers": papers, "warnings": warnings}


def inbox_target(root, identifier):
    # Canonical, server-generated filename; old-style arXiv IDs contain a slash.
    if not ARXIV_ID.fullmatch(identifier):
        raise ValueError("无效的 arXiv 编号")
    return root / "90_Attachments" / f"arxiv_{arxiv_id(identifier).replace('/', '_')}.pdf"


def annotate(candidate, listing):
    match = next((p for p in listing["papers"] if
                  (candidate["arxiv_id"] and candidate["arxiv_id"] == p["arxiv_id"]) or
                  normalized_title(candidate["title"]) == normalized_title(p["title"])), None)
    pending = inbox_target(Path(listing["root"]), candidate["arxiv_id"]).is_file()
    return {**candidate, "collection": "collected" if match else "pending" if pending else "new", "existing": match}


async def search(query, limit=10):
    listing = inventory()
    params = {"search_query": f'all:"{query.replace(chr(34), " ")}"',
              "start": 0, "max_results": limit, "sortBy": "relevance"}
    errors = []
    async with httpx.AsyncClient(timeout=httpx.Timeout(20, connect=8), follow_redirects=True,
                                 headers={"User-Agent": "EvidenceManuscript/1.0 (local academic discovery)"}) as client:
        for attempt in range(3):
            endpoint = ARXIV_API_URLS[attempt % len(ARXIV_API_URLS)]
            try:
                response = await client.get(endpoint, params=params)
                response.raise_for_status()
                break
            except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as exc:
                errors.append(type(exc).__name__)
                if attempt == 2:
                    detail = ", ".join(errors)
                    raise httpx.ConnectError(f"arXiv API unreachable after retries ({detail})") from exc
                await asyncio.sleep(0.35 * (attempt + 1))
    tree = ET.fromstring(response.text)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    results = []
    for entry in tree.findall("a:entry", ns):
        identifier = arxiv_id(entry.findtext("a:id", "", ns))
        if not identifier:
            continue
        clean = lambda field: " ".join(entry.findtext(f"a:{field}", "", ns).split())
        results.append(annotate({"arxiv_id": identifier, "title": clean("title"),
                                 "summary": clean("summary"), "published": clean("published")[:10],
                                 "authors": [a.findtext("a:name", "", ns) for a in entry.findall("a:author", ns)],
                                 "url": f"https://arxiv.org/abs/{identifier}"}, listing))
    return {"results": results, "inventory_count": len(listing["papers"]), "warnings": listing["warnings"]}


async def send_to_reading(identifier):
    identifier = arxiv_id(identifier)
    if not identifier:
        raise ValueError("无效的 arXiv 编号")
    async with IMPORT_LOCK:
        listing = inventory()
        existing = next((p for p in listing["papers"] if p["arxiv_id"] == identifier), None)
        if existing:
            return {"status": "collected", "message": "该论文已有论文卡，无需重复导入", "path": existing["path"]}
        destination = inbox_target(Path(listing["root"]), identifier)
        if destination.exists():
            return {"status": "pending", "message": "PDF 已在收件箱，待扫描阅读", "path": str(destination)}
        temporary = None
        try:
            async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
                async with client.stream("GET", f"https://arxiv.org/pdf/{identifier}") as response:
                    response.raise_for_status()
                    with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".part", delete=False) as output:
                        temporary = Path(output.name)
                        size = 0
                        digest = hashlib.sha256()
                        prefix = b""
                        async for chunk in response.aiter_bytes():
                            size += len(chunk)
                            if size > MAX_PDF_BYTES:
                                raise ValueError("PDF 超过 30 MB，请手动导入")
                            prefix = (prefix + chunk)[:5]
                            digest.update(chunk)
                            output.write(chunk)
            if prefix != b"%PDF-":
                raise ValueError("下载内容不是 PDF，未送入收件箱")
            # Also avoid duplicates already imported under a different filename.
            for current in destination.parent.glob("*.pdf"):
                if current.stat().st_size == size and hashlib.sha256(current.read_bytes()).digest() == digest.digest():
                    return {"status": "pending", "message": "相同 PDF 已在收件箱，待扫描阅读", "path": str(current)}
            temporary.replace(destination)
            return {"status": "pending", "message": "已送入 PDF 收件箱。打开单篇论文阅读与审核，点击「扫描 PDF 收件箱…」继续。", "path": str(destination)}
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
