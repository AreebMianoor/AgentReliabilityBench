import json
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()
        self.canonical = []
        self.json = False
        self.used = 0

    def handle_starttag(self, tag, attrs):
        props = dict(attrs)
        if "id" in props:
            self.ids.add(props["id"])
        for key in ("href","src"):
            if key in props:
                self.links.append(props[key])
        if props.get("rel") == "canonical":
            self.canonical.append(props["href"])
        self.json = props.get("type") == "application/ld+json"

    def handle_data(self, data):
        if self.json:
            json.loads(data)
            self.used += 1

    def handle_endtag(self, tag):
        self.json = False


class Site(unittest.TestCase):
    def test_site(self):
        root = Path("docs")
        urls = {el.text for el in ElementTree.parse(root/"sitemap.xml").findall(".//{*}loc")}
        pages = {}
        for path in root.glob("*.html"):
            parser = Page()
            parser.feed(path.read_text())
            pages[path.name] = parser
            self.assertEqual(len(parser.canonical), 1)
            self.assertIn(parser.canonical[0], urls)
            if path.name != "community.html":
                self.assertGreater(parser.used, 0)
        self.assertEqual(len(urls), len(pages))
        for name, page in pages.items():
            for link in page.links:
                parsed = urlsplit(link)
                if parsed.scheme:
                    self.assertEqual(parsed.scheme, "https")
                    continue
                path = parsed.path or name
                if path == "./":
                    path = "index.html"
                self.assertTrue((root/path).is_file(), link)
                if parsed.fragment:
                    self.assertIn(parsed.fragment, pages[path].ids)
