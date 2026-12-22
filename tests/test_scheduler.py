from datetime import datetime
import unittest
from unittest.mock import patch

from scheduler import calculate, current, Plan, next_time, change


def stamp(day, hour, minute, sec=0):
    return int(datetime(2026, 12, day, hour, minute, sec).timestamp())


class ScheduleTests(unittest.TestCase):
    now = stamp(21, 22, 40, 15)

    def test_countdown(self):
        self.assertEqual(calculate(self.now, delay=("2", "30")),
                         Plan(stamp(22, 1, 10, 15)))

    def test_fixed(self):
        self.assertEqual(calculate(self.now, clock=("23", "00"), wake=("07", "00")),
                         Plan(stamp(21, 23, 0), stamp(22, 7, 0)))

    def test_tomorrow(self):
        self.assertEqual(calculate(self.now, clock=("01", "00"), wake=("02", "00")),
                         Plan(stamp(22, 1, 0), stamp(22, 2, 0)))

    def test_multiple_days(self):
        self.assertEqual(calculate(self.now, delay=("48", "30"), wake=("07", "00")),
                         Plan(stamp(23, 23, 10, 15), stamp(24, 7, 0)))

    def test_only_wake(self):
        self.assertEqual(calculate(self.now, wake=("06", "30")), Plan(0, stamp(22, 6, 30)))

    def test_current_minute(self):
        self.assertEqual(next_time(self.now, ("22", "40")), stamp(22, 22, 40))

    def test_invalid(self):
        for args in ({}, dict(delay=("0","0")), dict(delay=("0","60")),
                     dict(clock=("24","00")), dict(clock=("12","")),
                     dict(clock=("23","00"), wake=("23","00")),
                     dict(delay=("00","02"), wake=("22","43")),
                     dict(wake=(";","9"))):
            with self.subTest(args=args), self.assertRaises(ValueError):
                calculate(self.now, **args)

    @patch("scheduler.run")
    def test_restore(self, run):
        run.return_value = """Id=jedisleep-suspend.timer
Description=JediSleep 1797867000
ActiveState=active
SubState=waiting
Transient=yes
WakeSystem=no

Id=jedisleep-wake.timer
Description=JediSleep 1797869000
ActiveState=active
SubState=waiting
Transient=yes
WakeSystem=yes"""
        self.assertEqual(current(), Plan(1797867000, 1797869000))
        run.return_value = run.return_value.replace("WakeSystem=yes", "WakeSystem=no")
        with self.assertRaises(RuntimeError):
            current()

    @patch("scheduler.run")
    def test_no_unvalidated_commands(self, run):
        with self.assertRaises(ValueError):
            change(Plan("oops", 0))
        run.assert_not_called()

    @patch("scheduler.run")
    def test_args(self, run):
        change(Plan(self.now, self.now + 120))
        self.assertEqual(run.call_args.args[0][-3:], ["start", str(self.now), str(self.now + 120)])
