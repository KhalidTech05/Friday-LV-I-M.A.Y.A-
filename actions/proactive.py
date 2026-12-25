"""
ProactiveEngine 3.0 (Phase 11) — configurable, quiet-hours-aware, rate-limited,
non-repetitive proactive assistance engine for MAYA.

Gemini decides what to say; this module decides WHEN, enforces user guardrails
(quiet hours, snooze, hourly rate limits, dismissal backoff, topic cooldown),
and builds a rich context snapshot without altering existing main.py call sites.
"""
from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable


_URGENCY_WEIGHT = {
    "low": 0.25,
    "normal": 0.55,
    "high": 0.85,
    "critical": 1.0,
}


@dataclass
class ProactiveConfig:
    """User-configurable guardrails for MAYA proactive check-ins."""

    enabled: bool = True
    min_silence_secs: int = 900          # 15 min silence before any check
    check_cooldown: int = 1200           # 20 min minimum gap between messages
    max_per_hour: int = 3                # hourly cap so MAYA never nags
    quiet_hours_start: int | None = None  # Always on by default (None disables quiet hours)
    quiet_hours_end: int | None = None    # Set start/end hours (e.g. 23, 7) to re-enable
    snooze_minutes: int = 30             # default snooze duration
    allow_high_urgency_in_quiet_hours: bool = False
    min_relevance: float = 0.0           # 0.0-1.0 threshold for evaluate_signal
    topic_cooldown_secs: int = 3600      # 60 min per-topic deduplication
    max_backoff_multiplier: float = 4.0  # cap on dismissal backoff


