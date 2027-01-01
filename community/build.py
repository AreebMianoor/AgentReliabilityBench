"""Build static pages from reviewed local records. No remote data or API token."""
import json
import re
from datetime import date
from html import escape
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent
REPO = "https://github.com/AreebMianoor/AgentReliabilityBench"


def evidence(data):
    date.fromisoformat(data["as_of"])
    if data["maintainer"] != "AreebMianoor":
        raise ValueError("Unexpected maintainer")
    ids, names, entries = set(), set(), []
    counts = {"match": 0, "discrepancy": 0}
    for group, kind in (("contributions", "pull"), ("reports", "issues")):
        for item in data[group]:
            number, handle = item["number"], item["credit"]
            if type(number) is not int or number < 1 or number in ids:
                raise ValueError("Bad or repeated GitHub number")
            ids.add(number)
            credit = "Credit withheld"
            if handle is not None:
                if not re.fullmatch(r"[a-zA-Z0-9-]{1,39}", handle) or handle.lower() == "areebmianoor":
                    raise ValueError("Invalid external credit")
                names.add(handle.lower())
                credit = f'<a href="https://github.com/{handle}">@{handle}</a>'
            label = "Merged contribution"
            if group == "reports":
                result = item["result"]
                if result not in counts or item["independent"] is not True:
                    raise ValueError("Expected a reviewed independent report")
                counts[result] += 1
                label = "Independent " + result
            entries.append(f'<li>{credit} · <a href="{REPO}/{kind}/{number}">{label} #{number}</a></li>')
    empty = '<li>No reviewed external entries yet. A documented discrepancy is welcome.</li>'
    return dict(people=len(names), matches=counts["match"], differences=counts["discrepancy"],
                entries="".join(entries) or empty, updated=data["as_of"])


def adoption(stats, citations):
    from urllib.parse import urlparse

    observed = date.fromisoformat(stats["date"])
    parts = []
    for key, label in (("stargazers_count", "Stars"), ("forks_count", "Forks"),
                       ("subscribers_count", "Watchers")):
        if type(stats[key]) is not int or stats[key] < 0:
            raise ValueError("Invalid count")
        parts.append(f'<div><strong id="{key}">{stats[key]}</strong>{label}</div>')
    refs = {}
    for item in citations:
        link = item["url"]
        parsed = urlparse(link)
        if parsed.scheme != "https" or not parsed.hostname or link in refs:
            raise ValueError("Expected a unique HTTPS reference")
        reviewed = date.fromisoformat(item["date"])
        refs[link] = f'<li><a href="{escape(link)}">{escape(item["title"])}</a> · reviewed {reviewed}</li>'
    return dict(metrics="".join(parts), observed=observed, citation_count=len(refs),
                references="".join(refs.values()) or "<li>No external citations verified yet.</li>")


def main():
    data = evidence(json.loads((ROOT / "ledger.json").read_text()))
    data.update(adoption(json.loads((ROOT / "metrics.json").read_text()),
                         json.loads((ROOT / "citations.json").read_text())))
    cards, links = [], []
    for i in range(1, 9):
        code = f"ARB-{i:02}"
        path = f"briefs/{i:02}.md"
        lines = (ROOT / path).read_text().splitlines()
        prefix = f"# {code} · "
        if not lines[0].startswith(prefix):
            raise ValueError(path)
        title = lines[0][len(prefix):]
        category, skills = lines[2].split(" · ")
        links.append(f"- [{code} · {title}]({path}) — {skills}")
        cards.append(f'<article data-group="{escape(category)}"><small>{code} / {escape(category)}</small>'
                     f'<h3><a href="{REPO}/blob/main/community/{path}">{escape(title)}</a></h3>'
                     f'<p>{escape(lines[4])}</p><span>{escape(skills)}</span></article>')
    page = Template((ROOT / "page.html").read_text()).substitute(
        header=(ROOT.parent / "tools/header.html").read_text().replace('href="community.html"', 'href="community.html" aria-current="page"'),
        repo=REPO, cards="\n".join(cards), **data)
    (ROOT.parent / "docs/community.html").write_text(page)
    (ROOT / "README.md").write_text((ROOT / "intro.md").read_text() + "\n" + "\n".join(links) + "\n")


if __name__ == "__main__":
    main()
