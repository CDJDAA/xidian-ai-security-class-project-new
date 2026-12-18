"""Stateless arXiv search shared with the workbench, without crawler configuration."""
from xml.etree import ElementTree


def params(query, limit):
    return dict(search_query=f"all:{query}", start=0, max_results=limit,
                sortBy="relevance", sortOrder="descending")


def entries(text):
    if "<!DOCTYPE" in text:
        raise ValueError("Unexpected document type")
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as error:
        raise ValueError("Invalid arXiv response") from error
    if root.tag.split("}")[-1] != "feed":
        raise ValueError("Expected an arXiv feed")
    for entry in root.findall("{*}entry"):
        def field(name):
            return " ".join(entry.findtext("{*}" + name, "").split())
        yield dict(title=field("title"), abstract=field("summary"), url=field("id"),
                   authors=[" ".join(n.text.split()) for n in entry.findall("{*}author/{*}name") if n.text and n.text.strip()],
                   categories=[n.attrib["term"] for n in entry.findall("{*}category") if "term" in n.attrib],
                   published_at=field("published"), updated_at=field("updated"))
