"""Review aggregate estimates only; never upload manuscript text or per-image data."""
import json
import os
from pathlib import Path


def review(stats):
    from dotenv import dotenv_values
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    from litellm import completion

    config = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
    model = config["COMPLETION_MODEL"]
    prompt = {
        "图1 探索集 BSR 减固定步长 MI，单位 pp": {
            g: round(row["difference_pp"], 2) for g, row in stats["exploration"].items()
        },
        "表7 确认集 AdaBudget 减 DI，估计值与95%边际区间，单位 pp": stats["confirmation"],
    }
    response = completion(
        model=model, api_key=config["DEEPSEEK_API_KEY"], api_base=config["API_BASE_URL"],
        messages=[{"role": "system", "content": "用中文给出三条论文统计措辞建议，区分探索与确认、"
                   "跨预算交互与单点差值、置信区间含零与等效性检验。只讨论数据解释，限220字。"},
                  {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)}],
        temperature=0.1, timeout=75)
    text = response.choices[0].message.content
    if not text or not text.strip():
        raise ValueError("Empty review")
    return {"model": model, "text": text}
