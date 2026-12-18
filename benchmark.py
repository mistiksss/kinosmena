"""Reproduce the two plots and all observations in docs, without third-party packages."""

import csv
import json
import platform
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from festival.planner import solve

OUT = Path(__file__).parent / "docs"


def dataset(n, shortage=False):
    hours = {"opens": 600, "closes": 1200, "enabled": 1}
    halls = {
        i: dict(hours, id=i, capacity=c, format="DCP")
        for i, c in enumerate([180, 100, 50], 1)
    }
    staff = {i: dict(hours, id=i) for i in range(1, 2 if shortage else 4)}
    films = {i: {"id": i, "format": "DCP"} for i in range(1, 11)}
    shows = [
        {
            "id": i + 1,
            "film": i % 10 + 1,
            "day": f"2027-06-{18 + i // 18}",
            "duration": 60,
            "opens": 600,
            "closes": 1200,
            "seats": [120, 80, 40][i % 18 // 6],
            "taken": 0,
            "status": "draft",
        }
        for i in range(n)
    ]
    return {"halls": halls, "staff": staff, "films": films, "shows": shows}


def plot(rows, series, title, file):
    width = 730
    items = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="330" viewBox="0 0 730 330" font-family="Arial,sans-serif" fill="#222"><rect width="730" height="330" rx="18" fill="#faf6ee"/>',
        f'<text x="28" y="38" font-weight="bold" font-size="21">{title}</text>',
    ]
    peak = max(r[key] for r in rows for key in series)
    for i, (k, (caption, color)) in enumerate(series.items()):
        x = 30 + i * 220
        items.append(
            f'<circle cx="{x}" cy="68" r="6" fill="{color}"/><text x="{x + 14}" y="73" font-size="14">{caption}</text>'
        )
        for j, r in enumerate(rows):
            x = 145 + j * 220 + (i - (len(series) - 1) / 2) * 70
            h = 154 * r[k] / peak
            items.append(
                f'<rect x="{x - 30}" y="{275 - h}" width="60" height="{h}" rx="5" fill="{color}"/><text x="{x}" y="{266 - h}" text-anchor="middle">{r[k]}</text>'
            )
    for i, row in enumerate(rows):
        items.append(
            f'<text x="{145 + i * 220}" y="305" text-anchor="middle">{row["n"]} показов</text>'
        )
    (OUT / file).write_text("\n".join(items + ["</svg>"]), encoding="utf8")


def run():
    rows = []
    for n, limited in [(18, False), (36, False), (54, False), (18, True)]:
        data = dataset(n, limited)
        (OUT / f"input-{n}-{len(data['staff'])}.json").write_text(
            json.dumps(data, indent=2)
        )
        solve(data)
        samples = []
        for _ in range(7):
            start = perf_counter_ns()
            p = solve(data)
            samples.append(round((perf_counter_ns() - start) / 1e6, 3))
        assert not any(p["errors"].values()) and not any(p["baseErrors"].values())
        row = {
            "n": n,
            "halls": 3,
            "staff": len(data["staff"]),
            "ms": median(samples),
            "base_count": p["baseCount"],
            "count": len(p["rows"]),
            "missing": len(p["missing"]),
            "percent": round(100 * len(p["rows"]) / n, 2),
            "baseline": p["baseline"],
            "quality": p["quality"],
            "saved": p["baseline"] - p["quality"],
        }
        print(row)
        row.update(p["errors"])
        row.update({"base_" + k: v for k, v in p["baseErrors"].items()})
        row.update({f"t{i + 1}_ms": v for i, v in enumerate(samples)})
        row.update(python=platform.python_version(), system=platform.system())
        rows.append(row)
    with (OUT / "results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    plot(
        rows[:3],
        {"ms": ("Медиана семи запусков", "#ec4529")},
        "Время построения расписания, мс",
        "time.svg",
    )
    plot(
        rows[:3],
        {
            "baseline": ("Первый подходящий зал", "#363635"),
            "quality": ("Лучший из вариантов", "#ec4529"),
        },
        "Лишние места в залах · меньше лучше",
        "quality.svg",
    )


if __name__ == "__main__":
    run()