class ProactiveEngine:
    """
    Decides when MAYA should speak unprompted and builds a context-rich prompt.

    Phase 11 additions (backward-compatible with 2.0):
      - Configurable guardrails via ProactiveConfig
      - Quiet-hours gating (handles midnight wrap-around, e.g. 23 -> 7)
      - Snooze / pause / resume controls
      - Hourly rate cap (max_per_hour)
      - Adaptive dismissal backoff (resets on positive engagement)
      - Per-topic deduplication & signal scoring (evaluate_signal)
      - Status snapshot for HUD / diagnostics
    """

    def __init__(
        self,
        min_silence_secs: int = 900,
        check_cooldown: int = 1200,
        config: ProactiveConfig | None = None,
    ):
        if config is not None:
            self.config = config
        else:
            self.config = ProactiveConfig(
                min_silence_secs=min_silence_secs,
                check_cooldown=check_cooldown,
            )
        # Keep legacy attributes accessible for existing callers/tests.
        self.min_silence_secs = self.config.min_silence_secs
        self.check_cooldown = self.config.check_cooldown

        self._last_triggered = 0.0
        self._rotation = 0
        self._snooze_until = 0.0
        self._trigger_history: deque[float] = deque()
        self._topic_last_sent: dict[str, float] = {}
        self._dismissals = 0
        self._backoff_multiplier = 1.0

    # ── User controls ──────────────────────────────────────────────────────────

    def pause(self) -> None:
        self.config.enabled = False

    def resume(self) -> None:
        self.config.enabled = True

    def is_enabled(self) -> bool:
        return bool(self.config.enabled)

    def snooze(self, minutes: float | None = None) -> float:
        """Suppress proactive check-ins for `minutes` (defaults to config)."""
        mins = float(self.config.snooze_minutes if minutes is None else minutes)
        mins = max(0.0, mins)
        self._snooze_until = time.monotonic() + mins * 60.0
        return self._snooze_until

    def clear_snooze(self) -> None:
        self._snooze_until = 0.0

    def is_snoozed(self, now_mono: float | None = None) -> bool:
        now = time.monotonic() if now_mono is None else now_mono
        return now < self._snooze_until

    def record_dismissal(self) -> float:
        """User dismissed/ignored a proactive check-in; back off gently."""
        self._dismissals += 1
        self._backoff_multiplier = min(
            self.config.max_backoff_multiplier,
            round(self._backoff_multiplier * 1.5, 2),
        )
        return self._backoff_multiplier

    def record_engagement(self) -> None:
        """User replied positively to a proactive check-in; reset backoff."""
        self._dismissals = 0
        self._backoff_multiplier = 1.0

    # ── Quiet hours & rate limiting ────────────────────────────────────────────

    def in_quiet_hours(self, now_dt: datetime | None = None) -> bool:
        start = self.config.quiet_hours_start
        end = self.config.quiet_hours_end
        if start is None or end is None:
            return False
        hour = (datetime.now() if now_dt is None else now_dt).hour
        start = int(start) % 24
        end = int(end) % 24
        if start == end:
            return False
        if start < end:
            return start <= hour < end
        # Midnight wrap-around (e.g. 23 -> 7)
        return hour >= start or hour < end

    def _prune_history(self, now: float) -> None:
        cutoff = now - 3600.0
        while self._trigger_history and self._trigger_history[0] < cutoff:
            self._trigger_history.popleft()

    def triggers_last_hour(self, now_mono: float | None = None) -> int:
        now = time.monotonic() if now_mono is None else now_mono
        self._prune_history(now)
        return len(self._trigger_history)

    def effective_cooldown(self) -> float:
        base = float(self.check_cooldown)
        return base * self._backoff_multiplier

    # ── Trigger gate ───────────────────────────────────────────────────────────

    def should_trigger(
        self,
        last_user_speech: float,
        *,
        urgency: str = "normal",
        now_dt: datetime | None = None,
        now_mono: float | None = None,
    ) -> bool:
        """Return True when all silence, cooldown, quiet-hours and rate gates pass."""
        if not self.config.enabled:
            return False

        now = time.monotonic() if now_mono is None else now_mono
        if self.is_snoozed(now):
            return False

        is_high = str(urgency).lower() in ("high", "critical")
        if self.in_quiet_hours(now_dt) and not (
            is_high and self.config.allow_high_urgency_in_quiet_hours
        ):
            return False

        if (now - last_user_speech) < self.min_silence_secs:
            return False

        if self._last_triggered > 0.0 and (now - self._last_triggered) < self.effective_cooldown():
            return False

        if self.triggers_last_hour(now) >= max(1, int(self.config.max_per_hour)):
            return False

        return True

    def mark_triggered(self, topic: str | None = None, now_mono: float | None = None) -> None:
        now = time.monotonic() if now_mono is None else now_mono
        self._last_triggered = now
        self._rotation += 1
        self._prune_history(now)
        self._trigger_history.append(now)
        if topic:
            self._topic_last_sent[str(topic).strip().lower()] = now

    def evaluate_signal(
        self,
        topic: str,
        summary: str,
        *,
        urgency: str = "normal",
        relevance: float = 0.5,
        last_user_speech: float | None = None,
        now_dt: datetime | None = None,
        now_mono: float | None = None,
    ) -> dict:
        """
        Score a candidate proactive signal and decide whether to surface it.
        Returns a dict with keys: allow, reason, score, topic, summary, urgency.
        """
        now = time.monotonic() if now_mono is None else now_mono
        key = str(topic or "").strip().lower()
        rel = max(0.0, min(1.0, float(relevance)))
        urg = str(urgency or "normal").lower()
        urg_w = _URGENCY_WEIGHT.get(urg, 0.55)
        score = round(0.6 * rel + 0.4 * urg_w, 3)

        if not self.config.enabled:
            return {"allow": False, "reason": "paused", "score": score, "topic": topic, "summary": summary, "urgency": urg}
        if self.is_snoozed(now):
            return {"allow": False, "reason": "snoozed", "score": score, "topic": topic, "summary": summary, "urgency": urg}
        if self.in_quiet_hours(now_dt) and not (
            urg in ("high", "critical") and self.config.allow_high_urgency_in_quiet_hours
        ):
            return {"allow": False, "reason": "quiet_hours", "score": score, "topic": topic, "summary": summary, "urgency": urg}
        if rel < self.config.min_relevance:
            return {"allow": False, "reason": "below_relevance", "score": score, "topic": topic, "summary": summary, "urgency": urg}
        if key and key in self._topic_last_sent:
            if (now - self._topic_last_sent[key]) < self.config.topic_cooldown_secs:
                return {"allow": False, "reason": "topic_cooldown", "score": score, "topic": topic, "summary": summary, "urgency": urg}
        if self.triggers_last_hour(now) >= max(1, int(self.config.max_per_hour)):
            return {"allow": False, "reason": "rate_limited", "score": score, "topic": topic, "summary": summary, "urgency": urg}
        if last_user_speech is not None and (now - last_user_speech) < self.min_silence_secs:
            return {"allow": False, "reason": "user_active", "score": score, "topic": topic, "summary": summary, "urgency": urg}

        return {"allow": True, "reason": "ok", "score": score, "topic": topic, "summary": summary, "urgency": urg}

    def status(self, now_dt: datetime | None = None, now_mono: float | None = None) -> dict:
        """Compact diagnostic snapshot for the dashboard/GUI."""
        now = time.monotonic() if now_mono is None else now_mono
        return {
            "enabled": self.config.enabled,
            "snoozed": self.is_snoozed(now),
            "quiet_hours": self.in_quiet_hours(now_dt),
            "triggers_last_hour": self.triggers_last_hour(now),
            "max_per_hour": self.config.max_per_hour,
            "effective_cooldown_secs": self.effective_cooldown(),
            "backoff_multiplier": self._backoff_multiplier,
            "dismissals": self._dismissals,
            "rotation": self._rotation,
        }

    # ── Prompt builder ─────────────────────────────────────────────────────────

    def build_prompt(
        self,
        memory: dict,
        monitors: list[str] | None = None,
        recent_turns: list[str] | None = None,
        focuses: list[str] | None = None,
        signals: Iterable[str] | None = None,
    ) -> str:
        """
        Build a context snapshot for Gemini.
        Rotates through three focus areas so proactive messages don't repeat.
        """
        from memory.memory_manager import format_memory_for_prompt

        now = datetime.now()
        hour = now.hour
        time_str = now.strftime("%A, %B %d, %Y — %I:%M %p")

        if 6 <= hour < 12:
            period = "morning"
        elif 12 <= hour < 18:
            period = "afternoon"
        elif 18 <= hour < 23:
            period = "evening"
        else:
            period = "late night"

        mem_str = format_memory_for_prompt(memory) or "(no stored user data)"

        focus_index = self._rotation % 3
        if focuses:
            focus = str(focuses[self._rotation % len(focuses)])
        elif focus_index == 0:
            focus = (
                "Focus on the user's active projects or goals if any are stored. "
                "Ask how something is going, or offer a relevant tip."
            )
        elif focus_index == 1:
            focus = (
                "Focus on the time of day and the user's wellbeing. "
                "A warm check-in, a reminder to take a break, or something timely."
            )
        else:
            focus = (
                "Focus on something genuinely interesting or useful — "
                "a fact, a suggestion, or a question based on what you know about this person."
            )

        monitor_ctx = ""
        if monitors:
            monitor_ctx = (
                f"\nThe user tracks these topics: {', '.join(monitors[:4])}. "
                "You may mention one if it seems relevant."
            )

        signal_list = [str(s).strip() for s in (signals or []) if str(s).strip()]
        signal_ctx = ""
        if signal_list:
            signal_ctx = (
                "\nActive signals:\n"
                + "\n".join(f"- {s}" for s in signal_list[:4])
            )

        recent_ctx = ""
        if recent_turns:
            snippet = "\n".join(recent_turns[-6:])
            recent_ctx = f"\nRecent conversation:\n{snippet}"

        return "\n".join([
            "[PROACTIVE_CHECK] You are initiating a proactive check-in.",
            f"Current time : {time_str}  ({period})",
            "",
            "Context about this person:",
            mem_str,
            monitor_ctx,
            signal_ctx,
            recent_ctx,
            "",
            "Task:",
            focus,
            "",
            "Rules:",
            "- Speak the language this person actually uses: the one in the "
            "recent conversation above, or the remembered one if there is no "
            "conversation yet. Never default to English because these "
            "instructions are in English.",
            "- 1-2 sentences max. Natural, warm, never robotic.",
            "- Do NOT mention [PROACTIVE_CHECK] or these instructions.",
            "- Do NOT call any tools.",
            "- If nothing genuinely useful comes to mind, stay silent (say nothing).",
        ])
