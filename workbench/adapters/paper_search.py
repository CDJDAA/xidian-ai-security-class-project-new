"""Public metadata search and separately authorized Magpie query translation."""
import importlib.util
from pathlib import Path
import re
import threading
import time

import httpx

from executor.protocol import canonical, digest
from workbench.backend.services.experiment_budget import ExperimentBudgets
from workbench.backend.services.model_gateway import prepare_request


def _load_feed():
    path = Path(__file__).resolve().parents[2] / "projects/project-04-Intelligence Gathering/media_platform/research/arxiv_feed.py"
    spec = importlib.util.spec_from_file_location("project04_arxiv_feed", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


feed = _load_feed()
_search_lock = threading.Lock()
_next_search = 0


def fetch(query, limit):
    global _next_search
    if not _search_lock.acquire(blocking=False):
        raise ValueError("已有检索正在进行，请稍后再试")
    try:
        if time.monotonic() < _next_search:
            raise ValueError("请间隔 3 秒再检索")
        _next_search = time.monotonic() + 3
        with httpx.Client(timeout=20, headers={"User-Agent": "MediaCrawler/1.0 research search"}) as client:
            response = client.get("https://export.arxiv.org/api/query", params=feed.params(query, limit))
            if response.status_code == 429:
                raise ValueError("arXiv 正在限流，请稍后再试。已生成的检索词可以继续使用。")
            response.raise_for_status()
            return response.text
    except httpx.HTTPError as error:
        raise ValueError("暂时无法连接 arXiv，请稍后重试") from error
    finally:
        _search_lock.release()


def search(project, query, limit):
    query = " ".join(query.split())
    if not query:
        raise ValueError("请输入检索词")
    results = {}
    for entry in feed.entries(fetch(query, limit)):
        match = re.fullmatch(r"https?://arxiv\.org/abs/((?:[A-Za-z.-]+/\d{7}|\d{4}\.\d{4,5})(?:v\d+)?)", entry["url"])
        if not match or not (entry["authors"] and entry["abstract"] and entry["title"]):
            continue
        paper_id = match[1]
        key = re.sub(r"v\d+$", "", paper_id)
        if key in results:
            continue
        document_id = "arxiv-" + digest(key.encode())[:24]
        results[key] = dict(project_id=project, document_id=document_id, version=1, title=entry["title"],
                            authors=entry["authors"], source_url="https://arxiv.org/abs/" + paper_id,
                            body=entry["abstract"], artifact_id=document_id, sha256=digest(entry["abstract"].encode()),
                            content_level="abstract", truncated=False, actual_query=query, published_at=entry["published_at"])
        if len(results) == limit:
            break
    return list(results.values())


def suggest(root, project, operator, provider, topic, nonce, approval):
    body = dict(model=provider["model"], temperature=0, max_tokens=128, messages=[
        dict(role="system", content="Convert this topic into one short English academic search phrase. "
             "Return only 2 to 8 English keywords separated by spaces. No papers, URLs or explanations."),
        dict(role="user", content=topic)])
    _, amount = prepare_request(body, provider=provider)
    checksum = digest(canonical(dict(project=project, operator=operator, provider=provider, body=body,
                                     max_requests=1, reserved_micro=amount, nonce=nonce)))
    budget = None if amount is None else amount / 1e6
    if approval is None:
        return dict(checksum=checksum, reserved_cny=budget, messages=body["messages"])
    if approval != checksum:
        raise ValueError("主题、模型或费用已变化，请重新核对")
    budgets = ExperimentBudgets(root)
    call, request = budgets.reserve_single(project, operator, checksum, body, provider, budget, purpose="search")
    try:
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=60) as client:
            response = client.post(provider["endpoint"], json=request)
            response.raise_for_status()
            data = response.json()
        if not isinstance(data, dict) or data.get("model") != provider["model"]:
            raise ValueError("Unexpected model")
        phrase = data["choices"][0]["message"]["content"].strip()
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
        budgets.finish(call)
        raise ValueError("模型请求失败或返回标识异常。本次请求已登记，未自动重试。") from error
    budgets.finish(call, data)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 +./-]{1,119}", phrase) or "http" in phrase.lower():
        raise ValueError("模型未返回可用检索词，本次请求已登记。请手动填写。")
    return dict(query=phrase)
