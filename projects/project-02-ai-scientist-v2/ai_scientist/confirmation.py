"""Extract the pooled panel A intervals from the published table, in pp."""
import re


def pooled(paper):
    table = paper / "tables/table7_exp9_exp10.tex"
    row, = [line for line in table.read_text().splitlines() if line.startswith("Pooled (2 Proxies)")]
    cells = row.split("&")
    if cells[1].strip() != "12":
        raise ValueError("Expected 12 pooled pairs")
    stats = {}
    for key, cell in zip(("G20", "G40", "G80", "D=G80-G20"), cells[2:6], strict=True):
        number = r"([+-]?\d+\.\d+)"
        triple, = re.findall(number + r"\s*\[" + number + r",\s*" + number + r"\]", cell)
        point, low, high = map(float, triple)
        if not low <= point <= high:
            raise ValueError(f"Invalid 95% interval: {key}")
        stats[key] = [point, low, high]
    # The table rounds each quantity independently to two decimals.
    if abs(stats["G80"][0] - stats["G20"][0] - stats["D=G80-G20"][0]) > 0.015:
        raise ValueError("Inconsistent interaction estimate")
    return stats
