# MAYA Identity Migration Report

## Scope

The cumulative project archive `Maya_Envolved_Inte.zip` was audited before Phase 8. The Python project root is `Maya/`, and the canonical assistant package is `maya/`.

## Identity checks

- Python assistant package directory: `maya/`; no `core/` package directory remains.
- Python package imports and agent guidance use `maya` paths.
- Android namespace and application ID: `com.maya.remote`.
- Android Kotlin source path and declarations use `com/maya/remote`.
- Assistant icon asset: `config/maya.ico`.
- Wake phrase implementation and bundled model are named for “Hey Maya” (`assets/wake_words/hey_maya-v1.tflite`).
- Setup guidance and roadmap test commands are aligned with the current package and wake phrase.

## Validation status

- Python unit-test discovery: 41 tests passed in the current Python 3.13.5 environment.
- Python compilation check: pending in this audit checkpoint.
- ZIP integrity: passed before extraction.
- Android Gradle build: not validated in this environment; the prior attempt could not fetch the Gradle distribution because network access was unavailable.
- Physical Android device and live microphone regression: not validated here.

## Remaining limitations

Passing Python tests does not establish that the Android application builds or that microphone and voice-session behavior work on-device. Those checks must be performed in an environment with Gradle distribution access and the target hardware.
