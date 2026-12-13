"""A public view of RAG results using operator-configured literal values.

The policy is read only from the server's runtime settings directory.  It is
not learned from documents or accepted as a search argument.  This prototype
redacts configured complete strings, including value-only retrieved chunks;
it does not discover new secrets or protect original files and indexes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from typing import Any

from deeptutor.runtime.home import get_runtime_data_root


class FieldProtectionConfigError(ValueError):
    """The trusted policy cannot safely be used.  Messages contain no values."""


class FieldProtectionDataError(ValueError):
    """A result cannot be converted to the protected JSON-compatible view."""


@dataclass(frozen=True, slots=True)
class FieldPolicy:
    """Replace configured complete values without changing the input object.

    Strings, dictionaries (including their keys), lists and tuples are copied
    recursively.  JSON scalar numbers, booleans and ``None`` are preserved.
    Unsupported objects and circular containers fail closed instead of being
    returned with potentially sensitive attributes or representations.
    """

    restricted_values: tuple[str, ...] = field(repr=False)
    replacement: str = "[已隐藏]"
    _pattern: re.Pattern[str] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if not isinstance(self.restricted_values, (tuple, list)) or not self.restricted_values:
            raise FieldProtectionConfigError("Field protection requires restricted values.")
        if any(not isinstance(value, str) or not value.strip() for value in self.restricted_values):
            raise FieldProtectionConfigError("Field protection contains invalid restricted values.")
        if not isinstance(self.replacement, str) or not self.replacement.strip():
            raise FieldProtectionConfigError("Field protection requires a replacement marker.")

        # Literal strings only.  Longer values win when configured values have
        # a common prefix; case-insensitive matching also handles case changes.
        values = tuple(dict.fromkeys(self.restricted_values))
        pattern = re.compile(
            "|".join(re.escape(value) for value in sorted(values, key=len, reverse=True)),
            re.IGNORECASE,
        )
        if pattern.search(self.replacement):
            raise FieldProtectionConfigError(
                "Field protection replacement contains a restricted value."
            )
        object.__setattr__(self, "restricted_values", values)
        object.__setattr__(self, "_pattern", pattern)

    def sanitize_text(self, value: str) -> str:
        """Replace matching text literally; replacement backslashes are inert."""
        if not isinstance(value, str):
            raise FieldProtectionDataError("Field protection expected text.")
        public = self._pattern.sub(lambda _match: self.replacement, value)
        # A marker can join adjacent text and recreate a restricted value.
        # Reject that result instead of repeatedly rewriting the text.
        if self._pattern.search(public):
            raise FieldProtectionDataError(
                "Field protection could not produce a safe text result."
            )
        return public

    def sanitize(self, value: Any) -> Any:
        """Create a redacted copy, rejecting unsupported or circular data."""
        return self._sanitize(value, set(), 0)

    def _sanitize(self, value: Any, ancestors: set[int], depth: int) -> Any:
        if depth > 100:
            raise FieldProtectionDataError(
                "Field protection result nesting exceeds the supported limit."
            )
        if isinstance(value, str):
            return self.sanitize_text(value)
        if value is None or isinstance(value, (bool, int, float)):
            return value
        if not isinstance(value, (dict, list, tuple)):
            raise FieldProtectionDataError(
                "Field protection encountered an unsupported result type."
            )
        identity = id(value)
        if identity in ancestors:
            raise FieldProtectionDataError("Field protection encountered circular result data.")
        ancestors.add(identity)
        try:
            if isinstance(value, dict):
                result = {}
                for key, item in value.items():
                    if not (key is None or isinstance(key, (str, bool, int, float))):
                        raise FieldProtectionDataError(
                            "Field protection encountered an unsupported result key."
                        )
                    public_key = self._sanitize(key, ancestors, depth + 1)
                    if public_key in result:
                        raise FieldProtectionDataError(
                            "Field protection encountered conflicting public result keys."
                        )
                    result[public_key] = self._sanitize(item, ancestors, depth + 1)
                return result
            items = [self._sanitize(item, ancestors, depth + 1) for item in value]
            return tuple(items) if isinstance(value, tuple) else items
        finally:
            ancestors.remove(identity)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise FieldProtectionConfigError(
                "Field protection configuration contains duplicate keys."
            )
        result[key] = value
    return result


def load_field_policy(kb_name: str) -> FieldPolicy | None:
    """Load a policy for an exact KB name from trusted server settings.

    Missing files and valid disabled configurations leave existing behavior
    unchanged.  Present but invalid configurations raise a safe exception;
    callers must stop the retrieval rather than silently expose raw results.
    Rules are validated even when disabled or selected for another KB, so a
    malformed policy is never silently interpreted as permission to retrieve.
    """
    path = get_runtime_data_root() / "user" / "settings" / "rag_field_protection.json"
    try:
        content = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError):
        raise FieldProtectionConfigError(
            "Field protection configuration could not be read."
        ) from None

    try:
        document = json.loads(content, object_pairs_hook=_unique_object)
    except (ValueError, RecursionError):
        raise FieldProtectionConfigError("Field protection configuration is invalid.") from None
    if not isinstance(document, dict) or set(document) - {"version", "enabled", "knowledge_bases"}:
        raise FieldProtectionConfigError("Field protection configuration has an invalid structure.")
    if type(document.get("version")) is not int or document["version"] != 1:
        raise FieldProtectionConfigError(
            "Field protection configuration has an unsupported version."
        )
    if type(document.get("enabled")) is not bool:
        raise FieldProtectionConfigError("Field protection configuration requires an enabled flag.")
    if document["enabled"] and "knowledge_bases" not in document:
        raise FieldProtectionConfigError(
            "Field protection configuration requires knowledge-base rules."
        )

    rules = document.get("knowledge_bases", {})
    if not isinstance(rules, dict):
        raise FieldProtectionConfigError("Field protection knowledge-base rules are invalid.")
    policies = {}
    for name, rule in rules.items():
        if not isinstance(name, str) or not name.strip() or not isinstance(rule, dict):
            raise FieldProtectionConfigError("Field protection knowledge-base rules are invalid.")
        if set(rule) - {"restricted_values", "replacement"}:
            raise FieldProtectionConfigError("Field protection rule has unsupported settings.")
        values = rule.get("restricted_values")
        if not isinstance(values, list):
            raise FieldProtectionConfigError(
                "Field protection rule requires a list of restricted values."
            )
        policies[name] = FieldPolicy(tuple(values), rule.get("replacement", "[已隐藏]"))
    return policies.get(kb_name) if document["enabled"] else None
