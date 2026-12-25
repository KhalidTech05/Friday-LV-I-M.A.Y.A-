"""
translate_text — translate a piece of text into any language, including Darija.

Goes through maya.gemini (never its own client), so it keeps working on the
fallback ladder / local provider when Gemini quota runs out.
"""
from __future__ import annotations

PLUGIN = {
    "name": "translate_text",
    "description": (
        "Translates text into another language and returns only the translation. "
        "Use for 'translate this to French', 'how do you say … in English', 'tarjem "
        "hadchi l darija'. Supports Moroccan Arabic (Darija) in Arabic or Latin "
        "script. If the user says 'translate what I copied', read the clipboard "
        "with clipboard_tool first and pass that text here."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "text": {"type": "STRING", "description": "The text to translate"},
            "target_language": {"type": "STRING", "description": "e.g. French, English, Arabic, Darija, Spanish"},
            "source_language": {"type": "STRING", "description": "Optional; auto-detected if omitted"},
            "script": {"type": "STRING", "description": "Optional for Darija/Arabic: 'arabic' or 'latin' (arabizi)"},
        },
        "required": ["text", "target_language"],
    },
    "tier": "extra",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    text = (parameters.get("text") or "").strip()
    target = (parameters.get("target_language") or "").strip()
    if not text or not target:
        return "Sir, I need the text and the language to translate into."
    source = (parameters.get("source_language") or "").strip()
    script = (parameters.get("script") or "").strip().lower()

    t = target.lower()
    if t in ("darija", "moroccan", "moroccan arabic", "الدارجة", "الدارجة المغربية"):
        target_desc = "Moroccan Arabic (Darija)"
        if script.startswith("lat"):
            target_desc += ", written in Latin letters with numerals (arabizi: 3, 7, 9, 5...)"
        else:
            target_desc += ", written in Arabic script"
    elif script.startswith("lat") and "arab" in t:
        target_desc = f"{target}, written in Latin letters"
    else:
        target_desc = target

    prompt = (
        f"Translate the text between the markers into {target_desc}."
        + (f" The source language is {source}." if source else "")
        + " Keep the meaning, tone and any names. Reply with the translation ONLY — "
          "no quotes, no notes, no explanation.\n"
        f"<<<\n{text[:6000]}\n>>>"
    )
    try:
        from maya import gemini
        out = (gemini.text(prompt, tier=gemini.FAST, timeout_ms=30_000) or "").strip()
        if not out:
            return "Sir, the translation came back empty. Please try again."
        if player:
            try:
                player.write_log(f"MAYA: [{target}] {out}")
            except Exception:
                pass
        return f"Translation into {target}: {out}"
    except Exception as e:
        return f"Sir, translation failed: {e}"
