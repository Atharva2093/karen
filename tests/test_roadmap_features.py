"""Behaviour of the Phase 6-10 features."""
import datetime
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import commands
import info_services
import main
import productivity
import system_extras
from context import ConversationContext

NOW = datetime.datetime(2026, 3, 10, 14, 0, 0)


class TempStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = productivity.Store(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()


class Productivity(TempStore):
    def test_time_expressions(self):
        cases = {
            "in 10 minutes": NOW + datetime.timedelta(minutes=10),
            "in 2 hours": NOW + datetime.timedelta(hours=2),
            "at 5pm": NOW.replace(hour=17),
            "at 9:30 am": NOW.replace(day=11, hour=9, minute=30),  # already past today
        }
        for text, expected in cases.items():
            self.assertEqual(productivity.parse_when(text, NOW), expected, text)
        self.assertIsNone(productivity.parse_when("at 29:00", NOW))

    def test_reminders_fire_once(self):
        self.store.add_reminder("stretch", NOW + datetime.timedelta(minutes=5))
        self.assertEqual(self.store.pop_due(NOW), [])
        later = NOW + datetime.timedelta(minutes=6)
        self.assertEqual([r["text"] for r in self.store.pop_due(later)], ["stretch"])
        self.assertEqual(self.store.pop_due(later), [])

    def test_todos_persist(self):
        item = self.store.add_todo("buy milk")
        again = productivity.Store(self.tmp.name)
        self.assertEqual([t["text"] for t in again.todos()], ["buy milk"])
        self.assertTrue(again.complete_todo(item))
        self.assertEqual(again.todos(), [])
        self.assertFalse(again.complete_todo(999))

    def test_notes_append(self):
        self.store.add_note("first idea", NOW)
        self.store.add_note("second idea", NOW)
        self.assertIn("first idea", self.store.read_notes())
        self.assertIn("second idea", self.store.read_notes())


class Commands(TempStore):
    def run_command(self, text):
        return commands.handle(text, self.store, {}, now=NOW)

    def test_reminder_phrasings(self):
        for text in ("remind me in 10 minutes to call mum", "remind me to call mum in 10 minutes"):
            self.assertIn("call mum", self.run_command(text)["response"], text)
        self.assertEqual(len(self.store.reminders()), 2)
        self.run_command("set a timer for 5 minutes")
        self.assertEqual(len(self.store.reminders()), 3)

    def test_todo_round_trip(self):
        self.run_command("add buy milk to my todo list")
        self.assertIn("buy milk", self.run_command("what's on my to-do list")["response"])
        number = self.store.todos()[0]["id"]
        self.run_command(f"complete todo {number}")
        self.assertEqual(self.store.todos(), [])

    def test_unrelated_text_falls_through(self):
        for text in ("open spotify", "volume up", "what is the speed of light", "open the news app"):
            self.assertIsNone(self.run_command(text), text)

    def test_words_that_are_not_playing_apps_fall_through(self):
        with patch.object(system_extras, "set_app_volume", return_value={"success": False, "error": "none"}):
            for text in ("mute notifications", "turn the volume 50", "mute my microphone"):
                self.assertIsNone(self.run_command(text), text)

    def test_cleanup_asks_before_deleting(self):
        report = {"bytes": 2048, "files": ["/x/a"]}
        with patch.object(system_extras, "scan_cleanup", return_value=report):
            result = self.run_command("clean up disk")
        self.assertEqual(result["confirm"], "cleanup")


class Information(unittest.TestCase):
    def test_weather(self):
        replies = [
            {"results": [{"name": "Pune", "latitude": 18.5, "longitude": 73.8}]},
            {"current": {"temperature_2m": 27.4, "weather_code": 0},
             "daily": {"temperature_2m_max": [31], "temperature_2m_min": [19],
                       "precipitation_probability_max": [10]}},
        ]
        with patch.object(info_services, "fetch_json", side_effect=replies):
            text = info_services.weather("Pune")
        self.assertIn("Pune", text)
        self.assertIn("27", text)
        self.assertIn("clear", text)

    def test_weather_needs_a_city(self):
        self.assertIn("city", info_services.weather(""))

    def test_network_failure_is_reported(self):
        with patch.object(info_services, "fetch", side_effect=OSError("offline")):
            self.assertIn("could not", info_services.weather("Pune"))
            self.assertIn("could not", info_services.news(["https://example.com/rss"]))

    def test_news_headlines(self):
        rss = b"<rss><channel><item><title>Alpha</title></item><item><title>Beta</title></item></channel></rss>"
        with patch.object(info_services, "fetch", return_value=rss):
            text = info_services.news(["https://example.com/rss"])
        self.assertIn("Alpha", text)
        self.assertIn("Beta", text)

    def test_only_web_feeds_are_fetched(self):
        with self.assertRaises(ValueError):
            info_services.fetch("file:///etc/passwd")

    def test_alerts_respect_cooldown(self):
        monitor = info_services.AlertMonitor(cooldown=600)
        stats = {"temperature": "91.0°C", "battery_pct": 12, "battery_status": "Discharging", "disk_pct": 95}
        self.assertEqual(len(monitor.check(stats, now=1000)), 3)
        self.assertEqual(monitor.check(stats, now=1100), [])
        self.assertEqual(len(monitor.check(stats, now=1700)), 3)

    def test_no_battery_alert_without_a_battery(self):
        stats = {"temperature": "N/A", "battery_pct": 0, "battery_status": "Unknown", "disk_pct": 10}
        self.assertEqual(info_services.AlertMonitor().check(stats, now=1), [])


class SystemExtras(unittest.TestCase):
    def test_cleanup_only_removes_old_files_in_listed_folders(self):
        with tempfile.TemporaryDirectory() as home:
            cache = os.path.join(home, ".cache", "thumbnails")
            os.makedirs(cache)
            outside = os.path.join(home, "keep.txt")
            old, fresh = os.path.join(cache, "old.png"), os.path.join(cache, "fresh.png")
            for path in (outside, old, fresh):
                with open(path, "w") as f:
                    f.write("x")
            os.utime(old, (0, 0))
            os.utime(outside, (0, 0))
            os.symlink(outside, os.path.join(cache, "link.png"))
            report = system_extras.scan_cleanup(home=home)
            self.assertEqual(report["files"], [old])
            system_extras.run_cleanup(report["files"], home=home)
            self.assertFalse(os.path.exists(old))
            self.assertTrue(os.path.exists(fresh))
            system_extras.run_cleanup([outside], home=home)
            self.assertTrue(os.path.exists(outside))

    def test_app_volume_matches_by_name(self):
        streams = '[{"index": 42, "properties": {"application.name": "Spotify"}}]'
        calls = []

        def fake(args, timeout=5):
            calls.append(args)
            return {"success": True, "stdout": streams, "stderr": "", "exit_code": 0}

        with patch.object(system_extras, "run_command", side_effect=fake), \
             patch.object(system_extras, "host_which", return_value=True):
            self.assertTrue(system_extras.set_app_volume("spotify", "40%")["success"])
            self.assertFalse(system_extras.set_app_volume("vlc", "40%")["success"])
            self.assertFalse(system_extras.set_app_volume("spotify", "loud")["success"])
        self.assertIn(["pactl", "set-sink-input-volume", "42", "40%"], calls)

    def test_update_check_reads_dnf_exit_code(self):
        reply = {"success": False, "exit_code": 100, "stdout": "vim.x86_64 9 updates\ncurl.x86_64 8 updates", "stderr": ""}
        with patch.object(system_extras, "run_command", return_value=reply), \
             patch.object(system_extras, "host_which", return_value=True):
            self.assertIn("2", system_extras.check_updates())


class Context(unittest.TestCase):
    def test_follow_ups_refer_to_the_last_change(self):
        ctx = ConversationContext()
        ctx.remember({"brightness_change": "+10%"})
        self.assertEqual(ctx.follow_up("a bit more")["brightness_change"], "+10%")
        self.assertEqual(ctx.follow_up("a bit less")["brightness_change"], "-10%")
        self.assertEqual(ctx.follow_up("do that again")["brightness_change"], "+10%")

    def test_ambiguous_request_is_clarified(self):
        ctx = ConversationContext()
        self.assertIn("volume or", ctx.follow_up("turn it up")["response"])
        self.assertEqual(ctx.follow_up("brightness")["brightness_change"], "+10%")

    def test_choosing_between_file_matches(self):
        ctx = ConversationContext()
        ctx.offer_files(["/h/a.pdf", "/h/b.pdf"])
        self.assertEqual(ctx.follow_up("open the second one")["open_path"], "/h/b.pdf")
        self.assertIsNone(ctx.follow_up("open the second one"))

    def test_undo_restores_previous_levels(self):
        ctx = ConversationContext()
        ctx.push_undo("volume", "30%")
        self.assertEqual(ctx.pop_undo(), ("volume", "30%"))
        self.assertIsNone(ctx.pop_undo())


class Api(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        patcher = patch.object(main, "store", productivity.Store(self.tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)
        self.client = TestClient(main.app)
        self.headers = {"X-Karen-Token": main.get_or_create_auth_token()}

    def send(self, text):
        return self.client.post("/api/command", headers=self.headers, json={"query": text}).json()

    def test_command_adds_todo_without_calling_a_model(self):
        with patch.object(main, "query_jarvis") as model:
            self.send("add call the bank to my todo list")
        model.assert_not_called()
        data = self.client.get("/api/productivity", headers=self.headers).json()
        self.assertEqual(data["todos"][0]["text"], "call the bank")

    def test_voice_undo_restores_volume(self):
        with patch.object(main.SystemController, "get_volume", return_value={"volume": 30, "muted": False}), \
             patch.object(main.SystemController, "set_volume", return_value={"success": True, "current": {}}) as setter:
            self.send("set volume to 80")
            self.send("undo")
        self.assertEqual(setter.call_args_list[-1].args, ("30%",))

    def test_cleanup_runs_only_after_yes(self):
        report = {"bytes": 1, "files": ["/x/a"]}
        with patch.object(system_extras, "scan_cleanup", return_value=report), \
             patch.object(system_extras, "run_cleanup", return_value={"removed": 1, "bytes": 1}) as runner:
            self.send("clean up disk")
            runner.assert_not_called()
            self.send("yes")
        runner.assert_called_once_with(["/x/a"])


if __name__ == "__main__":
    unittest.main()
