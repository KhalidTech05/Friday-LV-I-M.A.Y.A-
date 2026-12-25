"""Local speech gate used while MAYA is speaking.

This is intentionally separate from wake-word detection. It reduces accidental
barge-in from room noise while keeping the microphone decision local.
"""
from __future__ import annotations

# HUD-normalized microphone level. Higher means a clearer/louder voice is needed.
VOICE_INTERRUPT_LEVEL_THRESHOLD = 0.03
# Three 64 ms callback blocks (~192 ms) provide a short persistence requirement.
VOICE_INTERRUPT_REQUIRED_BLOCKS = 3
ECHO_SIMILARITY_MAX = 0.78


def is_voice_interrupt_candidate(
    *, vad_voice: bool, mic_level: float, echo_voice: bool,
    echo_similarity: float, vad_available: bool,
) -> bool:
    """Return whether a block qualifies as user speech for barge-in."""
    if vad_available:
        return bool(
            vad_voice
            and mic_level >= VOICE_INTERRUPT_LEVEL_THRESHOLD
            and (echo_voice or echo_similarity < ECHO_SIMILARITY_MAX)
        )
    # Conservative fallback when WebRTC VAD is unavailable.
    return bool(echo_voice)
