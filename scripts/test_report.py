"""Run all tests and write the results to TEST_CASES.md.

python scripts/test_report.py
"""

import platform
import re
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORDS = {"passed": "Pass", "failed": "**FAIL**", "skipped": "Skipped"}


class Results:
    def __init__(self):
        self.rows: dict[str, str] = {}
        self.items: list[pytest.Item] = []

    def pytest_collection_modifyitems(self, items):
        self.items = list(items)

    def pytest_runtest_logreport(self, report):
        if report.when == "call" or report.outcome != "passed":
            self.rows[report.nodeid] = report.outcome


def section(item) -> str:
    """The heading comment above the test in its file."""
    lines = Path(item.path).read_text(encoding="utf-8").splitlines()
    for line in reversed(lines[: item.function.__code__.co_firstlineno]):
        if match := re.fullmatch(r"# -+ (.+) -+", line):
            return match[1]
    return "other"


def main() -> int:
    results = Results()
    code = pytest.main(["-q", str(ROOT / "backend" / "tests")], plugins=[results])
    groups: dict[str, list[tuple[str, str, str]]] = {}
    for item in results.items:
        name = item.originalname.removeprefix("test_").replace("_", " ").capitalize()
        given = getattr(item, "callspec", None)
        values = ", ".join(repr(v) for v in given.params.values()) if given else ""
        if len(values) > 60:
            values = values[:57] + "..."
        values = values.replace("|", "\\|").replace("`", "'")
        outcome = WORDS[results.rows.get(item.nodeid, "failed")]
        groups.setdefault(section(item), []).append(
            (name, f"`{values}`" if values else "", outcome)
        )

    total = sum(len(rows) for rows in groups.values())
    passed = sum(row[2] == "Pass" for rows in groups.values() for row in rows)
    text = [
        "# Test cases",
        "",
        f"**{passed} of {total} test cases pass.** Run on {date.today():%d %B %Y} with Python "
        f"{platform.python_version()} on {platform.system()}.",
        "",
        "This file is written by `python scripts/test_report.py`, which runs every test. The tests",
        "are in `backend/tests`.",
    ]
    number = 0
    for title, rows in groups.items():
        text += ["", f"## {title.capitalize()}", "", "| No. | What is checked | Input | Result |"]
        text.append("| --- | --- | --- | --- |")
        for name, values, outcome in rows:
            number += 1
            text.append(f"| {number} | {name} | {values} | {outcome} |")
    (ROOT / "TEST_CASES.md").write_text("\n".join(text) + "\n", encoding="utf-8")
    print(f"{passed} of {total} passed. See TEST_CASES.md")
    return int(code)


if __name__ == "__main__":
    sys.exit(main())
