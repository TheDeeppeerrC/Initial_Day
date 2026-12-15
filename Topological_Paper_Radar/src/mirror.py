"""从公开的 arXiv OAI 元数据镜像提取候选，仅缓存匹配项。"""

import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests


def fetch(path):
    dest = Path(".cache") / Path(path).name
    if dest.exists() and time.time() - dest.stat().st_mtime < 86400:
        return
    for delay in (1, 4, 10):
        try:
            time.sleep(delay)
            r = requests.get(
                "https://raw.githubusercontent.com/guanqun-yang/ArxivDB/main/" + path,
                timeout=45,
            )
            r.raise_for_status()
            rows = []
            for line in r.content.splitlines():
                title = line.split(b'"authors"')[0].lower()
                if re.search(
                    rb"topolectr|thouless pump|topological pump|soliton pump|pumping of soliton|topological circuit|topological electrical|topological electric|pump.*soliton|soliton.*pump|topological photonics",
                    title,
                ):
                    rows.append(json.loads(line))
            dest.write_text(json.dumps(rows), encoding="utf8")
            return
        except (ValueError, requests.RequestException) as exc:
            print(path, type(exc).__name__, flush=True)


if __name__ == "__main__":
    Path(".cache").mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(fetch, reversed(Path(sys.argv[1]).read_text().splitlines())))


def refresh(db, month):
    from .core import classify, rows, save
    from .search import api

    if not re.fullmatch(r"\d{2}(0[1-9]|1[0-2])", month):
        raise ValueError("请使用 YYMM，例如 2612")
    index = api(
        "https://api.github.com/repos/guanqun-yang/ArxivDB/contents/data/20" + month[:2]
    )
    files = [x["path"] for x in index if x["name"].startswith(month + ".")]
    if not files:
        print("镜像未列出该月分片", month)
    existing = {x.get("arxiv"): x for x in rows(db).values()}
    for path in files:
        fetch(path)
        cached = Path(".cache") / Path(path).name
        if not cached.exists():
            print("无法读取", path)
            continue
        for x in json.loads(cached.read_text(encoding="utf8")):
            p = {
                "title": x["title"],
                "作者": x["authors"],
                "arxiv": x["id"],
                "abstract": x["abstract"],
                "来源": ["ArxivDB"],
                "编号月份": "20" + month[:2] + "-" + month[2:],
            }
            if (
                classify(p)
                and existing.get(x["id"], {}).get("abstract") != p["abstract"]
            ):
                save(db, p)
                print("镜像更新", x["id"], p["title"])
        db.commit()
