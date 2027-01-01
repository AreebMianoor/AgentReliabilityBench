"""Render trusted project Markdown using Markdown 3.8.2."""
import json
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


home = docs / "index.html"
text = home.read_text()
start, end = "<!-- metadata -->", "<!-- end metadata -->"
if start in text:
    text = text.split(start)[0]+text.split(end)[1].lstrip("\n")
metadata = (f'<link rel="canonical" href="{site}">\n'+
            meta("SoftwareSourceCode", site, "AgentReliabilityBench", codeRepository=repo,
                 programmingLanguage=["Python","TypeScript"], license="https://opensource.org/license/mit"))
home.write_text(text.replace("<style>", start+metadata+end+"\n<style>"))
css = text.split("<style>")[1].split("</style>")[0]
nav = text.split("<header>")[1].split("</header>")[0].replace(
    '<span class="brand">AgentReliabilityBench</span>', '<a class="brand" href="./">AgentReliabilityBench</a>'
).replace('href="#voice"', 'href="./#voice"')
pages = [
    ("paper", "research/execution-integrity.md", "ScholarlyArticle", "One order, wrong worker",
     "A controlled study of cancellation, stale workers and receipt-directed recovery in OpenAI Agents SDK and Pydantic AI."),
    ("specification", "spec/README.md", "TechArticle", "Agent Execution Integrity Specification v0.1",
     "A proposed receipt profile for detecting duplicate committed effects and stale writers across agent handoffs."),
    ("tools", "tools/guide.md", "TechArticle", "Test agent receipts with the CLI and GitHub Action",
     "Install arb and validate synthetic agent receipts locally, in CI, in Claude Code or in Codex.")]
urls = [site, site+"community.html"]
for slug, source, kind, title, desc in pages:
    url = site+slug+".html"
    urls.append(url)
    body = markdown.markdown(Path(source).read_text(), extensions=["tables","fenced_code"])
    body = body.replace("<table>",'<div class="scroll"><table>').replace("</table>","</table></div>")
    head = meta(kind,url,title,headline=title,description=desc,datePublished="2027-01-01")
    if slug == "paper":
        head += '<script type="application/ld+json">'+json.dumps(dataset,ensure_ascii=False)+'</script>'
        head += f'<meta name="citation_title" content="{title}"><meta name="citation_author" content="Mianoor, Areeb"><meta name="citation_publication_date" content="2027/01/01">'
        body += '<p id="data"><a href="dataset.json">Dataset metadata</a> · <a href="citation.bib">Cite the paper</a></p>'
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} | AgentReliabilityBench</title>
<meta name="description" content="{escape(desc)}"><link rel="canonical" href="{url}">
{head}
<style>{css}
main{{max-width:760px;padding:4rem 0;line-height:1.7;overflow-wrap:anywhere}}
h1{{font-size:clamp(42px,6vw,74px)}}h2{{font-size:clamp(28px,4vw,40px);margin-top:3rem}}
h3{{margin-top:2rem}}.scroll,pre{{overflow:auto;margin:2rem 0}}table{{border-collapse:collapse;width:100%;font-size:16px}}
td,th{{text-align:left;padding:.8rem;border-bottom:1px solid #aebcaf;min-width:8rem}}
pre{{background:#102f2b;color:#e1f8bf;padding:1.25rem;font-size:15px;border-radius:8px}}
@media print{{header,footer{{display:none}}pre{{white-space:pre-wrap;color:black}}main{{padding:0}}}}
</style></head><body><header>{nav}</header><main>{body}</main>
<footer><a href="./">All research</a><a href="{repo}/blob/main/{source}">View source</a><a href="community.html">Contribute</a></footer></body></html>
"""
    (docs / (slug+".html")).write_text(page)
(docs/"sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+
    "".join(f"<url><loc>{u}</loc></url>\n" for u in urls)+"</urlset>\n")
