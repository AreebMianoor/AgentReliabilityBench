import json
import unittest
from collections import Counter
from html.parser import HTMLParser

from build import ROOT, evidence


class Cards(HTMLParser):
    def __init__(self):
        super().__init__()
        self.groups = Counter()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "article":
            self.groups[dict(attrs)["data-group"]] += 1
        if tag == "a":
            self.links.append(dict(attrs)["href"])


class Dashboard(unittest.TestCase):
    def setUp(self):
        self.data = dict(as_of="2026-12-31", maintainer="AreebMianoor",
                         contributions=[dict(number=3, credit="Example")],
                         reports=[dict(number=4, credit="example", independent=True, result="match"),
                                  dict(number=5, credit=None, independent=True, result="discrepancy")])

    def test_consent_and_counts(self):
        result = evidence(self.data)
        self.assertEqual((result["people"], result["matches"], result["differences"]), (1, 1, 1))
        self.assertIn("Credit withheld", result["entries"])

    def test_reject_bad_data(self):
        for field, value in (("credit", "<script>"), ("credit", "AreebMianoor"),
                             ("number", 3), ("number", True), ("independent", False),
                             ("result", "pending")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                first = dict(self.data["reports"][0])
                first[field] = value
                evidence({**self.data, "reports": [first]})

    def test_public_page(self):
        parser = Cards()
        page = (ROOT.parent / "docs/community.html").read_text()
        parser.feed(page)
        self.assertEqual(parser.groups, {"First run": 2, "Adapter": 2, "Measurement": 1, "Systems": 3})
        for link in parser.links:
            if "/blob/main/" in link:
                self.assertTrue((ROOT.parent / link.split("/blob/main/")[1]).is_file(), link)
        current = evidence(json.loads((ROOT / "ledger.json").read_text()))
        self.assertIn(current["entries"], page)


class Adoption(unittest.TestCase):
    def test_metrics_and_verified_citations(self):
        from build import adoption
        stats = dict(stargazers_count=2, forks_count=1, subscribers_count=0, date="2027-01-01")
        item = dict(title="<test>", url="https://example.org/paper", date=stats["date"])
        self.assertIn("&lt;test&gt;", adoption(stats, [item])["references"])
        for entries in ([item, item], [{**item, "url": "javascript:void(0)"}]):
            with self.assertRaises(ValueError):
                adoption(stats, entries)
        with self.assertRaises(ValueError):
            adoption({**stats, "forks_count": True}, [])
