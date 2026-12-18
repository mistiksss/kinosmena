from .store import password


def seed_people(db):
    for name, email, role, pw in [
        ("Анна", "admin", "admin", "CinemaAdmin27"),
        ("Иван", "guest", "visitor", "CinemaGuest27"),
        ("Алиса", "alice", "visitor", "CinemaAlice27"),
    ]:
        db.execute(
            "INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
            (name, email + "@kino.test", password(pw), role),
        )


def seed_halls(db):
    db.executemany(
        "INSERT INTO halls VALUES(?,?,?,?,?,?,1)",
        [
            (1, "Большой зал", 180, "DCP", 600, 1380),
            (2, "Синий зал", 65, "DCP", 600, 1320),
            (3, "Кинозал № 3", 90, "35 мм", 660, 1320),
        ],
    )


def seed_staff(db):
    db.executemany(
        "INSERT INTO staff VALUES(?,?,?,?,1)",
        [
            (1, "Игорь Белов", 600, 1380),
            (2, "Ольга Миронова", 600, 1320),
            (3, "Ян Орлов", 660, 1320),
        ],
    )


def seed_films(db):
    movies = [
        ("За горизонтом", "Драма", 105),
        ("Попутчики", "Мелодрама", 90),
        ("Дорога на север", "Приключения", 85),
        ("Город после дождя", "Триллер", 115),
        ("В такт", "Документальный", 75),
        ("Свет маяка", "Драма", 100),
        ("Последний трамвай", "Комедия", 80),
        ("По волнам", "Документальный", 70),
        ("Орбита", "Фантастика", 120),
    ]
    for i, (name, genre, length) in enumerate(movies):
        db.execute(
            "INSERT INTO films VALUES(?,?,?,?,?,?)",
            (i + 1, name, genre, "35 мм" if i in (2, 5, 7) else "DCP", length, i),
        )


def seed_shows(db):
    for day in range(18, 21):
        for i, (start, hall, seats) in enumerate(
            [
                (600, 1, 120),
                (630, 2, 48),
                (690, 3, 80),
                (765, 1, 60),
                (840, 2, 40),
                (900, 3, 60),
                (990, 1, 1),
                (1070, 3, 50),
                (1140, 1, 140),
            ]
        ):
            film = i + 1
            if day > 18:
                group = [3, 6, 8] if hall == 3 else [1, 2, 4, 5, 7, 9]
                film = group[(group.index(film) + day - 18) % len(group)]
            db.execute(
                "INSERT INTO shows VALUES(NULL,?,?,?,?,?,600,1380,'live',?,?,?)",
                (
                    film,
                    f"2027-06-{day}",
                    seats,
                    15 if i == 0 else 0,
                    "Обсуждение с режиссёром" if i == 0 else "",
                    hall,
                    hall,
                    start,
                ),
            )
    db.execute(
        "INSERT INTO shows VALUES(NULL,9,'2027-06-20',220,0,'Спецпоказ',600,1380,'draft',NULL,NULL,NULL)"
    )


def seed_tickets(db):
    db.executemany("INSERT INTO tickets VALUES(?,?)", [(2, 1), (3, 2), (3, 7)])


def load(db):
    seed_people(db)
    seed_halls(db)
    seed_staff(db)
    seed_films(db)
    seed_shows(db)
    seed_tickets(db)
