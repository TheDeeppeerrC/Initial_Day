import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from main import import_snapshot
from src.core import CFG, boards, classify, connect, norm, rank, rows, save
from src.export import export
from src.search import trace


class Radar(unittest.TestCase):
    def setUp(self):
        self.db = connect(":memory:")
        import_snapshot(self.db)
        self.addCleanup(self.db.close)

    def test_import(self):
        self.db.execute("update papers set star=1, done=1,note='保留' where id=1")
        import_snapshot(self.db)
        self.assertEqual(
            self.db.execute("select star,done,note from papers where id=1").fetchone(),
            (1, 1, "保留"),
        )
        self.assertEqual(len(rows(self.db)), 24)
        self.assertEqual(self.db.execute("select count(*) from edges").fetchone()[0], 3)
        self.assertEqual(
            self.db.execute("select count(*) from history").fetchone()[0], 24
        )

    def test_matches(self):
        ps = rank(self.db)
        self.assertEqual(
            [any(norm(p["title"]) == norm(t) for p in ps) for t in CFG["seeds"]],
            [False, True, True, True, False, True],
        )
        p = next(p for p in ps if p["arxiv"] == "2106.14128")
        self.assertEqual((p["年份"], p["doi"]), (2021, "10.1038/s41586-021-03688-9"))
        self.assertIn("spontaneous symmetry breaking", p["abstract"])
        for key in ["doi", "arxiv", "title"]:
            self.assertEqual(
                save(
                    self.db,
                    {
                        "title": p["title"].upper()
                        if key == "title"
                        else p["title"] + " ",
                        key: p[key],
                    },
                ),
                p["id"],
            )
        self.assertEqual(len(rows(self.db)), 24)

    def test_scores(self):
        ps = rank(self.db)
        self.assertTrue(all(0 <= p["综合评分"] <= 100 for p in ps))
        self.assertEqual(len(boards(ps)["电路实验"]), 3)
        self.assertFalse(boards(ps)["高相关低引新作"])
        self.assertEqual([p["引用量"] for p in ps if "引用量" in p], [274])
        self.assertFalse(classify({"title": "ordinary laser pumping of solitons"}))
        w = {k: int(k == "影响力") * 100 for k in CFG["weights"]}
        self.assertEqual(len(rank(self.db, w)), 1)

    def test_trace_control_flow_only(self):
        # 仅在内存中用真实书目检查两个方向的接口解析，不把测试边导入成果。
        p = next(p for p in rank(self.db) if p["arxiv"] == "2106.14128")

        def response(url, **kwargs):
            return (
                {
                    "data": [
                        {
                            "citingPaper": {
                                "title": "Observation of $π$ solitons in oscillating waveguide arrays"
                            }
                        }
                    ]
                }
                if url.endswith("citations")
                else {"data": []}
            )

        with patch("src.search.api", side_effect=response) as api:
            trace(self.db, p["id"], {"s2": "test"})
            self.assertEqual(
                [c.args[0].split("/")[-1] for c in api.call_args_list],
                ["citations", "references"],
            )

    def test_exports(self):
        with (
            tempfile.TemporaryDirectory(dir="data") as d,
            patch("src.export.OUT", Path(d)),
        ):
            export(self.db, rank(self.db))
            out = Path(d)
            self.assertEqual(len(list(out.iterdir())), 9)
            book = load_workbook(out / "论文综合推荐.xlsx")
            self.assertEqual(len(book.sheetnames), 8)
            self.assertEqual(book.worksheets[0].max_row, 25)
            with (out / "论文数据库.csv").open(encoding="utf-8-sig") as f:
                self.assertEqual(len(list(csv.DictReader(f))), 24)
            for ext, mark in [("bib", "@"), ("ris", "TY  - ")]:
                self.assertEqual(
                    sum(
                        s.startswith(mark)
                        for s in (out / ("references." + ext))
                        .read_text(encoding="utf8")
                        .splitlines()
                    ),
                    24,
                )
            self.assertEqual(
                (out / "核心论文精读.md").read_text(encoding="utf8").count("12. **"), 10
            )

    def test_ui(self):
        with tempfile.TemporaryDirectory(dir="data") as d:
            path = Path(d) / "papers.db"
            db = connect(path)
            import_snapshot(db)
            with patch("src.core.connect", side_effect=lambda: connect(path)):
                app = AppTest.from_file(
                    str(Path("app.py").resolve()), default_timeout=20
                ).run()
                self.assertFalse(app.exception)
                app.text_input[0].set_value("2106.14128").run()
                self.assertEqual(app.subheader[0].value, "1 篇论文")
                app.text_area[0].set_value("保留标记")
                app.checkbox[0].check()
                app.button[0].click().run()
                self.assertFalse(app.exception)
                self.assertEqual(
                    db.execute(
                        "select star from papers where note='保留标记'"
                    ).fetchone(),
                    (1,),
                )
            db.close()
