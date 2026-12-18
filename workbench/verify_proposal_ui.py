"""Exercise the built proposal UI with isolated synthetic evidence and a mock provider."""
import argparse
import json
from pathlib import Path
import sys
from threading import Thread
import time
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from playwright.sync_api import sync_playwright
from starlette.testclient import TestClient
import uvicorn

from workbench import magpie
from workbench.backend.api.app import create_app
from workbench.backend.services import proposals


def verify(output):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(Path(__file__).resolve().parent / "tests"))
    from test_workbench_m1 import Fake03, complete_index, snapshot, store

    repository = store.__wrapped__(output)
    version = snapshot.__wrapped__(repository)
    adapter = Fake03()
    complete_index(repository, version, adapter)
    app = create_app(repository.root, adapter=adapter, operator="synthetic-ui-reviewer")
    with TestClient(app) as client:
        result = client.post("/api/workbench/projects/p/questions", headers={"X-Workbench-Action": "1"},
                             json=dict(kb_version=1, approved_manifest_hash=version["approved_manifest_hash"],
                                       query="structured queries"))
        assert result.json()["evidence_status"] == "grounded"

    catalog = dict(endpoint="http://127.0.0.1:12345/v1/chat/completions", models=["fixture/text", "fixture/other"])
    calls = []

    def respond(request):
        assert str(request.url) == catalog["endpoint"]
        calls.append(request)
        ideas = [dict({key: "合成样例" for key in proposals.Idea.model_fields},
                      question=f"测试问题 {number}", sources=[1]) for number in range(1, 4)]
        return httpx.Response(200, json=dict(model="fixture/text", choices=[dict(message=dict(
            content=json.dumps(dict(ideas=ideas))))], usage=dict(prompt_tokens=50, completion_tokens=80)))

    transport = httpx.MockTransport(respond)
    offline = SimpleNamespace(Client=lambda **kwargs: httpx.Client(transport=transport, **kwargs), HTTPError=httpx.HTTPError)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.02)
        port = server.servers[0].sockets[0].getsockname()[1]
        with patch.object(magpie, "catalog", return_value=catalog), patch.object(proposals, "httpx", offline), \
                patch.dict("os.environ", WORKBENCH_SCIENTIST02_IMAGE="sha256:" + "a" * 64), sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, channel="msedge" if sys.platform == "win32" else "chromium")
            page = browser.new_page(viewport=dict(width=1440, height=960))
            page.set_default_timeout(8000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))

            def click(name):
                page.get_by_role("button", name=name, exact=True).click()

            page.goto(f"http://127.0.0.1:{port}/workbench")
            page.get_by_label("当前研究项目").select_option("p")
            click("模型设置")
            page.get_by_label("默认模型").select_option("fixture/other")
            assert not page.get_by_label("输入费率").count() and not page.get_by_label("输出费率").count()
            click("保存默认配置")
            page.get_by_role("dialog").wait_for(state="hidden")
            page.reload()
            page.get_by_text("fixture/other", exact=True).first.wait_for()
            page.get_by_text("AI 辅助 · 生成英文检索词").click()
            page.get_by_label("研究主题或检索词").fill("合成资料")
            click("预览请求")
            page.get_by_role("button", name="授权 1 次调用并生成检索词").wait_for()
            click("模型设置")
            page.get_by_label("默认模型").select_option("fixture/text")
            click("保存默认配置")
            page.get_by_role("dialog").wait_for(state="hidden")
            assert not page.get_by_role("button", name="授权 1 次调用并生成检索词").count()
            assert page.get_by_label("研究主题或检索词").input_value() == "合成资料"
            click("模型与预算")
            page.get_by_text("fixture/text", exact=True).last.wait_for()
            assert not page.get_by_label("输入费率").count()
            click("研究方案")
            page.get_by_label("研究主题", exact=True).fill("合成资料的边界测试")
            page.get_by_label("第一份采用").check()
            click("预览原文与请求")
            page.get_by_text("确认发给模型的内容").wait_for()
            assert not calls
            page.screenshot(path=str(output / "preview.png"), full_page=True)
            click("授权 1 次调用并生成 3 份候选")
            page.get_by_role("button", name="候选 2").click()
            assert not page.get_by_role("button", name="转为待审实验草稿").count()
            page.get_by_role("button", name="候选 1").click()
            click("编辑候选")
            page.get_by_label("研究问题", exact=True).fill("修改后的合成问题")
            click("保存修改")
            page.get_by_text("修改已保存", exact=False).wait_for()
            assert not page.get_by_label("实验预算上限（元）").count()
            click("转为待审实验草稿")
            page.get_by_text("草稿编号", exact=False).wait_for()
            page.reload()
            click("研究方案")
            page.get_by_role("button", name="候选 1").filter(has_text="修改后的合成问题").wait_for()
            page.screenshot(path=str(output / "candidates.png"), full_page=True)
            page.set_viewport_size(dict(width=390, height=844))
            assert not page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            assert not errors, errors
            browser.close()
        plan, = repository.plans("p")
        assert plan["config"]["experiment"]["provider"]["billing"] == "magpie"
        assert plan["config"]["budget_cny"] is None and plan["config"]["max_requests"] == 24
        assert plan["question"] == "修改后的合成问题" and not plan.get("approval")
        assert len(calls) == 1 and len(repository.tasks("p")) == 1
        return dict(status="passed", mock_calls=len(calls), real_requests=0, candidates=3, pending_plans=1)
    finally:
        server.should_exit = True
        thread.join(timeout=5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    print(json.dumps(verify(parser.parse_args().output)))
