import random
import unittest
from copy import deepcopy

from engine import Hand
from room import Room


def lobby(stack=1000):
    return Room("Host", stack=stack, level=8, rng=random.Random(1))


def action(room, move="call", total=0):
    return {"type": "act", "seq": room.seq, "move": move, "total": total}


def state(room):
    hand = vars(room.hand) if room.hand is not None else None
    return deepcopy((room.seq, room.names, room.offline, room.number, room.over, hand))


class RoomTests(unittest.TestCase):
    def reject(self, room, operation, *args):
        before = state(room)
        with self.assertRaises(ValueError):
            operation(*args)
        self.assertEqual(state(room), before)

    def accept(self, room, seat, message):
        seq = room.seq
        room.command(seat, message)
        self.assertGreater(room.seq, seq)

    def start(self, *guests, stack=1000):
        room = lobby(stack)
        for name in guests:
            room.join(name)
        self.accept(room, 0, {"type": "start"})
        return room

    def test_names_and_six_seat_limit(self):
        room = lobby()
        for name in ("", "a" * 11, "a b", "a.b", "é", "Ａ", "a\n"):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    Room(name, stack=1000, level=8, rng=random.Random(1))
                self.reject(room, room.join, name)
        self.reject(room, room.join, "hOSt")
        guests = ["A", "B_23-abcde", "C", "D", "E"]
        for seat, name in enumerate(guests, 1):
            seq = room.seq
            self.assertEqual(room.join(name), seat)
            self.assertGreater(room.seq, seq)
            if seat == 1:
                self.reject(room, room.join, "a")
        self.assertEqual(room.names, ["Host", *guests])
        self.reject(room, room.join, "Extra")

    def test_custom_blinds_are_posted(self):
        room = Room("Host", stack=1000, level=4, rng=random.Random(1), blind=50, growth="linear")
        room.join("Alice")
        room.command(0, {"type": "start"})
        self.assertEqual(room.hand.blind, 50)
        self.assertEqual(room.hand.players[room.hand.bb].bet, 50)
        room.number = 4
        room._deal()
        self.assertEqual(room.hand.blind, 100)

    def test_start_requires_host_and_guest_and_closes_lobby(self):
        room = lobby()
        self.assertIsNone(room.hand)
        self.assertEqual(room.number, 0)
        self.reject(room, room.command, 0, {"type": "start"})
        guest = room.join("Alice")
        self.reject(room, room.command, guest, {"type": "start"})
        self.reject(room, room.command, 0, action(room))
        self.accept(room, 0, {"type": "start"})
        self.assertIsInstance(room.hand, Hand)
        self.assertEqual(room.number, 1)
        self.reject(room, room.join, "Late")
        self.reject(room, room.command, 0, {"type": "start"})
        self.reject(room, room.command, 0, {"type": "next", "seq": room.seq})

    def test_only_current_actor_with_current_sequence_can_act(self):
        room = self.start("Alice")
        old = action(room)
        self.reject(room, room.command, 1, old)
        self.accept(room, 0, old)
        self.reject(room, room.command, 1, old)
        self.reject(room, room.command, 0, action(room))
        self.reject(room, room.command, 1, action(room, "win"))
        self.accept(room, 1, action(room))
        self.assertEqual(room.hand.street, 1)

    def test_illegal_raises_leave_hand_unchanged(self):
        room = self.start("Alice")
        moves = room.hand.moves()
        for total in (-1, 0, moves.minimum - 1, moves.maximum + 1,
                      float(moves.minimum), str(moves.minimum), True, None):
            with self.subTest(total=total):
                self.reject(room, room.command, 0, action(room, "raise", total))
        self.accept(room, 0, action(room, "raise", moves.minimum))
        self.assertEqual(room.hand.players[0].bet, moves.minimum)

    def test_streets_showdown_and_next_button(self):
        room = self.start("Alice", "Bob")
        hand = room.hand
        self.assertEqual([p.name for p in hand.players], ["Host", "Alice", "Bob"])
        for street, size in enumerate((0, 3, 4, 5)):
            for seat in ((0, 1, 2) if street == 0 else (1, 2, 0)):
                self.assertEqual((hand.street, len(hand.board), hand.actor), (street, size, seat))
                self.assertEqual(sum(p.stack for p in hand.players) + hand.pot, 3000)
                self.accept(room, seat, action(room))
        self.assertTrue(hand.done)
        self.assertFalse(room.over)
        self.assertEqual(sum(hand.payouts), hand.pot)
        self.assertEqual(sum(p.stack for p in hand.players), 3000)
        self.reject(room, room.command, 0, action(room))
        self.reject(room, room.command, 0, {"type": "next", "seq": room.seq - 1})
        message = {"type": "next", "seq": room.seq}
        self.reject(room, room.command, 1, message)
        self.accept(room, 0, message)
        self.assertEqual(room.number, 2)
        self.assertEqual((room.hand.button, room.hand.actor), (1, 1))
        self.assertEqual(sum(p.stack for p in room.hand.players) + room.hand.pot, 3000)

    def test_all_in_call_runs_out_board_and_ends_tournament(self):
        room = self.start("Alice", stack=10)
        self.accept(room, 0, action(room))
        self.assertTrue(room.hand.done)
        self.assertEqual(len(room.hand.board), 5)
        self.assertEqual(sorted(p.stack for p in room.hand.players), [0, 20])
        self.assertTrue(room.over)
        self.reject(room, room.command, 0, {"type": "next", "seq": room.seq})

    def test_next_hand_can_close_from_blinds_alone(self):
        room = self.start("Alice", stack=10)
        self.accept(room, 0, action(room, "fold"))
        self.assertTrue(room.hand.done)
        self.assertEqual([p.stack for p in room.hand.players], [5, 15])
        self.accept(room, 0, {"type": "next", "seq": room.seq})
        self.assertTrue(room.hand.done)
        self.assertEqual(len(room.hand.board), 5)
        self.assertEqual(room.hand.pot, 10)
        self.assertEqual(sum(p.stack for p in room.hand.players), 20)

    def test_leave_frees_lobby_seat_but_preserves_playing_seat(self):
        room = lobby()
        alice = room.join("Alice")
        room.join("Bob")
        seq = room.seq
        room.leave(alice)
        self.assertGreater(room.seq, seq)
        self.assertEqual(room.names, ["Host", "Bob"])
        self.assertEqual(room.offline, set())
        self.assertEqual(room.join("Alice"), 2)
        self.accept(room, 0, {"type": "start"})
        seq = room.seq
        room.leave(1)
        self.assertGreater(room.seq, seq)
        self.assertEqual(room.offline, {1})
        self.assertEqual(room.names, ["Host", "Bob", "Alice"])
        self.assertEqual([p.name for p in room.hand.players], room.names)
