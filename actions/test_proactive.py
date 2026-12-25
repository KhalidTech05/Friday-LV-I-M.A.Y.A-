"""Deterministic unit tests for Phase 11 ProactiveEngine 3.0."""
from __future__ import annotations

import unittest
from datetime import datetime

from actions.proactive import ProactiveConfig, ProactiveEngine


class ProactiveEngineTests(unittest.TestCase):
    def _cfg(self, **overrides) -> ProactiveConfig:
        base = dict(
            enabled=True,
            min_silence_secs=60,
            check_cooldown=120,
            max_per_hour=2,
            quiet_hours_start=23,
            quiet_hours_end=7,
            snooze_minutes=30,
            allow_high_urgency_in_quiet_hours=False,
            min_relevance=0.3,
            topic_cooldown_secs=600,
        )
        base.update(overrides)
        return ProactiveConfig(**base)

    def test_silence_and_cooldown_gate(self):
        eng = ProactiveEngine(config=self._cfg())
        day = datetime(2026, 12, 19, 14, 0)
        # Too soon after user speech
        self.assertFalse(eng.should_trigger(last_user_speech=100.0, now_dt=day, now_mono=130.0))
        # Silent long enough
        self.assertTrue(eng.should_trigger(last_user_speech=100.0, now_dt=day, now_mono=200.0))
        eng.mark_triggered(now_mono=200.0)
        # Blocked by cooldown
        self.assertFalse(eng.should_trigger(last_user_speech=100.0, now_dt=day, now_mono=260.0))
        # Allowed after cooldown
        self.assertTrue(eng.should_trigger(last_user_speech=100.0, now_dt=day, now_mono=330.0))

    def test_quiet_hours_wrap_around_and_same_day(self):
        eng = ProactiveEngine(config=self._cfg(quiet_hours_start=23, quiet_hours_end=7))
        self.assertTrue(eng.in_quiet_hours(datetime(2026, 12, 19, 23, 30)))
        self.assertTrue(eng.in_quiet_hours(datetime(2026, 12, 19, 2, 15)))
        self.assertFalse(eng.in_quiet_hours(datetime(2026, 12, 19, 7, 0)))
        self.assertFalse(eng.in_quiet_hours(datetime(2026, 12, 19, 15, 0)))

        eng2 = ProactiveEngine(config=self._cfg(quiet_hours_start=13, quiet_hours_end=15))
        self.assertTrue(eng2.in_quiet_hours(datetime(2026, 12, 19, 14, 0)))
        self.assertFalse(eng2.in_quiet_hours(datetime(2026, 12, 19, 16, 0)))

        eng3 = ProactiveEngine(config=self._cfg(quiet_hours_start=None, quiet_hours_end=None))
        self.assertFalse(eng3.in_quiet_hours(datetime(2026, 12, 19, 3, 0)))

    def test_high_urgency_quiet_hours_override(self):
        night = datetime(2026, 12, 19, 2, 0)
        eng = ProactiveEngine(config=self._cfg(allow_high_urgency_in_quiet_hours=False))
        self.assertFalse(eng.should_trigger(0.0, urgency="high", now_dt=night, now_mono=500.0))

        eng_allow = ProactiveEngine(config=self._cfg(allow_high_urgency_in_quiet_hours=True))
        self.assertFalse(eng_allow.should_trigger(0.0, urgency="normal", now_dt=night, now_mono=500.0))
        self.assertTrue(eng_allow.should_trigger(0.0, urgency="high", now_dt=night, now_mono=500.0))

    def test_pause_resume_and_snooze(self):
        day = datetime(2026, 12, 19, 11, 0)
        eng = ProactiveEngine(config=self._cfg())
        eng.pause()
        self.assertFalse(eng.should_trigger(0.0, now_dt=day, now_mono=1000.0))
        eng.resume()
        self.assertTrue(eng.should_trigger(0.0, now_dt=day, now_mono=1000.0))

        until = eng.snooze(10)
        self.assertTrue(eng.is_snoozed(now_mono=until - 1.0))
        self.assertFalse(eng.should_trigger(0.0, now_dt=day, now_mono=until - 1.0))
        eng.clear_snooze()
        self.assertTrue(eng.should_trigger(0.0, now_dt=day, now_mono=1000.0))

    def test_hourly_rate_limit(self):
        day = datetime(2026, 12, 19, 12, 0)
        eng = ProactiveEngine(config=self._cfg(max_per_hour=2, check_cooldown=10))
        eng.mark_triggered(now_mono=100.0)
        eng.mark_triggered(now_mono=200.0)
        self.assertEqual(eng.triggers_last_hour(now_mono=300.0), 2)
        self.assertFalse(eng.should_trigger(0.0, now_dt=day, now_mono=300.0))
        # After > 1h from first trigger, slot frees up
        self.assertTrue(eng.should_trigger(0.0, now_dt=day, now_mono=3705.0))

    def test_dismissal_backoff_and_engagement_reset(self):
        eng = ProactiveEngine(config=self._cfg(check_cooldown=100, max_backoff_multiplier=3.0))
        self.assertEqual(eng.effective_cooldown(), 100.0)
        self.assertEqual(eng.record_dismissal(), 1.5)
        self.assertEqual(eng.effective_cooldown(), 150.0)
        self.assertEqual(eng.record_dismissal(), 2.25)
        self.assertEqual(eng.record_dismissal(), 3.0)  # capped
        eng.record_engagement()
        self.assertEqual(eng.effective_cooldown(), 100.0)

    def test_evaluate_signal_relevance_and_topic_dedup(self):
        day = datetime(2026, 12, 19, 15, 0)
        eng = ProactiveEngine(config=self._cfg(min_relevance=0.4, topic_cooldown_secs=600))
        low = eng.evaluate_signal("news", "minor update", relevance=0.2, now_dt=day, now_mono=100.0)
        self.assertFalse(low["allow"])
        self.assertEqual(low["reason"], "below_relevance")

        ok = eng.evaluate_signal("news", "major update", relevance=0.8, now_dt=day, now_mono=100.0)
        self.assertTrue(ok["allow"])
        eng.mark_triggered(topic="news", now_mono=100.0)

        dup = eng.evaluate_signal("NEWS", "repeat update", relevance=0.9, now_dt=day, now_mono=200.0)
        self.assertFalse(dup["allow"])
        self.assertEqual(dup["reason"], "topic_cooldown")

        later = eng.evaluate_signal("news", "fresh update", relevance=0.9, now_dt=day, now_mono=750.0)
        self.assertTrue(later["allow"])

    def test_status_snapshot_and_prompt_signals(self):
        day = datetime(2026, 12, 19, 10, 0)
        eng = ProactiveEngine(config=self._cfg())
        snap = eng.status(now_dt=day, now_mono=500.0)
        self.assertTrue(snap["enabled"])
        self.assertFalse(snap["quiet_hours"])
        self.assertEqual(snap["triggers_last_hour"], 0)

        prompt = eng.build_prompt(
            memory={},
            monitors=["AI news"],
            recent_turns=["YOU: Salam"],
            signals=["CPU steady at 29%", "1 routine active"],
        )
        self.assertIn("[PROACTIVE_CHECK]", prompt)
        self.assertIn("Active signals:", prompt)
        self.assertIn("CPU steady at 29%", prompt)
        self.assertIn("AI news", prompt)


if __name__ == "__main__":
    unittest.main()
