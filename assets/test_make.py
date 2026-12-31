"""python3 assets/test_make.py: the calendar reader must refuse a changed page."""
import datetime, re, sys, unittest
from pathlib import Path

sys.argv = ["make.py", "--none"]
sys.path.insert(0, str(Path(__file__).parent))
from make import parse


def page(total=None):
    out, start = "", datetime.date(2026, 1, 4)   # a Sunday
    for i in range(365):
        day = start + datetime.timedelta(i)
        said = "No contributions" if i % 7 == 0 else "1 contribution" if i % 7 == 1 else "1,002 contributions"
        out += f'<td data-date="{day}" id="d-{i % 7}-{i // 7}"></td><tool-tip for="d-{i % 7}-{i // 7}">{said} on some day.</tool-tip>'
    n = sum(0 if i % 7 == 0 else 1 if i % 7 == 1 else 1002 for i in range(365))
    return out + f"<h2>{total or n:,}\n contributions\n in the last year</h2>"


class Calendar(unittest.TestCase):
    def test_good_page(self):
        weeks = parse(page())
        self.assertEqual((len(weeks), weeks[0]["n"], weeks[0]["date"], weeks[0]["end"]), (53, 5011, "2026-01-04", "2026-01-10"))

    def test_bad_pages_are_refused(self):
        good = page()
        for name, bad in {
            "empty": "", "reworded": good.replace("contributions on", "actions on"),
            "missing tooltip": re.sub(r"<tool-tip.*?</tool-tip>", "", good, count=1),
            "missing day": re.sub(r'<td[^>]*id="d-0-20".*?</tool-tip>', "", good),
            "half a page": good[:len(good) // 2], "wrong total": page(total=5),
            "all zero": re.sub(r">[\w,]+ contributions? on", ">No contributions on", good),
        }.items():
            with self.subTest(name), self.assertRaises(ValueError):
                parse(bad)


unittest.main(argv=["test"])
