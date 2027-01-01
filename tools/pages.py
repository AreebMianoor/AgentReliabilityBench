"""Render trusted project Markdown using Markdown 3.8.2."""
import json
import re
from pathlib import Path
from html import escape

import markdown

docs = Path("docs")
site = "https://areebmianoor.github.io/AgentReliabilityBench/"
repo = "https://github.com/AreebMianoor/AgentReliabilityBench"
author = {"@type": "Person", "name": "Areeb Mianoor", "url": "https://github.com/AreebMianoor"}
dataset = {"@context": "https://schema.org", "@type": "Dataset",
           "name": "Agent Recovery Conformance · 140 scripted SDK trials",
           "description": "Synthetic worker ownership, cancellation and recovery traces across two SDKs and seven schedules.",
           "creator": author, "license": "https://opensource.org/license/mit",
           "version": "0.5.1", "url": site+"paper.html#data",
           "distribution": {"@type": "DataDownload", "encodingFormat": "application/x-ndjson",
                            "contentUrl": "https://raw.githubusercontent.com/AreebMianoor/AgentReliabilityBench/v0.5.1/conformance/live.jsonl"}}
(docs / "dataset.json").write_text(json.dumps(dataset, ensure_ascii=False, indent=2)+"\n")


def meta(kind, url, title, **extra):
    obj = {"@context":"https://schema.org", "@type":kind, "url":url,
           "name":title, "author":author, "inLanguage":"en", **extra}
    return '<script type="application/ld+json">'+json.dumps(obj, ensure_ascii=False)+'</script>'


def render(filename, title, description, body, metadata, source=""):
    url = site + ("" if filename == "index.html" else filename)
    nav = Path("tools/header.html").read_text().replace(
        f'href="{filename}"', f'href="{filename}" aria-current="page"')
    source_link = f'<a href="{repo}/blob/main/{source}">View source</a>' if source else '<a href="dataset.json">Dataset</a>'
    html = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} | AgentReliabilityBench</title>
<meta name="description" content="{escape(description)}">
<link rel="canonical" href="{url}">
<link rel="stylesheet" href="site.css">
<meta property="og:type" content="{'website' if filename == 'index.html' else 'article'}">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(description)}">
<meta property="og:url" content="{url}">
{metadata}
</head><body>
{nav}<main id="main">
{body}
</main>
<footer><a href="https://github.com/AreebMianoor">Areeb Mianoor</a>{source_link}<a href="citation.bib">Cite the paper</a><a href="{repo}/blob/main/LICENSE">MIT license</a></footer>
</body></html>
"""
    (docs / filename).write_text(html)


desc = ("An AI agent can stop waiting while an order still goes through. "
        "Compare 20 controlled handoffs and reproduce the results with two Python SDKs.")
render("index.html", "Can an AI agent still write after cancellation?", desc,
       Path("tools/home.html").read_text(),
       meta("SoftwareSourceCode", site, "AgentReliabilityBench", description=desc,
            codeRepository=repo, programmingLanguage=["Python","TypeScript"],
            license="https://opensource.org/license/mit", isAccessibleForFree=True))
pages = [
    ("retry","research/retry.md","TechArticle","Is a retry safe after the connection drops?",
     "Two Linux VMs, two agent SDKs and an offline release gate for testing duplicate orders and confirmation failures."),
    ("settlement","research/settlement.md","TechArticle","Can a correct payment still produce a false confirmation?",
     "Test duplicate refunds, ownership changes, revoked notifications, premature voice confirmations and recovery budgets."),
    ("booking","research/booking.md","TechArticle","Can a cancelled booking come back?",
     "Explore 680 event orders across five calendar policies. Compare retries, cancellation records and revision checks."),
    ("impact","research/impact.md","TechArticle","Customer impact of AI agent failures",
     "Test booking changes, duplicate orders and repeated voice replies. Estimate rework using your own figures."),
    ("data","research/data.md","DataCatalog","AI agent reliability datasets",
     "Search downloadable synthetic traces for agent recovery, voice delivery, retries and booking changes."),
    ("paper", "research/execution-integrity.md", "ScholarlyArticle", "One order, wrong worker",
     "How a cancelled agent can still save an order. A controlled study of ownership checks in OpenAI Agents SDK and Pydantic AI."),
    ("specification", "spec/README.md", "TechArticle", "Agent Execution Integrity Specification v0.1",
     "Draft rules for checking whether a tool wrote twice or a worker lost permission before a write."),
    ("tools", "tools/guide.md", "TechArticle", "Check agent receipts with the CLI and GitHub Action",
     "Install arb, verify archived trials and check synthetic receipts locally, in CI, in Claude Code or in Codex.")]
urls = [site, site+"community.html"]
for slug, source, kind, title, description in pages:
    url = site+slug+".html"
    urls.append(url)
    body = markdown.markdown(Path(source).read_text(), extensions=["tables","fenced_code"])
    body = body.replace('href="'+site, 'href="')
    body = re.sub(r"<table>\n.*?</table>", lambda match:
                  '<div class="scroll" tabindex="0" role="region" aria-label="Results table">'+
                  match.group()+'</div>', body, flags=re.S)
    head = meta(kind,url,title,headline=title,description=description,datePublished="2027-01-01",
                isAccessibleForFree=True, **({"about":"AI agent cancellation and worker ownership", "associatedMedia":dataset["distribution"]} if slug=="paper" else {}))
    if slug=="data":
        catalog = json.loads((docs/"catalog.json").read_text())
        entries = []
        body += '<label hidden id="search">Search by study or field <input type="search" id="query"></label><p id="matches" aria-live="polite"></p>'
        for item in catalog:
            path = item["path"]
            url_data = (site+path[5:] if path.startswith("docs/") else
                        "https://raw.githubusercontent.com/AreebMianoor/AgentReliabilityBench/06e4f2120709cbf1ea5e51bd074074fb96d55240/"+path)
            fields = ", ".join(item["fields"])
            body += (f'<article><h3><a href="{url_data}">{escape(item["name"])}</a></h3>'
                     f'<small>{item["records"]:,} records · JSONL · {escape(path)}</small>'
                     f'<details><summary>Fields and checksum</summary><p>{escape(fields)}</p>'
                     f'<p>SHA-256 <code>{item["sha256"]}</code></p></details></article>')
            entries.append({"@type":"Dataset","name":item["name"],"creator":author,
                            "description":f'{item["records"]} synthetic records. Fields include {fields}.',
                            "license":"https://opensource.org/license/mit","url":url_data,
                            "distribution":{"@type":"DataDownload","contentUrl":url_data,
                                            "encodingFormat":"application/x-ndjson"}})
        body += '<script defer src="filter.js"></script>'
        head = meta(kind,url,title,description=description,dataset=entries)
    if slug == "paper":
        head += '<script type="application/ld+json">'+json.dumps(dataset,ensure_ascii=False)+'</script>'
        head += f'<meta name="citation_title" content="{title}"><meta name="citation_author" content="Mianoor, Areeb"><meta name="citation_publication_date" content="2027/01/01"><meta name="citation_public_url" content="{url}">'
        body += '<p id="data"><a href="dataset.json">Dataset metadata</a> · <a href="citation.bib">BibTeX</a></p>'
    render(slug+".html",title,description,body,head,source)
(docs/"sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+
    "".join(f"<url><loc>{u}</loc></url>\n" for u in urls)+"</urlset>\n")
