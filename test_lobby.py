import unittest
from unittest.mock import patch

from lobby import lobby_frame
from portraits import portrait
from view import ESCAPE, width


INVITE = "192.168.100.201:47321/482903"
NAMES = ["Player%04d" % i for i in range(6)]


class LobbyTests(unittest.TestCase):
    def test_resize_preserves_names_and_copyable_invite(self):
        for cols, rows in ((32, 12), (60, 18), (75, 21), (76, 20), (76, 21),
                           (80, 24), (98, 27), (128, 33), (160, 48)):
            for detail in ("low", "medium", "high"):
                for color, plain in ((False, False), (True, False), (True, True)):
                    with self.subTest(cols=cols, rows=rows, detail=detail, color=color, plain=plain):
                        frame = lobby_frame((cols, rows), color, detail, NAMES, 5,
                                            INVITE, 1_000_000, 8, "A" * 200, plain)
                        self.assertLess(len(frame.splitlines()), rows)
                        self.assertLessEqual(max(map(width, frame.splitlines())), cols)
                        self.assertIn("Invite", frame)
                        self.assertIn(INVITE, frame)
                        self.assertIn("1,000,000 chips", frame)
                        self.assertIn("Blinds 5/10", frame)
                        self.assertIn("8 hands", frame)
                        for name in NAMES:
                            self.assertIn(name, frame)
                        self.assertIn("[Q] Leave", frame)
                        if plain or not color:
                            self.assertNotIn("\033", frame)
                        if plain:
                            self.assertTrue(frame.isascii())
        custom = lobby_frame((90, 30), False, "high", NAMES[:2], 0, INVITE, 1000, 4,
                             blind=20, growth="linear")
        self.assertIn("Blinds 10/20", custom)
        self.assertIn("Up 10/20 every 4 hands", custom)

    def test_only_host_with_company_can_start(self):
        for size in ((40, 12), (76, 21), (120, 36)):
            for count, seat in ((1, 0), (2, 0), (2, 1), (6, 0), (6, 4)):
                with self.subTest(size=size, count=count, seat=seat):
                    frame = lobby_frame(size, True, "high", NAMES[:count], seat,
                                        INVITE, 10, 0, "Table updated")
                    self.assertIn("Fixed blinds", frame)
                    self.assertIn("Table updated", frame)
                    self.assertIn("[Q] Leave", frame)
                    self.assertEqual(frame.count("HOST"), 1)
                    self.assertEqual(frame.count("YOU"), 1)
                    if seat:
                        self.assertIn("Waiting for host", frame)
                        self.assertNotIn("[Enter]", frame)
                    elif count == 1:
                        self.assertIn("Waiting for a second player", frame)
                        self.assertNotIn("[Enter]", frame)
                    else:
                        self.assertIn("[Enter] Start", frame)

    def test_plates_identify_the_correct_players(self):
        for seat in range(6):
            frame = lobby_frame((76, 21), True, "medium", NAMES, seat, INVITE, 500, 1)
            lines = ESCAPE.sub("", frame).splitlines()
            self.assertIn("Double every hand", frame)
            for i, name in enumerate(NAMES):
                y = next(j for j, line in enumerate(lines) if name in line)
                role = lines[y + 1].split("│")[1 + 2 * (i % 3)]
                self.assertEqual("HOST" in role, i == 0)
                self.assertEqual("YOU" in role, i == seat)

    def test_only_occupied_seats_get_portraits(self):
        for detail, color in (("high", True), ("medium", True), ("low", True), ("high", False)):
            with patch("lobby.portrait", wraps=portrait) as draw:
                frame = lobby_frame((90, 30), color, detail, NAMES[:4], 1, INVITE, 500, 8)
                self.assertEqual(frame.count("Open seat"), 2)
                expected = [0, 1, 2, 3] if color and detail != "low" else []
                self.assertEqual([call.args[3] for call in draw.call_args_list], expected)

    def test_tiny_plain_frame_preserves_invite_even_if_it_must_wrap(self):
        frame = lobby_frame((16, 8), True, "high", ["A"], 0, INVITE, 1000, 8,
                            "Closed · exit\n", plain=True)
        self.assertIn("Invite", frame)
        self.assertIn(INVITE, frame)
        self.assertTrue(frame.isascii())
        self.assertNotIn("\033", frame)
