"""Apply the operator's public view outside every RAG search return path."""

from __future__ import annotations

from functools import wraps

from .field_protection import FieldProtectionConfigError, load_field_policy


def _blocked_result(error_type: str, message: str, query: str = "") -> dict:
    # Never include the exception, rule contents or unsanitized query here.
    return {
        "query": query,
        "answer": message,
        "content": "",
        "sources": [],
        "error_type": error_type,
    }


def with_field_protection(method):
    """Protect results, errors and streamed events before chat consumers see them.

    This must remain outside ``with_kb_embedding``: that decorator can return
    binding errors before the search body runs. Only LlamaIndex's context-only
    retrieval path is supported by this prototype. Missing/disabled policies
    delegate unchanged; an active policy is never controlled by tool kwargs.
    """

    @wraps(method)
    async def wrapped(self, query: str, kb_name: str, event_sink=None, **kwargs):
        try:
            policy = load_field_policy(kb_name)
        except FieldProtectionConfigError:
            return _blocked_result(
                "field_protection_invalid_config",
                "字段保护配置无效，已停止本次知识库检索。请联系资料管理者检查配置。",
            )

        if policy is None:
            return await method(self, query, kb_name, event_sink=event_sink, **kwargs)

        async def public_event_sink(event_type, message, metadata=None):
            if event_sink is not None:
                await event_sink(
                    policy.sanitize_text(event_type),
                    policy.sanitize_text(message),
                    policy.sanitize(metadata or {}),
                )

        try:
            public_query = policy.sanitize_text(query)
            if self._resolve_provider(kb_name) != "llamaindex":
                return _blocked_result(
                    "field_protection_unsupported_provider",
                    "此字段保护原型仅支持LlamaIndex检索，已停止本次知识库检索。",
                    public_query,
                )
            result = await method(
                self,
                query,
                kb_name,
                event_sink=public_event_sink if event_sink is not None else None,
                **kwargs,
            )
            result = policy.sanitize(result)
            if not isinstance(result, dict):
                raise ValueError("RAG results must be dictionaries.")
            result["field_protection"] = {"applied": True, "mode": "configured_values"}
            return result
        except Exception:
            # Raw pipeline errors may contain retrieved text. A generic error
            # also covers malformed/unsupported result payloads without retrying
            # the search outside the protection boundary.
            return _blocked_result(
                "field_protection_search_failed",
                "启用字段保护的知识库检索未能完成，未返回原始检索内容。",
            )

    return wrapped
