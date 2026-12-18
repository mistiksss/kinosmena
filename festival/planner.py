"""Whole-minute half-open slots. Booked shows are anchors in automatic runs."""

from collections import Counter

LABELS = {
    "window": "Вне окна показа",
    "hours": "Зал закрыт",
    "shift": "Механик недоступен",
    "capacity": "Мало мест в зале",
    "format": "Не подходит формат проекции",
    "hall": "Зал занят",
    "operator": "Механик занят",
    "film": "Копия уже используется",
    "visitor": "У зрителя есть другой показ в это время",
}


def end(s):
    return s["start"] + s["duration"]


def overlap(a, b):
    return a["day"] == b["day"] and a["start"] < end(b) and b["start"] < end(a)


def violations(s, others, data):
    hall, staff = data["halls"][s["hall"]], data["staff"][s["operator"]]
    for key, obj in [("window", s), ("hours", hall), ("shift", staff)]:
        if (
            not obj.get("enabled", 1)
            or s["start"] < obj["opens"]
            or end(s) > obj["closes"]
        ):
            yield key
    if hall["capacity"] < s["seats"] or s["taken"] > s["seats"]:
        yield "capacity"
    if hall["format"] != data["films"][s["film"]]["format"]:
        yield "format"
    for b in others:
        if overlap(s, b):
            for key in ("hall", "operator", "film"):
                if s[key] == b[key]:
                    yield key
            if (
                data.get("audience", {})
                .get(s["id"], set())
                .intersection(data.get("audience", {}).get(b["id"], ()))
            ):
                yield "visitor"


def audit(rows, data):
    result = Counter(dict.fromkeys(LABELS, 0))
    for i, s in enumerate(rows):
        result.update(violations(s, rows[:i], data))
    return dict(result)


def candidates(s, rows, data, reasons, ordered):
    # For each pair, start at window opening or immediately after a blocker.
    halls = list(data["halls"].values())
    if ordered:
        halls.sort(key=lambda h: h["capacity"])
    for h in halls:
        for p in data["staff"].values():
            t = max(s["opens"], h["opens"], p["opens"])
            row = dict(s, hall=h["id"], operator=p["id"], start=t, status="live")
            stops = sorted(
                (
                    b
                    for b in rows
                    if b["day"] == s["day"]
                    and any(row[k] == b[k] for k in ("hall", "operator", "film"))
                ),
                key=lambda b: b["start"],
            )
            for b in stops:
                if overlap(row, b):
                    for key in ("hall", "operator", "film"):
                        if row[key] == b[key]:
                            reasons.add(key)
                    row["start"] = end(b)
            errors = set(violations(row, rows, data))
            reasons.update(errors)
            if not errors:
                yield row


def explain(s, rows, data):
    if not data["halls"] or not data["staff"]:
        return "Добавьте зал и киномеханика"
    reasons = set()
    if next(candidates(s, rows, data, reasons, True), None):
        return "Есть свободный слот"
    fmt = data["films"][s["film"]]["format"]
    matching = [h for h in data["halls"].values() if h["format"] == fmt]
    if not matching:
        return "Нет зала с проекцией " + fmt
    if max(h["capacity"] for h in matching) < s["seats"]:
        return f"Нужен зал {fmt} на {s['seats']} мест"
    return " · ".join(LABELS[k] for k in LABELS if k in reasons)


def solve(data):
    active = [s for s in data["shows"] if s["status"] != "off"]
    anchors = [s for s in active if s["taken"]]
    free = [s for s in active if not s["taken"]]

    def score(rows):
        return sum(data["halls"][s["hall"]]["capacity"] - s["seats"] for s in rows)

    def greedy(sequence, ordered):
        rows = anchors.copy()
        for s in sequence:
            row = next(candidates(s, rows, data, set(), ordered), None)
            if row:
                rows.append(row)
        return rows

    base = greedy(free, False)
    tight = sorted(
        free, key=lambda s: (s["closes"] - s["opens"] - s["duration"], -s["seats"])
    )
    options = [
        base,
        greedy(free, True),
        greedy(tight, True),
        greedy(sorted(free, key=lambda s: s["duration"]), True),
        [s for s in active if s["status"] == "live"],
    ]
    rows = min(options, key=lambda r: (-len(r), score(r)))
    missing = unplaced(active, rows, data)
    return {
        "rows": rows,
        "missing": missing,
        "total": len(active),
        "baseline": score(base),
        "baseCount": len(base),
        "quality": score(rows),
        "errors": audit(rows, data),
        "baseErrors": audit(base, data),
        "fixed": len(anchors),
    }


def unplaced(active, rows, data):
    return [
        dict(s, reason=explain(s, rows, data))
        for s in active
        if s["id"] not in {b["id"] for b in rows}
    ]
