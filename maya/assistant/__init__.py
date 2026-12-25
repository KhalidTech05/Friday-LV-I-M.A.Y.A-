"""MAYA's universal request orchestration core.

The package is intentionally independent of desktop, Telegram, Qt and vendors.
Interfaces adapt their existing model/tool implementations to this runtime.
"""
from maya.assistant.runtime import AssistantRuntime, AssistantResult

__all__ = ["AssistantRuntime", "AssistantResult"]
