"""Unit tests for MAYA's local voice-interruption gate."""
from maya.voice_interrupt import (
    ECHO_SIMILARITY_MAX,
    VOICE_INTERRUPT_LEVEL_THRESHOLD,
    VOICE_INTERRUPT_REQUIRED_BLOCKS,
    is_voice_interrupt_candidate,
)


def test_threshold_and_persistence_are_less_noise_sensitive():
    assert VOICE_INTERRUPT_LEVEL_THRESHOLD == 0.03
    assert VOICE_INTERRUPT_REQUIRED_BLOCKS == 3


def test_vad_must_confirm_speech_and_level_must_clear_threshold():
    common = dict(echo_voice=False, echo_similarity=0.2, vad_available=True)
    assert not is_voice_interrupt_candidate(
        vad_voice=True, mic_level=VOICE_INTERRUPT_LEVEL_THRESHOLD - 0.001,
        **common,
    )
    assert not is_voice_interrupt_candidate(vad_voice=False, mic_level=0.8, **common)
    assert is_voice_interrupt_candidate(
        vad_voice=True, mic_level=VOICE_INTERRUPT_LEVEL_THRESHOLD, **common,
    )


def test_echo_similarity_blocks_assistant_echo_without_echo_guard_confirmation():
    assert not is_voice_interrupt_candidate(
        vad_voice=True, mic_level=0.5, echo_voice=False,
        echo_similarity=ECHO_SIMILARITY_MAX, vad_available=True,
    )
    assert is_voice_interrupt_candidate(
        vad_voice=True, mic_level=0.5, echo_voice=True,
        echo_similarity=ECHO_SIMILARITY_MAX, vad_available=True,
    )


def test_echo_guard_fallback_when_vad_is_unavailable():
    assert is_voice_interrupt_candidate(
        vad_voice=False, mic_level=0.0, echo_voice=True,
        echo_similarity=1.0, vad_available=False,
    )
    assert not is_voice_interrupt_candidate(
        vad_voice=True, mic_level=0.9, echo_voice=False,
        echo_similarity=0.0, vad_available=False,
    )
