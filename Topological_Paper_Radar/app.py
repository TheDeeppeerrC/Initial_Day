from collections import Counter

import pandas as pd
import streamlit as st

from src.core import CFG, FIELDS, boards, connect, rank, when
from src.export import LABEL, WARN, network, val

st.set_page_config(page_title="拓扑论文雷达", layout="wide")
st.title("拓扑电路 · 孤子泵浦")
st.caption(WARN)
db = connect()
with st.sidebar:
    st.header("评分权重")
    weights = {k: st.slider(k, 0, 100, v) for k, v in CFG["weights"].items()}
    if not sum(weights.values()):
        st.warning("请至少保留一个非零权重")
        st.stop()
    ps = rank(db, weights)
    if not ps:
        st.info("请先运行 python main.py --offline")
        st.stop()
    choices = boards(ps)
    name = st.selectbox("排行榜", ["全部", *choices])
    subset = choices.get(name, ps)
    q = st.text_input("关键词搜索")
    subset = [p for p in subset if q.casefold() in str(p).casefold()]
    for k in ["年份", "方向", "平台", "期刊"]:
        selected = st.multiselect(k, sorted({str(val(p, k)) for p in ps}))
        if selected:
            subset = [p for p in subset if str(val(p, k)) in selected]
    sort = st.selectbox("降序排列", ["综合评分", "引用量", "相关性", "发表时间"])
    subset.sort(
        key=when if sort == "发表时间" else lambda p: p.get(sort, -1), reverse=True
    )
    marks = {
        i: (star, done, note)
        for i, star, done, note in db.execute("SELECT id,star,done,note FROM papers")
    }
    if st.checkbox("只看收藏"):
        subset = [p for p in subset if marks[p["id"]][0]]
    if st.checkbox("只看未读"):
        subset = [p for p in subset if not marks[p["id"]][1]]
a, b, c = st.tabs(["推荐与详情", "引用网络", "时间线与统计"])
with a:
    st.subheader(f"{len(subset)} 篇论文")
    if subset:
        st.dataframe(
            [
                {
                    k: p.get(k)
                    for k in [
                        "综合评分",
                        "评分覆盖",
                        "中文标题",
                        "title",
                        "年份",
                        "引用量",
                        "方向",
                        "平台",
                    ]
                }
                for p in subset
            ],
            hide_index=True,
        )
        p = st.selectbox("选择论文", subset, format_func=lambda p: p["title"])
        i = p["id"]
        if p.get("原文", "").startswith("https://"):
            st.link_button("DOI / 原文", p["原文"])
        if p.get("PDF", "").startswith("https://"):
            st.link_button("开放 PDF", p["PDF"])
        star, done, note = marks[i]
        with st.form(str(i)):
            star = st.checkbox("收藏", bool(star))
            done = st.checkbox("已读", bool(done))
            note = st.text_area("个人备注", note)
            if st.form_submit_button("保存标记"):
                db.execute(
                    "UPDATE papers SET star=?,done=?,note=? WHERE id=?",
                    (star, done, note, i),
                )
                db.commit()
                st.success("已保存")
        for k in FIELDS:
            st.text(f"{LABEL.get(k, k)}　{val(p, k)}")
with b:
    st.caption("全库 · 箭头从引用者指向被引用者")
    edges, links = network(db, ps)
    if edges:
        import graphviz

        g = graphviz.Digraph()
        for x, y, s in edges:
            for item in (x, y):
                g.node(str(item["id"]), item.get("中文标题", item["title"]))
            g.edge(str(x["id"]), str(y["id"]))
        st.graphviz_chart(g)
        for line in links:
            st.text(line)
with c:
    st.caption("按当前筛选统计，缺正式日期时使用预印本或编号年份")
    counts = Counter(str(val(p, "年份")) for p in subset)
    if counts:
        st.bar_chart(pd.DataFrame({"篇数": dict(sorted(counts.items()))}))
    for p in sorted(subset, key=when):
        st.text(f"{when(p)}　{p['title']}\n{val(p, '结论')}")
db.close()
