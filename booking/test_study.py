import json
import unittest
from .study import schedules, records
from .verify import ARCHIVE, check, predict
from .http_probe import replay


class Booking(unittest.TestCase):
    def test_coverage(self):
        paths = list(schedules())
        self.assertEqual(len(paths),680)
        self.assertEqual(len(set(paths)),680)
        self.assertEqual(sum(len(p)==6 for p in paths),15)
        check(records())

    def test_rejected_then_retried(self):
        self.assertEqual(predict("ABCbaca","delete","cancel")["final"],"09:00")
        self.assertFalse(predict("ABCbaca","dedupe","cancel")["wrong"])

    def test_http_loss(self):
        for policy in ("delete","watermark","authority"):
            row = replay("ABCbaca",policy,"cancel")
            self.assertEqual(row,predict("ABCbaca",policy,"cancel"))
            self.assertTrue(row["events"][4][3])

    def test_bad_archives(self):
        first = json.loads(ARCHIVE.read_text().splitlines()[0])
        for bad in ([],[first,first],[dict(first,wrong=1)],[dict(first,events=[])]):
            with self.assertRaises(ValueError):
                check(bad)

    def test_static_results(self):
        import csv
        page = (ARCHIVE.parent/"booking.html").read_text()
        with (ARCHIVE.parent/"booking-summary.csv").open() as file:
            summary = list(csv.DictReader(file))
        self.assertEqual(len(summary),10)
        for cancel,move in zip(summary[:5],summary[5:]):
            self.assertEqual(cancel["policy"],move["policy"])
            values = (cancel["wrong_final"],move["wrong_final"],cancel["any_stale"])
            self.assertIn("\n".join("<td>"+value+"</td>" for value in values),page.replace(' style="text-align: right;"',""))
