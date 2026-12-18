import hashlib
import secrets
import sqlite3
from pathlib import Path

from .planner import LABELS, audit, explain, overlap, solve


class Problem(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def password(raw, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(
        raw.encode(), salt=bytes.fromhex(salt), n=32768, r=8, p=3, maxmem=67108864
    )
    return salt + ":" + digest.hex()


def init(path):
    from .demo import load

    db = connect(path)
    try:
        db.executescript(
            Path(__file__).with_name("schema.sql").read_text(encoding="utf8")
        )
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT id FROM users LIMIT 1").fetchone():
                load(db)
                validate(state(db))
    finally:
        db.close()


def state(db):
    data = {
        t: {r["id"]: dict(r) for r in db.execute(f"SELECT * FROM {t} ORDER BY id")}
        for t in ("halls", "staff", "films")
    }
    data["shows"] = [
        dict(r)
        for r in db.execute("""
        SELECT s.*, f.length+s.extra AS duration, COUNT(t.user_id) AS taken
        FROM shows s JOIN films f ON f.id=s.film LEFT JOIN tickets t ON t.show_id=s.id
        GROUP BY s.id ORDER BY s.id""")
    ]
    audience = {}
    for u, s in db.execute("SELECT user_id,show_id FROM tickets"):
        audience.setdefault(s, set()).add(u)
    return dict(data, audience=audience)


def validate(data):
    errors = audit([s for s in data["shows"] if s["status"] == "live"], data)
    issues = [LABELS[k] for k, n in errors.items() if n]
    if issues:
        raise Problem("Конфликт. " + " · ".join(issues), 409)


def public(db, user):
    data = state(db)
    admin = user and user["role"] == "admin"
    audience = data.pop("audience")
    live = [s for s in data["shows"] if s["status"] == "live"]
    if not admin:
        data["shows"] = live
        data.pop("staff")
    for s in data["shows"]:
        s["mine"] = bool(user and user["id"] in audience.get(s["id"], ()))
        if s["status"] == "draft":
            s["reason"] = explain(s, live, data)
        if not admin:
            s.pop("operator")
    return dict(data, user=user)


def book(db, uid, sid, cancel):
    if cancel:
        if not db.execute(
            "DELETE FROM tickets WHERE user_id=? AND show_id=?", (uid, sid)
        ).rowcount:
            raise Problem("Запись не найдена", 404)
        return
    data = state(db)
    row = next(
        (s for s in data["shows"] if s["id"] == sid and s["status"] == "live"), None
    )
    if row is None:
        raise Problem("Показ недоступен", 404)
    mine = [s for s in data["shows"] if uid in data["audience"].get(s["id"], ())]
    if row in mine:
        raise Problem("Вы уже записаны", 409)
    if row["taken"] >= row["seats"]:
        raise Problem("Мест нет", 409)
    if any(overlap(row, s) for s in mine):
        raise Problem("У вас уже есть билет на это время", 409)
    db.execute("INSERT INTO tickets VALUES(?,?)", (uid, sid))


def number(value, lo=1, hi=1000000):
    if type(value) != int or not lo <= value <= hi:
        raise Problem(f"Ожидается целое число от {lo} до {hi}")
    return value


def string(value, limit=80, optional=False):
    if (
        not isinstance(value, str)
        or len(value.strip()) > limit
        or (not optional and not value.strip())
    ):
        raise Problem("Проверьте текстовые поля")
    return value.strip()


def save(db, table, p):
    from datetime import date

    if table not in ("halls", "staff", "films", "shows"):
        raise Problem("Неизвестный раздел")
    fields = {}
    if table != "shows":
        fields["name"] = string(p["name"])
    if table in ("films", "halls"):
        if p["format"] not in ("DCP", "35 мм", "IMAX"):
            raise Problem("Неизвестный формат")
        fields["format"] = p["format"]
    if table == "films":
        fields.update(
            genre=string(p["genre"], 45),
            length=number(p["length"], 1, 720),
            poster=number(p["poster"], 0, 8),
        )
    else:
        fields.update(
            opens=number(p["opens"], 0, 1439), closes=number(p["closes"], 1, 1440)
        )
        if fields["opens"] >= fields["closes"]:
            raise Problem("Конец интервала должен быть позже начала")
        if table != "shows":
            fields["enabled"] = number(p["enabled"], 0, 1)
        if table == "halls":
            fields["capacity"] = number(p["capacity"], 1, 10000)
    if table == "shows":
        sid = p.get("id")
        if p["status"] not in ("live", "draft", "off"):
            raise Problem("Неизвестный статус")
        fields.update(
            film=number(p["film"]),
            day=date.fromisoformat(p["day"]).isoformat(),
            extra=number(p["extra"], 0, 300),
            seats=number(p["seats"], 1, 10000),
            note=string(p["note"], 400, True),
            status=p["status"],
            hall=None,
            operator=None,
            start=None,
        )
        if (
            sid
            and db.execute("SELECT 1 FROM tickets WHERE show_id=?", (sid,)).fetchone()
        ) and (
            p["status"] == "draft"
            or fields["film"]
            != db.execute("SELECT film FROM shows WHERE id=?", (sid,)).fetchone()[0]
        ):
            raise Problem("Есть билеты. Сначала отмените показ", 409)
        if p["status"] == "live":
            fields.update(
                hall=number(p["hall"]),
                operator=number(p["operator"]),
                start=number(p["start"], 0, 1439),
            )
        if p["status"] == "off" and sid:
            db.execute("DELETE FROM tickets WHERE show_id=?", (sid,))
    if p.get("id") is not None:
        sets = ",".join(k + "=?" for k in fields)
        if not db.execute(
            f"UPDATE {table} SET {sets} WHERE id=?", (*fields.values(), number(p["id"]))
        ).rowcount:
            raise Problem("Запись не найдена", 404)
    else:
        db.execute(
            f"INSERT INTO {table} ({','.join(fields)}) VALUES ({','.join('?' * len(fields))})",
            tuple(fields.values()),
        )
    validate(state(db))


def plan(db, token=None):
    import json

    data = state(db)
    result = solve(data)
    revision = hashlib.sha256(
        json.dumps(
            [result, data["halls"], data["films"], data["staff"]], sort_keys=True
        ).encode()
    ).hexdigest()
    if token is not None:
        if revision != token or any(result["errors"].values()):
            raise Problem("Данные изменились. Повторите расчёт", 409)
        for s in result["rows"]:
            db.execute(
                "UPDATE shows SET status='live',hall=?,operator=?,start=? WHERE id=?",
                (s["hall"], s["operator"], s["start"], s["id"]),
            )
        for s in result["missing"]:
            db.execute(
                "UPDATE shows SET status='draft',hall=NULL,operator=NULL,start=NULL WHERE id=?",
                (s["id"],),
            )
        validate(state(db))
    return dict(result, token=revision)
