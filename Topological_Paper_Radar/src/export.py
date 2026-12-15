import csv
import re
from html import escape
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from .core import FIELDS, TODAY, boards, when

OUT = Path("outputs")
WARN = "仅按有依据的分项折算至 100 分。覆盖不足时请勿直接比较。缺正式日期时使用预印本日期或 arXiv 编号月份估算，后者不等同首次公开日。"
STAGES = [
    "拓扑泵浦基础｜理解参数闭环、陈数与可观测位移",
    "非线性与孤子理论｜区分分岔、带间转移和绝热失效",
    "孤子泵浦的量子化机制｜从实验转向 Wannier 中心和母带",
    "整数与分数孤子泵浦｜比较多周期复现、带缠绕与分支切换",
    "拓扑电路实现｜依次验证线性模、在位非线性和时变耦合",
    "前沿方向｜将高维输运与快速、非局域驱动分别检验",
]
LABEL = {"title": "英文标题", "abstract": "英文摘要", "doi": "DOI", "arxiv": "arXiv"}
PENDING = "待评估"


def val(p, k):
    x = p.get(k)
    if isinstance(x, list):
        return "、".join(x)
    return x if x is not None and x != "" else PENDING


def write(name, s):
    (OUT / name).write_text(s.rstrip() + "\n", encoding="utf8")


def network(db, ps):
    names = {p["id"]: p for p in ps}
    edges = [
        (names[a], names[b], s)
        for a, b, s in db.execute("SELECT * FROM edges")
        if a in names and b in names
    ]
    links = []
    for a, b, s in edges:
        links.append(
            f"{a.get('arxiv', a['title'])} → {b.get('arxiv', b['title'])} （{s}）"
        )
    return edges, links


def link(p):
    url = p.get("原文", "")
    title = escape(p["title"])
    return (
        f'<a href="{escape(url)}">{title}</a>' if url.startswith("https://") else title
    )


def document(title, body):
    return f"""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
    <title>{title}</title><style>body{{font:16px/1.65 system-ui;background:#f1f6fa;color:#152d43;margin:4% auto;width:92%;max-width:1060px}}
    details,article,section{{background:white;padding:16px;margin:10px 0;border-radius:10px;overflow-wrap:anywhere}}
    a,b{{color:#00675f}} summary{{cursor:pointer;font-weight:bold}} input{{width:92%;padding:12px}}pre{{white-space:pre-wrap}}td{{padding:6px;vertical-align:top}}td:first-child{{min-width:7em;color:#526778}}</style>
    <h1>{title}</h1>{TODAY} · {WARN}{body}</html>"""


def details(ps):
    with open("data/deep.tsv", encoding="utf8") as f:
        notes = {r["编号"]: r for r in csv.DictReader(f, delimiter="|")}
    result = "# 核心论文精读\n\n仅依据摘要，未独立核查原始数据。章节、公式、图号均待全文复核。\n"
    for i, p in enumerate(ps[:10], 1):
        a = p.get("arxiv")
        result += f"\n## {i}. [{p['title']}]({p.get('原文', '')})\n\n"
        n = notes.get(a)
        if not n:
            result += "尚无人工精读，请核对原文。\n"
            continue
        answers = [
            ("研究问题", n["问题"]),
            ("既有局限（解读）", n["局限"]),
            ("新方法", p["创新点"]),
            ("模型与方程线索", p["模型"] + "，" + p["方法"]),
            ("非线性来源", n["非线性"]),
            ("泵浦方案", n["泵浦"]),
            ("拓扑指标", n["不变量"]),
            ("作者报告及证据边界", n["验证"]),
            ("实验", "摘要明确报告实验" if p["实验"] else "摘要未明确报告实验"),
            ("电路迁移（推断）", p["电路关系"]),
            ("未验证设想", n["后续"]),
            ("建议定位的内容", n["阅读"]),
        ]
        result += "".join(f"{j}. **{k}**　{v}\n" for j, (k, v) in enumerate(answers, 1))
    return result


