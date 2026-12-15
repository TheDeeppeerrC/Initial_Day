"""对本次收录的 arXiv 元数据进行逐条复核，需可访问 raw.githubusercontent.com。"""

import json
from pathlib import Path

from .mirror import fetch

if __name__ == "__main__":
    Path(".cache").mkdir(exist_ok=True)
    records = json.loads(Path("data/snapshot.json").read_text(encoding="utf8"))
    for p in records:
        if "ArxivDB" not in p["来源"]:
            continue
        a = p["arxiv"]
        name = a[:6] + "xxxx.jsonl"
        fetch("data/20" + a[:2] + "/" + name)
        items = json.loads((Path(".cache") / name).read_text(encoding="utf8"))
        x = next(x for x in items if x["id"] == a)
        if (p["title"], p["abstract"], p["作者"]) != (
            x["title"],
            x["abstract"],
            x["authors"],
        ):
            raise ValueError("镜像内容变化 " + a)
    print("已逐条复核 ArxivDB 题名、作者与摘要")
