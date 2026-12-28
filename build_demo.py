"""Build the offline, single-file demonstration from the published CSV results."""
import argparse
import ast
import csv
from dataclasses import asdict, fields
import json
from pathlib import Path

from core.cases import CASES
from core.session import Scenario, measure


ROOT = Path(__file__).resolve().parent
MARKER = "__DATA_JSON__"
SIZES = {"sessions": len(CASES), "chip": 16, "optical": 15,
         "budget": 36, "network": 84, "inventory": 64}


def value(text):
    if text == "":
        return None
    if text in ("True", "False"):
        return text == "True"
    try:
        return int(text)
    except ValueError:
        try:
            return float(text)
        except ValueError:
            return text


def add_trace(row, expected):
    """Reconstruct only the public teaching example, never authentication keys."""
    for name in ("flips", "sample"):
        items = ast.literal_eval(row[name])
        if type(items) is not tuple or any(type(i) is not int for i in items):
            raise ValueError(f"Invalid positions in {name}")
        row[name] = items
    scenario = Scenario(**{f.name: row[f.name] for f in fields(Scenario)})
    if (row["Tình huống"] != expected.name or scenario != expected.scenario
            or row["Đúng dự kiến"] is not True or row["Dự kiến"] != row["Kết quả"]):
        raise ValueError(f"Unexpected scenario or result for {expected.name}")

    t = None if scenario.mode == "puf" and not scenario.available else measure(scenario)
    sampled = bool(t and t.sample and t.rest)
    same = t.bits("A", t.rest) == t.bits("B", t.rest) if sampled else None
    checks = {
        "QBER mẫu": f"{t.qber:.2%}" if sampled else "—",
        "Bit giữ lại": {True: "Giống", False: "Khác", None: "—"}[same],
        "Số vị trí": len(t.alice) if t else 0,
        "Số trùng cơ sở": len(t.kept) if t else 0,
        "Cỡ mẫu": len(t.sample) if t else 0,
        "Số lỗi mẫu": t.errors if sampled else None,
        "Số bit giữ": len(t.rest) if sampled else 0,
    }
    for column, calculated in checks.items():
        if row[column] != calculated:
            raise ValueError(f"{expected.name} disagrees with the model in {column}")
    row["trace"] = asdict(t) if t else None


def load_data():
    data = {}
    for name, size in SIZES.items():
        path = ROOT / "examples" / f"{name}.csv"
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = [{k: value(v) for k, v in row.items()} for row in csv.DictReader(stream)]
        if len(rows) != size:
            raise ValueError(f"Expected {size} records in {path.name}, found {len(rows)}")
        data[name] = rows
    for row, expected in zip(data["sessions"], CASES, strict=True):
        add_trace(row, expected)
    return data


def render(template, data):
    if template.count(MARKER) != 1:
        raise ValueError(f"web/demo.html must contain exactly one {MARKER}")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    # No string from the CSV can close an inline script or introduce HTML syntax.
    for char in "<>&\u2028\u2029":
        payload = payload.replace(char, f"\\u{ord(char):04x}")
    return template.replace(MARKER, payload).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if the published HTML is stale")
    args = parser.parse_args()
    template = (ROOT / "web/demo.html").read_text(encoding="utf-8")
    output = ROOT / "docs/index.html"
    content = render(template, load_data())
    if args.check:
        if not output.is_file() or output.read_bytes() != content:
            raise SystemExit("docs/index.html is missing or stale. Run python build_demo.py")
    else:
        output.parent.mkdir(exist_ok=True)
        output.write_bytes(content)
    print(f"{'Checked' if args.check else 'Built'} docs/index.html ({len(content):,} bytes)")


if __name__ == "__main__":
    main()
