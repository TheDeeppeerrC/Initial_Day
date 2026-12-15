# Topological Paper Radar

面向拓扑电路与孤子泵浦的 Python 文献雷达。无需大模型密钥。先看 [推荐阅读顺序](outputs/推荐阅读顺序.md)、[前十精读](outputs/核心论文精读.md) 和 [研究脉络](outputs/研究发展脉络.md)。下载 outputs 目录后双击「论文推荐报告.html」，可离线搜索并展开详情。PDF 与原文跳转需要网络。

## Windows PowerShell

从仓库根目录执行，推荐 Python 3.12。直接调用虚拟环境解释器可避免 PowerShell 激活限制。

```powershell
cd Topological_Paper_Radar
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py --offline
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Linux 或 macOS 在本目录执行以下命令。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python main.py --offline
python -m streamlit run app.py
```

网页权重仅用于当前浏览。永久权重、种子、查询、缓存小时、低引阈值在 config.yaml。SQLite 中的收藏、已读和备注按论文保存，供同一数据库的使用者共享。**数据库随项目提供，请勿把含私人备注的修改提交到 GitHub**。更新前备份 data/papers.db。输出文件不包含个人标记。

## 更新与复核

停止网页后执行下列命令。Windows 将 python 替换为 .\.venv\Scripts\python.exe。

- `python main.py` 查询五个官方接口，按 DOI、去版本的 arXiv ID 和规范化标题合并，优先保留发表版。首次空库自动加载 data/snapshot.json 和 notes.tsv。按日保存更新记录，同日重复运行覆盖该日同一篇快照。重新导出会替换 outputs 中同名文件。
- `python main.py --month 2612` 通过 api.github.com 和 raw.githubusercontent.com 更新指定 YYMM 的 ArxivDB 题名候选，不依赖官方 API。每月可重复执行，先复查上月以覆盖延迟。镜像缓存 24 小时。仅标题与摘要匹配的自动结果可能误收，需人工核查。
- `python main.py --offline` 仅使用现有数据库。新增论文未精读时保留待评估字段。中文解读和路线基于本次精选，未来新增论文不会自动生成主观分析。
- `python -m src.verify` 对照镜像或 24 小时内的本地分片复核 23 条题名、作者和摘要。首次下载涉及多个分片。
- `python -m unittest discover -s tests -v` 检验离线数据、去重、状态保存、评分、导出、双向请求控制流程及网页。测试使用独立数据库。Zotero 可用文件菜单导入 outputs/references.bib 或 references.ris，任选一种以免重复。

可在系统环境变量或云端密钥设置配置 OPENALEX_API_KEY、S2_API_KEY。仅发送给对应数据库，切勿提交密钥。官方检索地址为 api.openalex.org、api.semanticscholar.org、api.crossref.org、export.arxiv.org、www.ebi.ac.uk。云端本次均在 HTTPS CONNECT 阶段返回代理 403，arxiv.org、journals.aps.org 也受限。请在环境设置审核并保存网络草稿、发布后重跑 `python main.py`。域名放行不保证上游配额或认证成功。缓存默认 24 小时，每个域名至少间隔 1 秒，arXiv 为 3.2 秒，瞬时故障最多尝试三次，拒绝访问则跳过该域名。

OpenAlex 获取种子的参考文献、前 100 条施引、前三位作者的主题作品和前五条相似作品。Semantic Scholar 查询每个方向前 100 条。只保留主题匹配，未进行穷尽分页。网络图只有有出处的有向边。缺失标识符及大幅改题可能造成漏合并，同名异文需复核。

## 2026-12-15 检索记录

本次在 [ArxivDB](https://github.com/guanqun-yang/ArxivDB/tree/a23bcfcd4b293be492b4e6f16a6cd0e2034275f1/data) 的 2015 至 2026 年 12 月共 302 个分片中用 src/mirror.py 题名表达式筛得 265 条初选，人工选取 23 条，另加入 1 篇有引用证据的后续研究。镜像可能滞后，编号月份仅作近似时间。按 Marius Jürgensen 姓名匹配到六条候选，包括多带分数泵和无序泵，未据此推定机构关系。报告仅对这 24 篇排序，未覆盖所有检索候选。

|种子|核验结果|
|---|---|
|1 高维陈不变量|未命中。不能以线性四维实验替代|
|2 量子化非线性泵|2106.14128，与 [OpenAlex 记录 W3188322823 的公开快照](https://github.com/realdeepresearch/realdeepresearch.github.io/blob/main/assets/abstract_umap_clusters_details/cluster_175.json) 的题名、作者和参考文献出版信息相符，DOI 来自快照|
|3 陈数与孤子运动|2110.08696，忽略开头 The 后匹配|
|4 分数泵|2201.08258，题名匹配|
|5 非线性光子与超冷混合物|2110.13075 内容与作者线索相符，题名不同，暂不认定为正式版|
|6 综述|2210.02050，与 [OpenAlex W4313592783 快照](https://github.com/FelixJiashengFu/university-science-research-network/blob/main/stanford/data/raw/openalex/works/A5055504537.jsonl) 题名匹配，快照给出 DOI、期刊、2023 年和 274 次历史引用|

[2307.12865 的正文与元数据](https://github.com/ndthanh308/IntroDS_LAB/tree/main/23127538_data/2307-12865) 中 Main.tex 引言及文末书目和 references.json 共同支持三条边，分别指向 2106.14128、2110.14472 和 2209.05999。由此确认种子二的一篇施引文献，并回查了该施引文献的参考文献。**种子本身的完整双向追踪尚未完成**。其余关系为内容比较。除这段引用核查外，精读仅依摘要，中文摘要为概述，未核查全文公式和图号。PDF 是按 arXiv ID 生成的公开地址，未逐一验证下载。仅三条记录有源数据给出的 DOI。未编造机构、通讯作者及出版日。

## 评分与解读

- 题名和摘要关键词规则见 src/core.py 的 classify。核心孤子泵及非线性或时变电路优先，普通泵浦理论次之。年均引用为引用数除以至少一年的可用年龄，影响比例为 min(1, ln(1+年均引用)/ln(51))。唯一引用量为历史快照，获取日是本地读取日期，实际统计时间未知，年均值仅供粗估。其余 23 条不计影响力，也不进入低引榜。
- 前沿性按四年半衰期衰减。优先使用在线日期、卷期日期、书目年份，缺失时用预印本公开日或编号年月。边界月份或年份若无法确认在窗口内则保守排除。正式日期与预印本日期分列。
- 创新和电路借鉴为 Codex 依据摘要给出的主观系数，详见 data/notes.tsv 的 novel、transfer 及理由。直接突破已有机制或直接可测的电路方案接近 1，仍需模型转换的较低。实验和经典标签依本次人工核读，经典榜另要求超过五年。无期刊加分。
- 默认权重 40、20、15、15、10。综合分 = 100 × 已知分项之和 / 已知权重之和。评分覆盖为参与计算的权重和，默认前十均为 80。不同覆盖度不宜直接比较。前十分析依据在 data/deep.tsv。缺失项标记待评估，未获取引用不等于零引用。
