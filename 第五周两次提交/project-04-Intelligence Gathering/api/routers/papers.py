import xml.etree.ElementTree as ET

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from api.services import paper_discovery as service

router = APIRouter(prefix="/papers", tags=["paper-discovery"])


def failure(exc):
    if isinstance(exc, ValueError):
        return HTTPException(400, str(exc))
    if isinstance(exc, (httpx.HTTPError, ET.ParseError)):
        if isinstance(exc, httpx.TimeoutException):
            return HTTPException(504, "连接 arXiv 超时；服务已重试备用地址，未写入论文卡。请检查 04 所在电脑的网络或代理设置后再试。")
        return HTTPException(502, "arXiv API 暂不可达或返回格式异常；服务已重试备用地址，未写入论文卡。请稍后重试或检查 04 所在电脑的网络/代理。")
    return HTTPException(500, "本地文件读写失败，请检查目录和权限。")


@router.get("/inventory")
def inventory():
    try:
        return service.inventory()
    except (ValueError, OSError) as exc:
        raise failure(exc) from exc


@router.get("/search")
async def search(q: str = Query(min_length=2, max_length=200), limit: int = Query(10, ge=1, le=20)):
    try:
        if len(q.strip()) < 2:
            raise ValueError("请输入至少两个字符的主题")
        return await service.search(q.strip(), limit)
    except (ValueError, OSError, httpx.HTTPError, ET.ParseError) as exc:
        raise failure(exc) from exc


class ReadingRequest(BaseModel):
    arxiv_id: str = Field(pattern=r"^(?:\d{4}\.\d{4,5}|[a-zA-Z-]+(?:\.[A-Za-z]{2})?/\d{7})(?:v\d+)?$")


@router.post("/reading")
async def reading(request: ReadingRequest):
    try:
        return await service.send_to_reading(request.arxiv_id)
    except (ValueError, OSError, httpx.HTTPError) as exc:
        raise failure(exc) from exc
