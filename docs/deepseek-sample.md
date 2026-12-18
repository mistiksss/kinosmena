```python
def load(db):
    seed_halls(db)
    seed_staff(db)
    seed_films(db)
    seed_people(db)
    seed_shows(db)
    seed_tickets(db)
```

```python
def audit(rows, data):
    result = Counter(dict.fromkeys(LABELS, 0))
    for i, s in enumerate(rows):
        result.update(violations(s, rows[:i], data))
    return dict(result)


def unplaced(active, rows, data):
    return [dict(s, reason=explain(s, rows, data)) for s in active if s["id"] not in {b["id"] for b in rows}]
```

```javascript
function schedule(rows, day, hall) {
  return rows.filter(s => s.status === "live" && (!day || s.day === day) && (!hall || s.hall === hall)).sort((a, b) => a.day.localeCompare(b.day) || a.start - b.start);
}

function schedulePage(rows, day, hall) {
  return controls() + listing(schedule(rows, day, hall));
}
```
