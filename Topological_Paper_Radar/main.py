import argparse
import csv
import json
from pathlib import Path

from src.core import CFG, connect, norm, rank, rows, save
from src.search import update


def import_snapshot(db):
    with open("data/notes.tsv", encoding="utf8") as f:
        notes = {r.pop("编号"): r for r in csv.DictReader(f, delimiter="|")}
    ids = {}
    for p in json.loads(Path("data/snapshot.json").read_text(encoding="utf8")):
        a = p["arxiv"]
        n = notes[a]
        for k in ("novel", "transfer"):
            n[k] = float(n[k])
        n["中文摘要"] = n["方法"] + "。" + n["创新点"] + "。" + n["结论"] + "。"
        n["孤子关系"] = (
            "直接讨论孤子输运"
            if "soliton" in p["abstract"].lower() and "pump" in p["abstract"].lower()
            else "间接关联，" + n["推荐理由"]
        )
        n["实验"] = "实验" in n["方法"] or a in [
            "1507.02223",
            "1705.01077",
            "1705.08361",
        ]
        n["经典"] = n["阶段"] == "1" or a in ("1705.01077", "2106.14128")
        n["关键词"] = [n["模型"], n["平台"]] + p.get("关键词", [])
        ids[a] = save(db, {**p, **n})
    for a in ("2106.14128", "2110.14472", "2209.05999"):
        db.execute(
            "INSERT OR IGNORE INTO edges VALUES(?,?,?)",
            (ids["2307.12865"], ids[a], "2307.12865v1 Main.tex 引言"),
        )
    db.commit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--month", help="仅使用 arXiv 镜像更新指定月份 YYMM")
    args = parser.parse_args()
    db = connect()
    if not rows(db):
        import_snapshot(db)
    if args.month and not args.offline:
        from src.mirror import refresh

        refresh(db, args.month)
    elif not args.offline:
        update(db)
    ps = rank(db)
    for title in CFG["seeds"]:
        print(
            title,
            [
                p.get("arxiv") or p.get("doi")
                for p in ps
                if norm(p["title"]) == norm(title)
            ],
        )
    for p in ps[:10]:
        print(p.get("arxiv"), p["综合评分"], p["title"])
    from src.export import export

    export(db, ps)
