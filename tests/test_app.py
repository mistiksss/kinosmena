import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path

from festival import store
from festival.planner import audit, overlap, solve
from server import make_server


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name) / "base.sqlite"
        store.init(cls.base)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.path = Path(self.tmp.name) / "test.sqlite"
        self.path.write_bytes(self.base.read_bytes())
        self.db = store.connect(self.path)
        self.addCleanup(self.db.close)
        self.data = store.state(self.db)

    def test_seed_once(self):
        store.init(self.path)
        self.assertEqual(len(store.state(self.db)["shows"]), 28)
        self.assertNotIn(
            "Cinema", self.db.execute("SELECT password FROM users").fetchone()[0]
        )

    def test_booking(self):
        with self.assertRaisesRegex(store.Problem, "уже записаны"):
            store.book(self.db, 2, 1, False)
        with self.assertRaisesRegex(store.Problem, "Мест нет"):
            store.book(self.db, 2, 7, False)
        with self.assertRaisesRegex(store.Problem, "уже есть"):
            store.book(self.db, 2, 3, False)
        for cancel in (True, False):
            store.book(self.db, 2, 1, cancel)
        self.db.commit()
        self.assertTrue(
            store.public(self.db, {"id": 2, "role": "visitor"})["shows"][0]["mine"]
        )

    def test_move_cancel(self):
        s = self.data["shows"][0]
        store.save(self.db, "shows", dict(s, start=620))
        self.assertEqual(store.state(self.db)["shows"][0]["taken"], 1)
        store.save(self.db, "shows", dict(s, status="off"))
        self.assertFalse(store.state(self.db)["audience"].get(1))
        self.assertNotIn(1, [s["id"] for s in store.plan(self.db)["rows"]])

    def test_transaction_conflicts(self):
        s = self.data["shows"][0]
        for table, p in [
            ("shows", dict(s, start=730)),
            ("halls", dict(self.data["halls"][1], capacity=20)),
            ("staff", dict(self.data["staff"][1], enabled=0)),
            ("films", dict(self.data["films"][1], format="IMAX")),
            ("shows", dict(s, status="draft")),
        ]:
            with self.subTest(table=table), self.assertRaises(store.Problem), self.db:
                store.save(self.db, table, p)
            self.assertEqual(store.state(self.db), self.data)

    def test_constraints(self):
        s = self.data["shows"][0]
        self.assertFalse(overlap(s, dict(s, start=720)))
        self.assertTrue(overlap(s, dict(s, start=719)))
        self.assertFalse(overlap(s, dict(s, day="2027-06-19")))
        errs = audit([s, dict(s, id=100)], self.data)
        for k in ("operator", "film", "hall"):
            self.assertEqual(errs[k], 1)
        for k in ("hours", "shift", "window"):
            self.assertEqual(audit([dict(s, start=490)], self.data)[k], 1)
        self.assertEqual(audit([dict(s, hall=3)], self.data)["format"], 1)

    def test_ticket_overlap_on_move(self):
        store.book(self.db, 2, 4, False)
        with self.assertRaisesRegex(store.Problem, "зрителя"):
            store.save(
                self.db,
                "shows",
                dict(self.data["shows"][3], start=680, hall=2, operator=3),
            )

    def test_solver(self):
        p = store.plan(self.db)
        self.assertEqual(len(p["rows"]), 27)
        self.assertIn("220", p["missing"][0]["reason"])
        self.assertEqual(sum(p["errors"].values()), 0)
        self.assertLess(p["quality"], p["baseline"])
        store.save(self.db, "shows", dict(self.data["shows"][-1], seats=180))
        with self.assertRaisesRegex(store.Problem, "изменились"):
            store.plan(self.db, p["token"])
        preview = store.plan(self.db)
        self.assertEqual(len(preview["rows"]), 28)
        store.plan(self.db, preview["token"])
        data = store.state(self.db)
        self.assertTrue(all(s["status"] == "live" for s in data["shows"]))
        for i in [0, 1, 6]:
            self.assertEqual(data["shows"][i], self.data["shows"][i])

    def test_no_staff(self):
        for p in self.data["staff"].values():
            p["enabled"] = 0
        for s in self.data["shows"]:
            s.update(taken=0, status="draft")
        self.assertEqual(len(solve(self.data)["missing"]), 28)

    def test_http_roles_concurrency(self):
        server = make_server(self.path, 0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def post(action, token="", **p):
            c = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
            try:
                c.request(
                    "POST",
                    "/api/" + action,
                    json.dumps(p),
                    {
                        "Content-Type": "application/json",
                        "X-Kino": "1",
                        "Cookie": token,
                    },
                )
                r = c.getresponse()
                r.read()
                return r.status, r.getheader("Set-Cookie", "").split(";")[0]
            finally:
                c.close()

        self.assertEqual(post("preview")[0], 401)
        tokens = []
        for i in range(2):
            status, token = post(
                "register",
                name="Test",
                email=f"case{i}@example.com",
                role="admin",
                password="Password1",
            )
            self.assertEqual(status, 200)
            self.assertEqual(post("save", token)[0], 403)
            tokens.append(token)
        self.db.execute("DELETE FROM tickets WHERE show_id=7")
        self.db.commit()
        with ThreadPoolExecutor(2) as pool:
            codes = list(pool.map(lambda t: post("book", t, id=7)[0], tokens))
        self.assertEqual(sorted(codes), [200, 409])
        self.assertEqual(post("logout", tokens[0])[0], 200)
        self.assertEqual(post("book", tokens[0], id=4)[0], 401)
        token = post("login", email="admin@kino.test", password="CinemaAdmin27")[1]
        self.assertEqual(post("preview", token)[0], 200)
        self.assertEqual(post("book", token, id=4)[0], 403)
