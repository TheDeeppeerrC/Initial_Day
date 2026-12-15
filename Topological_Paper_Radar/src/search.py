"""公共接口与一轮引文追踪。缓存键不包含凭据。"""

import hashlib
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

import requests

from .core import CFG, TODAY, classify, norm, rows, save

OA = "https://api.openalex.org/works"
SS = "https://api.semanticscholar.org/graph/v1/paper/"
last = {}
blocked = set()
retrieved = {}


def get(url, **params):
    host = url.split("/")[2]
    path = Path(".cache") / hashlib.sha256((url + str(params)).encode()).hexdigest()
    path.parent.mkdir(exist_ok=True)
    if path.exists() and time.time() - path.stat().st_mtime < CFG["cache_hours"] * 3600:
        retrieved[host] = date.fromtimestamp(path.stat().st_mtime)
        return path.read_text(encoding="utf8")
    if host in blocked:
        return ""
    headers = {}
    if url.startswith(OA) and os.getenv("OPENALEX_API_KEY"):
        params["api_key"] = os.environ["OPENALEX_API_KEY"]
    if url.startswith(SS) and os.getenv("S2_API_KEY"):
        headers["x-api-key"] = os.environ["S2_API_KEY"]
    for attempt in range(3):
        time.sleep(
            max(
                0,
                last.get(host, 0) + (3.2 if "arxiv" in host else 1) - time.monotonic(),
            )
        )
        last[host] = time.monotonic()
        try:
            r = requests.get(url, params=params, headers=headers, timeout=20)
            if r.status_code in (400, 404, 422):
                print(host, r.status_code)
                return ""
            r.raise_for_status()
            s = r.content.decode("utf8")
            if "arxiv" in host:
                ET.fromstring(s)
            else:
                json.loads(s)
            path.write_text(s, encoding="utf8")
            retrieved[host] = TODAY
            return s
        except (requests.RequestException, ValueError, ET.ParseError) as e:
            print(
                host,
                type(e).__name__,
                getattr(getattr(e, "response", None), "status_code", None)
                or ("403 CONNECT" if "403" in str(e) else ""),
            )
            if any(code in str(e) for code in ("403", "401")):
                break
            time.sleep(2**attempt)
    blocked.add(host)
    return ""


def api(url, **kw):
    return json.loads(get(url, **kw) or "{}")


def cited(source, n):
    host = {
        "OpenAlex": "api.openalex.org",
        "Crossref": "api.crossref.org",
        "Semantic Scholar": "api.semanticscholar.org",
    }[source]
    return (
        {"引用来源": source, "引用获取日": str(retrieved.get(host, TODAY)), "引用量": n}
        if n is not None
        else {}
    )


def oa(x):
    authors = x.get("authorships") or []
    names = lambda a: (a.get("author") or {}).get("display_name") or ""
    idx = x.get("abstract_inverted_index") or {}
    loc = x.get("primary_location") or {}
    return dict(
        title=x.get("title"),
        doi=x.get("doi"),
        作者=[names(a) for a in authors],
        通讯作者=[names(a) for a in authors if a.get("is_corresponding")],
        机构=sorted(
            {
                i["display_name"]
                for a in authors
                for i in a.get("institutions", [])
                if i.get("display_name")
            }
        ),
        abstract=" ".join(
            w for _, w in sorted((i, w) for w, ids in idx.items() for i in ids)
        ),
        年份=x.get("publication_year"),
        期刊=(loc.get("source") or {}).get("display_name"),
        PDF=(x.get("best_oa_location") or {}).get("pdf_url"),
        来源=["OpenAlex"],
        oa=x.get("id"),
        **cited("OpenAlex", x.get("cited_by_count")),
    )


def s2(x):
    ids = x.get("externalIds") or {}
    return dict(
        title=x.get("title"),
        doi=ids.get("DOI"),
        arxiv=ids.get("ArXiv"),
        作者=[a["name"] for a in x.get("authors", [])],
        年份=x.get("year"),
        abstract=x.get("abstract"),
        PDF=(x.get("openAccessPdf") or {}).get("url"),
        来源=["Semantic Scholar"],
        s2=x.get("paperId"),
        **cited("Semantic Scholar", x.get("citationCount")),
    )


