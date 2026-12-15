import json
import math
import re
import sqlite3
import unicodedata
from datetime import date
from pathlib import Path

import yaml

CFG = yaml.safe_load(Path("config.yaml").read_text(encoding="utf8"))
TODAY = date.today()
FIELDS = [
    "title",
    "中文标题",
    "作者",
    "通讯作者",
    "机构",
    "预印本首次公开",
    "在线发表",
    "卷期日期",
    "年份",
    "编号月份",
    "期刊",
    "doi",
    "arxiv",
    "原文",
    "PDF",
    "引用量",
    "年均引用",
    "引用来源",
    "引用获取日",
    "abstract",
    "中文摘要",
    "关键词",
    "平台",
    "模型",
    "方法",
    "创新点",
    "结论",
    "电路关系",
    "孤子关系",
    "推荐理由",
    "方向",
    "相关性",
    "影响力",
    "前沿性",
    "创新性",
    "电路借鉴",
    "综合评分",
    "评分覆盖",
    "来源",
    "核实状态",
]


def norm(s):
    return re.sub(
        r"[\W_]+", "", unicodedata.normalize("NFKC", s).casefold().removeprefix("the ")
    )


def connect(path="data/papers.db"):
    db = sqlite3.connect(path)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS papers(id INTEGER PRIMARY KEY, body TEXT, star INTEGER DEFAULT 0,
      done INTEGER DEFAULT 0, note TEXT DEFAULT '');
    CREATE TABLE IF NOT EXISTS edges(src INTEGER,dst INTEGER,source TEXT,PRIMARY KEY(src,dst,source));
    CREATE TABLE IF NOT EXISTS history(day TEXT,id INTEGER,body TEXT,PRIMARY KEY(day,id));
    """)
    return db


def rows(db):
    return {i: json.loads(b) for i, b in db.execute("SELECT id,body FROM papers")}


def keys(p):
    return {
        (k, norm(v) if k == "title" else v.lower())
        for k in ("doi", "arxiv", "title")
        if (v := p.get(k))
    }


def save(db, p):
    p = {k: v for k, v in p.items() if v not in (None, "", [], {})}
    if not p.get("title"):
        return
    doi = re.sub(r"^https?://(dx\.)?doi.org/", "", p.get("doi", "").lower())
    if doi.startswith("10.48550/arxiv."):
        p["arxiv"] = doi.split("arxiv.")[-1]
        p.pop("doi")
    elif doi:
        p["doi"] = doi
    if p.get("arxiv"):
        p["arxiv"] = re.sub(r"v\d+$", "", p["arxiv"])
        p.setdefault("PDF", "https://arxiv.org/pdf/" + p["arxiv"])
    records = rows(db)
    matches = [i for i, q in records.items() if keys(q) & keys(p)]
    if not matches:
        i = db.execute("INSERT INTO papers(body) VALUES('{}')").lastrowid
        old = {}
    else:
        i = matches[0]
        old = records[i]
        for j in matches[1:]:
            old = {**records[j], **old}
            star, done, note = db.execute(
                "SELECT star,done,note FROM papers WHERE id=?", (j,)
            ).fetchone()
            db.execute(
                "UPDATE papers SET star=max(star,?),done=max(done,?),note=trim(note||' '||?) WHERE id=?",
                (star, done, note, i),
            )
            db.execute(
                "INSERT OR IGNORE INTO edges SELECT CASE WHEN src=? THEN ? ELSE src END, CASE WHEN dst=? THEN ? ELSE dst END,source FROM edges WHERE src=? OR dst=?",
                (j, i, j, i, j, j),
            )
            db.execute("DELETE FROM edges WHERE src=? OR dst=?", (j, j))
            db.execute("DELETE FROM papers WHERE id=?", (j,))
    if (old.get("doi") or old.get("期刊")) and not doi:
        for field in ("title", "年份", "期刊", "作者", "abstract"):
            if old.get(field):
                p.pop(field, None)
    if old.get("引用获取日", "") > p.get("引用获取日", ""):
        for field in ("引用量", "引用来源", "引用获取日"):
            p.pop(field, None)
    sources = sorted(set(old.get("来源", []) + p.get("来源", [])))
    p = {**old, **p, "来源": sources}
    p["原文"] = (
        "https://doi.org/" + p["doi"]
        if p.get("doi")
        else "https://arxiv.org/abs/" + p["arxiv"]
        if p.get("arxiv")
        else p.get("原文", "")
    )
    body = json.dumps(p, ensure_ascii=False)
    db.execute("UPDATE papers SET body=? WHERE id=?", (body, i))
    db.execute("INSERT OR REPLACE INTO history VALUES(?,?,?)", (str(TODAY), i, body))
    return i


def classify(p):
    t = p["title"].lower()
    if re.search(
        "laser pumping|optical fiber communication|power converter|mode.locked|pump laser",
        t,
    ):
        return
    if (
        "soliton" in t
        and "pump" in t
        and re.search(
            "thouless|topolog|quantiz|chern",
            t + " " + (p.get("abstract") or "").lower(),
        )
    ):
        return "孤子泵浦", 1
    if re.search("topolectr|topological .*circuit|topological circuit", t):
        return "拓扑电路", 1 if re.search(
            "non.?linear|pump|modulat|space-time", t
        ) else 0.78
    if re.search("thouless pump|topological pump|quantized charge transport", t):
        return (
            ("孤子泵浦", 0.98)
            if "soliton" in (p.get("abstract") or "").lower()
            else ("泵浦理论", 0.88 if "nonlinear" in t else 0.72)
        )
    if p.get("电路关系"):
        return "非线性拓扑态", 0.65


def when(p):
    return str(
        p.get("在线发表")
        or p.get("卷期日期")
        or p.get("年份")
        or p.get("预印本首次公开")
        or p.get("编号月份")
        or ""
    )


def rank(db, w=None):
    w = w or CFG["weights"]
    result = []
    for i, p in rows(db).items():
        tag = classify(p)
        if not tag:
            continue
        p["id"] = i
        p["方向"], rel = tag
        d = when(p)
        age = None
        if d and d <= str(TODAY):
            age = (
                (TODAY - date.fromisoformat(d)).days / 365.2425
                if len(d) == 10
                else TODAY.year
                - int(d[:4])
                + ((TODAY.month - int(d[5:7])) / 12 if len(d) == 7 else 0)
            )
            p["年份"] = int(d[:4])
        rate = None
        if p.get("引用量") is not None and age is not None:
            rate = p["年均引用"] = round(p["引用量"] / max(1, age), 2)
        factors = [
            rel,
            min(1, math.log1p(rate) / math.log(51)) if rate is not None else None,
            2 ** (-age / 4) if age is not None else None,
            p.get("novel") if p.get("创新点") else None,
            p.get("transfer") if p.get("电路关系") else None,
        ]
        total = coverage = 0
        for k, f in zip(("相关性", "影响力", "前沿性", "创新性", "电路借鉴"), factors):
            if f is not None:
                p[k] = round(w[k] * f, 2)
                total += p[k]
                coverage += w[k]
        if not coverage:
            continue
        p["综合评分"] = round(100 * total / coverage, 2)
        p["评分覆盖"] = coverage
        p["核实状态"] = (
            "、".join(p["来源"]) + " · " + ("仅摘要" if p.get("abstract") else "仅书目")
        )
        p.setdefault("推荐理由", p["方向"] + "方向题名匹配，需复核")
        result.append(p)
    return sorted(result, key=lambda p: -p["综合评分"])


def recent(p, n):
    d = when(p)
    cutoff = TODAY.replace(
        year=TODAY.year - n,
        day=28 if TODAY.month == 2 and TODAY.day == 29 else TODAY.day,
    )
    return bool(d) and str(cutoff) <= d <= str(TODAY)


def boards(ps):
    def take(n, fn):
        return [p for p in ps if fn(p)][:n]

    return {
        "综合推荐": ps[:30],
        "孤子泵浦": take(20, lambda p: p["方向"] == "孤子泵浦"),
        "电路实验": take(20, lambda p: p["方向"] == "拓扑电路" and p.get("实验")),
        "近一年": take(20, lambda p: recent(p, 1)),
        "近三年": take(30, lambda p: recent(p, 3)),
        "经典奠基": take(15, lambda p: p.get("经典") and not recent(p, 5)),
        "跨领域迁移": take(15, lambda p: p.get("transfer") and p["方向"] != "拓扑电路"),
        "高相关低引新作": take(
            15,
            lambda p: (
                recent(p, 3)
                and classify(p)[1] >= 0.85
                and p.get("引用量", math.inf) <= CFG["low_citations"]
            ),
        ),
    }
