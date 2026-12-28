"""python3 -m unittest discover tests        (needs Pillow and the DejaVu fonts)"""
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import render as r


def line(name, *states):
    return {"name": name, "lineStatuses": [{"statusSeverity": n, "statusSeverityDescription": t} for n, t in states]}


GOOD, MINOR, SEVERE, PART, ALL = (10, "Good Service"), (9, "Minor Delays"), (6, "Severe Delays"), (5, "Part Closure"), (4, "Planned Closure")
BANK = {"england-and-wales": {"events": [{"title": "New Year’s Day", "date": "2027-01-01"}, {"title": "Boxing Day", "date": "2026-12-28"}]}}


class Tube(unittest.TestCase):
    def test_words(self):
        self.assertEqual(r.tube_rows(None), [("Not available just now", "")])
        self.assertEqual(r.tube_rows([line("Victoria", GOOD), line("Jubilee", (18, "No Issues"))]), [("Good service on all lines", "")])
        self.assertEqual(r.tube_rows([line("Victoria", (20, "Service Closed")), line("Jubilee", (20, "Service Closed"))]), [("Closed for the night", "")])

    def test_the_worst_first_and_nothing_left_out(self):
        rows = r.tube_rows([line("Victoria", GOOD), line("District", MINOR, PART), line("Central", SEVERE), line("Waterloo & City", ALL), line("Circle", MINOR)])
        self.assertEqual(rows, [("Closed in part", "District, Waterloo & City (all of it)"), ("Severe delays", "Central"), ("Minor delays", "Circle"), ("Good service", "all other lines")])
        many = r.tube_rows([line("A", (1, "Closed")), line("B", (2, "Suspended")), line("C", (3, "Part Suspended")), line("D", SEVERE), line("E", MINOR), line("F", GOOD)])
        self.assertEqual((len(many), many[3]), (4, ("Also trouble", "D, E")))


class DaysOff(unittest.TestCase):
    def test_during_and_between_holidays(self):
        rows = r.days_off(BANK, date(2026, 12, 28))
        self.assertEqual(rows, [("Christmas holiday", "7 more days", "until Mon 4 Jan"), ("Half term", "in 47 days", "13–21 Feb"), ("Boxing Day", "today", "Mon 28 Dec")])
        self.assertEqual(r.days_off(BANK, date(2027, 1, 4))[0][1], "last day")
        self.assertEqual(r.days_off(BANK, date(2027, 2, 12)), [("Half term", "tomorrow", "13–21 Feb")])
        self.assertEqual(r.days_off(None, date(2027, 3, 1)), [("Easter holiday", "in 24 days", "25 Mar–19 Apr")])
        self.assertEqual(r.days_off(None, date(2030, 1, 1)), [])


class Picture(unittest.TestCase):
    def test_it_is_drawn_whatever_is_missing(self):
        weather, tube, bank = r.sample()
        with tempfile.TemporaryDirectory() as d:
            for data in ([weather, tube, bank], [weather, None, None], [weather, [], {}]):
                for now in (datetime(2026, 12, 28, 23, 59), datetime(2027, 9, 6, 0, 0)):
                    r.render(data, d + "/x.png", now.replace(tzinfo=ZoneInfo(r.TZ)))
                    self.assertEqual(r.Image.open(d + "/x.png").size, (1072, 1448))


if __name__ == "__main__":
    unittest.main()
