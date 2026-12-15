"""Small public-metadata search for thesis screening. No account or packages needed."""
import argparse
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


def fetch(endpoint, params):
    url = endpoint + "?" + urlencode(params)
    request = Request(url, headers={"User-Agent": "ThesisPaperSearch/1.0"})
    for attempt in range(2):
        try:
            with urlopen(request, timeout=18) as response:
                return response.read()
        except (URLError, OSError):
            if attempt:
                raise
            time.sleep(3.5)


def clean(value):
    return " ".join(str(value or "").split())


def crossref(query, since, limit):
    params = {"query.bibliographic": query, "rows": limit,
              "filter": "type:journal-article,type:proceedings-article"}
    if since:
        params["filter"] += f",from-pub-date:{since}-01-01"
    data = json.loads(fetch("https://api.crossref.org/works", params))
    types = {"proceedings-article": "CPAPER", "journal-article": "JOUR"}
    rows = []
    for item in data["message"]["items"]:
        title = clean((item.get("title") or [""])[0])
        if not title:
            continue
        dates = item.get("published", {}).get("date-parts") or [[]]
        year = dates[0][0] if dates[0] else None
        authors = [a.get("name") or ", ".join(filter(None, [a.get("family"), a.get("given")]))
                   for a in item.get("author", [])]
        kind = item.get("type", "")
        rows.append(dict(source="Crossref", title=title, year=year, authors=authors,
                         doi=item.get("DOI", ""), url=item.get("URL", ""),
                         venue=(item.get("container-title") or [""])[0],
                         kind=kind, ris_type=types.get(kind, "GEN")))
    return rows


def arxiv(query, since, limit):
    # Quote each word as search text rather than interpreting it as field syntax.
    terms = re.findall(r"[\w-]+", query)
    if not terms:
        raise ValueError("arXiv requires at least one search term")
    expr = " AND ".join(f'all:"{word}"' for word in terms)
    if since:
        expr += f" AND submittedDate:[{since}01010000 TO {dt.date.today():%Y%m%d}2359]"
    feed = ET.fromstring(fetch("https://export.arxiv.org/api/query", {
        "search_query": expr, "max_results": limit, "sortBy": "relevance"}))
    if feed.tag != "{http://www.w3.org/2005/Atom}feed":
        raise ValueError("Unexpected arXiv response")
    rows = []
    for entry in feed.findall("{*}entry"):
        url = entry.findtext("{*}id", "").replace("http://arxiv.org/", "https://arxiv.org/")
        title = clean(entry.findtext("{*}title"))
        if title.lower() == "error" or "/api/errors" in url:
            raise ValueError(clean(entry.findtext("{*}summary"))[:200])
        if not title:
            continue
        authors = [clean(a.findtext("{*}name")) for a in entry.findall("{*}author")]
        year = int(entry.findtext("{*}published")[:4])
        # A publisher DOI in the feed can point to another version. Keep it separate.
        rows.append(dict(source="arXiv", title=title, year=year, authors=authors,
                         url=url, doi="", related_doi=entry.findtext("{*}doi", ""),
                         venue="arXiv", kind="arXiv record", ris_type="GEN"))
    return rows


def ris_record(paper):
    fields = [("TY", paper["ris_type"]), ("TI", paper["title"])]
    fields.extend(("AU", author) for author in paper["authors"])
    venue_tag = "JO" if paper["ris_type"] == "JOUR" else "T2"
    fields.extend([("PY", paper["year"]), (venue_tag, paper["venue"]),
                   ("DO", paper["doi"]), ("UR", paper["url"]), ("DB", paper["source"])])
    if paper["source"] == "arXiv":
        fields.append(("N1", "arXiv version. Check the final publication separately."))
    return "".join(f"{key}  - {clean(value)}\n" for key, value in fields if clean(value)) + "ER  - \n\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("--since", type=int, help="Minimum publication or submission year")
    parser.add_argument("--limit", type=int, default=5, help="Maximum records per source (1-50)")
    parser.add_argument("--ris", type=Path, help="Write a new RIS file for Zotero")
    args = parser.parse_args()
    if not args.query.strip() or not 1 <= args.limit <= 50:
        parser.error("Use a search phrase and a limit of 1 to 50.")
    if args.since is not None and not 1000 <= args.since <= dt.date.today().year:
        parser.error("Invalid year.")
    if args.ris and (args.ris.suffix.lower() != ".ris" or args.ris.exists()):
        parser.error("Choose a new .ris file to avoid overwriting existing data.")
    records, errors, seen = [], {}, set()
    for provider in (crossref, arxiv):
        try:
            results = provider(args.query.strip(), args.since, args.limit)
        except (URLError, OSError, ET.ParseError, ValueError, KeyError, TypeError, IndexError) as exc:
            errors[provider.__name__] = str(exc)
            continue
        for row in results:
            ident = (row["doi"] or row["url"]).casefold()
            if ident and ident in seen:
                continue
            if ident:
                seen.add(ident)
            records.append(row)
    if records and args.ris:
        with args.ris.open("x", encoding="utf-8", newline="\r\n") as out:
            out.writelines(ris_record(p) for p in records)
    print(json.dumps({"date": dt.date.today().isoformat(), "query": args.query,
                      "since": args.since, "limit_per_source": args.limit,
                      "errors": errors, "count": len(records), "records": records},
                     ensure_ascii=False, indent=2))
    return 1 if len(errors) == 2 else 0


if __name__ == "__main__":
    sys.exit(main())
