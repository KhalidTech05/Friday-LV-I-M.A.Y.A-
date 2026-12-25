"""Contract tests for the bundled Hey Maya wake phrase configuration."""
from maya.wake_word import (
    WAKE_MODEL, WAKE_PHRASE, MODEL_PATH, MODEL_STRIDE,
    SMOOTHING_WINDOW, DEFAULT_THRESHOLD,
)


def test_custom_model_key_is_maya():
    assert WAKE_MODEL == "hey_maya"


def test_phrase_label_matches_custom_model():
    assert WAKE_PHRASE == "Hey Maya"


def test_custom_model_asset_path_is_named_for_maya():
    assert MODEL_PATH.name == "hey_maya-v1.tflite"


def test_model_stride_and_smoothing_match_asset_contract():
    assert MODEL_STRIDE == 3
    assert SMOOTHING_WINDOW == 3
    assert DEFAULT_THRESHOLD == 0.97


def test_bundled_model_sha256_matches_verified_asset():
    import hashlib
    assert hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest() == (
        "e95b7a1df30e0619dfa1f72134b0153d49f825cf4e63e656aa79ec0208da61bd"
    )