def cross(x):
    def part(k):
        return "-".join(
            str(n).zfill(2) for n in x.get(k, {}).get("date-parts", [[]])[0] if n
        )

    return dict(
        title=(x.get("title") or [""])[0],
        doi=x.get("DOI"),
        期刊=(x.get("container-title") or [""])[0],
        作者=[
            " ".join([a.get("given", ""), a.get("family", "")]).strip()
            for a in x.get("author", [])
        ],
        在线发表=part("published-online"),
        卷期日期=part("published-print"),
        年份=part("published")[:4],
        abstract=re.sub("<[^>]+>", "", x.get("abstract", "")),
        来源=["Crossref"],
        **cited("Crossref", x.get("is-referenced-by-count")),
    )


def arxiv(s):
    if s:
        for x in ET.fromstring(s).findall("{*}entry"):
            yield {
                "title": " ".join(x.findtext("{*}title", "").split()),
                "arxiv": x.findtext("{*}id", "").split("/abs/")[-1],
                "doi": x.findtext("{*}doi"),
                "作者": [a.text for a in x.findall("{*}author/{*}name")],
                "预印本首次公开": x.findtext("{*}published", "")[:10],
                "abstract": x.findtext("{*}summary"),
                "来源": ["arXiv"],
            }


def pmc(x):
    return {
        "title": x.get("title"),
        "doi": x.get("doi"),
        "年份": x.get("pubYear"),
        "期刊": x.get("journalTitle"),
        "作者": x.get("authorString", "").strip(".").split(", "),
        "abstract": x.get("abstractText"),
        "来源": ["Europe PMC"],
    }


fields = "title,authors,year,externalIds,citationCount,abstract,openAccessPdf"


def search(q):
    yield from (oa(x) for x in api(OA, search=q, per_page=12).get("results", []))
    yield from (
        s2(x)
        for x in api(SS + "search", query=q, limit=10, fields=fields).get("data", [])
    )
    yield from (
        cross(x)
        for x in api("https://api.crossref.org/works", **{"query.title": q, "rows": 10})
        .get("message", {})
        .get("items", [])
    )
    yield from arxiv(
        get(
            "https://export.arxiv.org/api/query",
            search_query='all:"' + q + '"',
            max_results=10,
        )
    )
    yield from (
        pmc(x)
        for x in api(
            "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
            query='"' + q + '"',
            format="json",
            resultType="core",
        )
        .get("resultList", {})
        .get("result", [])
    )


def trace(db, i, x):
    def link(p, forward):
        if p.get("title") and classify(p):
            j = save(db, p)
            if j != i:
                db.execute(
                    "INSERT OR IGNORE INTO edges VALUES(?,?,?)",
                    (*((j, i) if forward else (i, j)), p["来源"][0]),
                )

    if x.get("oa"):
        key = x["oa"].split("/")[-1]
        info = api(OA + "/" + key)
        refs = info.get("referenced_works", [])
        for start in range(0, len(refs), 50):
            ids = "|".join(r.split("/")[-1] for r in refs[start : start + 50])
            for r in api(OA, filter="ids.openalex:" + ids, per_page=50).get(
                "results", []
            ):
                link(oa(r), False)
        for r in api(OA, filter="cites:" + key, per_page=100).get("results", []):
            link(oa(r), True)
        for author in info.get("authorships", [])[:3]:
            aid = author["author"].get("id")
            if aid:
                for r in api(
                    OA,
                    filter="authorships.author.id:" + aid.split("/")[-1],
                    search="topological pumping",
                ).get("results", []):
                    if r.get("title") and classify(oa(r)):
                        save(db, oa(r))
        for rid in info.get("related_works", [])[:5]:
            r = oa(api(OA + "/" + rid.split("/")[-1]))
            if r["title"] and classify(r):
                save(db, r)
    if x.get("s2"):
        for direction, key in [
            ("citations", "citingPaper"),
            ("references", "citedPaper"),
        ]:
            for entry in api(
                SS + x["s2"] + "/" + direction, fields=fields, limit=100
            ).get("data", []):
                link(s2(entry.get(key) or {}), direction == "citations")


def update(db):
    traced = set()
    for i, x in rows(db).items():
        if any(norm(t) == norm(x["title"]) for t in CFG["seeds"]):
            trace(db, i, x)
            traced.update(x[k] for k in ("oa", "s2") if x.get(k))
    for q in CFG["seeds"] + CFG["queries"]:
        for p in search(q):
            if not p.get("title") or not classify(p):
                continue
            i = save(db, p)
            if q in CFG["seeds"] and norm(p["title"]) == norm(q):
                identifier = p.get("oa") or p.get("s2")
                if identifier and identifier not in traced:
                    trace(db, i, p)
                    traced.add(identifier)
        db.commit()
    print("未能连接", sorted(blocked))