def bibliography(ps):
    bib = ris = ""
    for p in ps:
        published = bool(p.get("期刊") and p["期刊"].lower() != "arxiv")
        kind = "article" if published else "misc"
        bib += "@" + kind + "{radar" + str(p["id"]) + ",\n"
        ris += "TY  - " + ("JOUR" if published else "UNPB") + "\n"
        for a in p.get("作者", []):
            ris += "AU  - " + a + "\n"
        for key, k, tag in [
            ("title", "title", "TI"),
            ("author", "作者", None),
            ("journal", "期刊", "JO"),
            ("year", "年份", "PY"),
            ("doi", "doi", "DO"),
            ("url", "原文", "UR"),
            ("eprint", "arxiv", "AN"),
            ("abstract", "abstract", "AB"),
        ]:
            if not p.get(k):
                continue
            v = " and ".join(p[k]) if k == "作者" else " ".join(str(p[k]).split())
            if tag:
                ris += tag + "  - " + v + "\n"
            clean = re.sub(r"([%&#])", r"\\\1", v)
            bib += f"  {key} = {{{clean}}},\n"
        if p.get("arxiv"):
            bib += "  archivePrefix = {arXiv},\n"
        bib += "}\n\n"
        ris += "ER  -\n\n"
    write("references.bib", bib)
    write("references.ris", ris)


def export(db, ps):
    OUT.mkdir(exist_ok=True)
    header = [LABEL.get(k, k) for k in FIELDS]

    def line(p):
        return [
            (
                "'" + x
                if isinstance(x, str) and x.startswith(("=", "+", "-", "@"))
                else x
            )
            for x in (val(p, k) for k in FIELDS)
        ]

    with (OUT / "论文数据库.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(map(line, ps))
    book = Workbook()
    book.remove(book.active)
    summary = ""
    for name, b in boards(ps).items():
        ws = book.create_sheet(name)
        ws.append(header)
        for p in b:
            ws.append(line(p))
        ws.freeze_panes = "C2"
        ws.auto_filter.ref = ws.dimensions
        for c in ws[1]:
            c.font = Font(color="FFFFFF", bold=True)
            c.fill = PatternFill("solid", fgColor="10655E")
            ws.column_dimensions[get_column_letter(c.column)].width = (
                44 if c.column <= 3 else 20
            )
        summary += (
            f"<details><summary>{name} · {len(b)}</summary><ol>"
            + "".join(f"<li>{p['综合评分']}　{link(p)}</li>" for p in b)
            + "</ol></details>"
        )
    book.save(OUT / "论文综合推荐.xlsx")
    bibliography(ps)
    write("核心论文精读.md", details(ps))
    edges, links = network(db, ps)
    graph = "<p>箭头从引用者指向参考文献。只显示有来源的边。</p>"
    for a, b, s in edges:
        graph += (
            f"<article>{link(a)}<h2>↓ 引用</h2>{link(b)}<p>{escape(s)}</p></article>"
        )
    write("文献引用网络.html", document("文献引用网络", graph))
    timeline = (
        Path("data/context.md").read_text(encoding="utf8")
        + "\n\n## 已核实引用方向\n\n"
        + "\n".join("- " + s for s in links)
        + "\n\n## 时间线（按可用日期）\n\n"
    )
    for p in sorted(ps, key=when):
        timeline += (
            f"- {when(p)} · [{p['title']}]({p.get('原文', '')}) — {val(p, '结论')}\n"
        )
    write("研究发展脉络.md", timeline)
    route = "# 推荐阅读顺序\n\n先建立线性位移基准，再解释非线性分支，最后选择电路映射和前沿实验。\n"
    for i, stage in enumerate(STAGES, 1):
        route += f"\n## {i}. {stage}\n\n"
        for p in sorted(ps, key=lambda q: q.get("arxiv", "")):
            if p.get("阶段") == str(i):
                route += f"- [{p['title']}]({p['原文']}) — {p['推荐理由']}\n"
    write("推荐阅读顺序.md", route)
    report = (
        f'<p>{len(ps)} 篇 · <a href="文献引用网络.html">查看引文</a></p>'
        + summary
        + '<h2>论文详情</h2><input placeholder="搜索题名、作者、模型…" oninput="for(let e of document.querySelectorAll(\'article\'))e.hidden=!e.textContent.toLowerCase().includes(this.value.toLowerCase())">'
    )
    for i, p in enumerate(ps, 1):
        report += f"<article><b>{i:02}　{p['综合评分']} 分 · 覆盖 {p['评分覆盖']}</b><br>{link(p)}<p>{escape(p['推荐理由'])}</p><details><summary>书目、摘要与评分</summary><table>"
        for h, k in zip(header, FIELDS):
            report += f"<tr><td>{h}</td><td>{escape(str(val(p, k)))}</td></tr>"
        report += "</table></details></article>"
    write("论文推荐报告.html", document("拓扑电路 · 孤子泵浦文献雷达", report))
