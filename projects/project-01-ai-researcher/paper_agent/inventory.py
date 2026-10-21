"""Check the bilingual paper's shared citation keys and included assets."""
from pathlib import Path
import re


def inventory(paper, references):
    manuscripts = {}
    for stem in ("main", "main_zh"):
        tex = (paper / f"{stem}.tex").read_text()
        tex = re.sub(r"(?<!\\)%.*", "", tex)
        cites = {key.strip() for group in re.findall(r"\\cite\{([^}]+)\}", tex)
                 for key in group.split(",")}
        figures = re.findall(r"\\includegraphics(?:\[[^]]*\])?\{([^}]+)\}", tex)
        tables = [str(Path(name).with_suffix(".tex"))
                  for name in re.findall(r"\\input\{(tables/[^}]+)\}", tex)]
        if cites != set(references):
            raise ValueError(f"{stem}: citation mismatch {cites ^ set(references)}")
        for items, expected in [(figures, 6), (tables, 7)]:
            if len(items) != expected or len(set(items)) != expected:
                raise ValueError(f"{stem}: expected {expected} distinct assets, got {items}")
            for name in items:
                if not (paper / name).is_file():
                    raise FileNotFoundError(name)
        manuscripts[stem] = dict(citations=sorted(cites), figures=figures, tables=tables)
    if manuscripts["main"] != manuscripts["main_zh"]:
        raise ValueError("Asset order differs across manuscripts")
    return manuscripts["main"]
