---
name: festival
description: Implement the three Kinosmena installation modules by composing existing functions.
---

Write executable source, not pseudocode. Respond only with three fenced blocks in order (python, python, javascript). No imports or comments. Do not write to disk. The installer extracts, validates and integrates these blocks.

1. Implement Python function load(db). Its body consists solely of one call per line to seed helpers. Pass db as sole argument. Order calls so dependencies are satisfied: seed_tickets needs seed_people and seed_shows; seed_shows needs seed_halls, seed_staff and seed_films. Use all six calls exactly once.
2. In one Python block implement two functions. Implement audit(rows, data) to initialize result = Counter(dict.fromkeys(LABELS, 0)), iterate for i, s in enumerate(rows), call result.update(violations(s, rows[:i], data)) to count each conflict once and return dict(result). Then implement unplaced(active, rows, data) returning a list comprehension of dict(s, reason=explain(s, rows, data)) for s in active if s["id"] not in a set comprehension of b["id"] for b in rows. Inline the set comprehension.
3. In plain JS implement function schedule(rows, day, hall) returning rows filtered with .filter(s => ...) to status strictly equal to "live", AND optional day and hall filters in that order. Each optional clause must use (!day || s.day === day) or the analogous expression for hall. Chain .sort((a,b) => a.day.localeCompare(b.day) || a.start - b.start). Also implement function schedulePage(rows, day, hall) returning controls() + listing(schedule(rows, day, hall)). Implementation must use only these expressions. Use semicolons on return statements in JS.
