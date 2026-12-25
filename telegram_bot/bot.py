import asyncio
import json
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from maya import gemini
from maya.action_loader import discover_actions
from maya.identity import identity_prompt
from maya.llm_client import call_llm_text
from maya.plugin_loader import discover_plugins

load_dotenv(Path(__file__).resolve().parent / ".env")

TOKEN = os.getenv("BOT_TOKEN", "").strip()
ALLOWED_USER_ID = int(os.getenv("ALLOWED_USER_ID", "0"))
USE_GEMINI_FIRST = os.getenv("TELEGRAM_USE_GEMINI", "1").strip().lower() not in ("0", "false", "no")
FALLBACK_LOCAL = os.getenv("TELEGRAM_FALLBACK_LOCAL", "1").strip().lower() not in ("0", "false", "no")
ENABLE_PC_TOOLS = os.getenv("TELEGRAM_ENABLE_PC_TOOLS", "1").strip().lower() not in ("0", "false", "no")

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)


class _TelegramLogShim:
    """Minimal player-like shim so Maya actions/plugins can log without PyQt6."""

    def __init__(self):
        self.messages: list[str] = []

    def write_log(self, msg: str) -> None:
        self.messages.append(str(msg))


def _load_registries():
    log_fn = lambda m: logging.info("[MayaTool] %s", m)
    try:
        actions = discover_actions(BASE_DIR / "actions", logger=log_fn)
    except Exception as exc:
        logging.warning("[Telegram] Could not load actions: %s", exc)
        actions = None
    core_names = actions.names() if actions is not None else set()
    try:
        plugins = discover_plugins(BASE_DIR / "plugins", core_tool_names=core_names, logger=log_fn)
    except Exception as exc:
        logging.warning("[Telegram] Could not load plugins: %s", exc)
        plugins = None
    return actions, plugins


_ACTIONS, _PLUGINS = _load_registries()


def _all_declarations() -> list[dict]:
    decls: list[dict] = []
    if _ACTIONS is not None:
        decls.extend(_ACTIONS.get_tool_declarations())
    if _PLUGINS is not None:
        decls.extend(_PLUGINS.get_tool_declarations())
    return decls


def _build_tool_catalog() -> str:
    lines: list[str] = []
    for d in _all_declarations():
        name = d.get("name", "")
        desc = (d.get("description") or "").replace("\n", " ").strip()[:180]
        params = d.get("parameters") or {}
        props = params.get("properties") if isinstance(params, dict) else {}
        p_keys = ", ".join(list(props.keys())[:6]) if isinstance(props, dict) else ""
        sig = f"({p_keys})" if p_keys else "()"
        lines.append(f"- {name}{sig}: {desc}")
    return "\n".join(lines)


def _execute_tool(name: str, args: dict | None = None) -> tuple[bool, str]:
    clean_name = (name or "").strip()
    params = args if isinstance(args, dict) else {}
    shim = _TelegramLogShim()
    if _ACTIONS is not None and _ACTIONS.has(clean_name):
        res = _ACTIONS.run(clean_name, params, ctx={"player": shim, "session_memory": None})
        return True, str(res or "(done)")
    if _PLUGINS is not None and _PLUGINS.has(clean_name):
        res = _PLUGINS.run(clean_name, params, player=shim, session_memory=None)
        return True, str(res or "(done)")
    return False, f"Tool '{clean_name}' not found."


def is_authorized(update: Update) -> bool:
    user = update.effective_user
    return user is not None and ALLOWED_USER_ID != 0 and user.id == ALLOWED_USER_ID


def _system_prompt() -> str:
    return (
        identity_prompt()
        + "\n\nYou are replying as MAYA via Telegram with direct access to the user's PC tools "
        "(actions & plugins). Be concise, helpful, and reply in the user's language."
    )


def _ask_chat_only(user_text: str) -> str:
    sys_prompt = _system_prompt()
    if USE_GEMINI_FIRST:
        try:
            prompt = f"{sys_prompt}\n\nUser: {user_text}\nMAYA:"
            reply = gemini.text(prompt, tier=gemini.FAST, timeout_ms=25_000, default="")
            if reply and reply.strip():
                return reply.strip()
        except Exception as exc:
            logging.warning("[Telegram] Gemini chat failed: %s", exc)
    if FALLBACK_LOCAL:
        reply = call_llm_text(user_text, sys_prompt)
        if reply and reply.strip():
            return reply.strip()
    return "Ma jawebtch l-brain (check Gemini key / internet ola Ollama)."


def _route_and_reply(user_text: str) -> tuple[str, str | None]:
    """Return (reply_text, optional_image_path)."""
    if ENABLE_PC_TOOLS and USE_GEMINI_FIRST and _all_declarations():
        catalog = _build_tool_catalog()
        router_prompt = (
            "You are MAYA's Telegram tool router running directly on the user's Windows PC.\n"
            "Decide whether the user's message should invoke ONE of the available PC tools below.\n"
            "If it is just normal conversation/question, respond with: {\"tool\": null, \"args\": {}}\n"
            "If a tool should run, respond ONLY with JSON: {\"tool\": \"<exact_name>\", \"args\": {<params>}}\n\n"
            f"Available tools:\n{catalog}\n\n"
            f"User message: {user_text}\n"
        )
        try:
            decision = gemini.as_json(router_prompt, tier=gemini.FAST, timeout_ms=20_000, default=None)
        except Exception as exc:
            logging.warning("[Telegram] Tool router error: %s", exc)
            decision = None

        if isinstance(decision, dict) and decision.get("tool"):
            tool_name = str(decision.get("tool")).strip()
            tool_args = decision.get("args") if isinstance(decision.get("args"), dict) else {}
            logging.info("[Telegram] Executing PC tool: %s args=%s", tool_name, json.dumps(tool_args))
            ok, raw_result = _execute_tool(tool_name, tool_args)
            if ok:
                # If qr_tool produced a PNG, attach it directly in Telegram
                img_path: str | None = None
                if tool_name == "qr_tool" and ".png" in raw_result:
                    if ": " in raw_result:
                        cand = raw_result.split(": ")[-1].strip()
                        if cand.lower().endswith(".png") and Path(cand).is_file():
                            img_path = cand
                summary_prompt = (
                    f"{_system_prompt()}\n\n"
                    f"The user asked: {user_text}\n"
                    f"You ran PC tool '{tool_name}' and got:\n{raw_result[:3000]}\n\n"
                    "Reply naturally and concisely in the user's language with the exact result."
                )
                try:
                    phrased = gemini.text(summary_prompt, tier=gemini.FAST, timeout_ms=20_000, default="")
                    if phrased and phrased.strip():
                        return phrased.strip(), img_path
                except Exception:
                    pass
                return raw_result, img_path

    return _ask_chat_only(user_text), None


async def _send_text(update: Update, text: str) -> None:
    msg = (text or "Done.").strip()
    for i in range(0, len(msg), 4000):
        await update.message.reply_text(msg[i : i + 4000])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        await update.message.reply_text("Non autorisé.")
        return
    a_n = len(_ACTIONS.names()) if _ACTIONS else 0
    p_n = len(_PLUGINS.list_for_ui()) if _PLUGINS else 0
    await update.message.reply_text(
        f"MAYA mconnectya m3a l-PC (Gemini FAST).\n"
        f"Tools loaded: {a_n} actions + {p_n} plugins.\n"
        f"Sift ay sou2al ola amr, ola dir /tools."
    )


async def mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        await update.message.reply_text("Non autorisé.")
        return
    primary = "Gemini (FAST)" if USE_GEMINI_FIRST else "Local LLM (Ollama/Qwen)"
    fb = "ON (Ollama fallback)" if (USE_GEMINI_FIRST and FALLBACK_LOCAL) else "OFF"
    a_n = len(_ACTIONS.names()) if _ACTIONS else 0
    p_n = len(_PLUGINS.list_for_ui()) if _PLUGINS else 0
    await update.message.reply_text(
        f"Primary: {primary}\n"
        f"Fallback: {fb}\n"
        f"PC Tools: {'ON' if ENABLE_PC_TOOLS else 'OFF'} ({a_n} actions + {p_n} plugins)"
    )


async def tools_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        await update.message.reply_text("Non autorisé.")
        return
    a_list = sorted(_ACTIONS.names()) if _ACTIONS else []
    p_list = sorted(d.get("name", "") for d in (_PLUGINS.get_tool_declarations() if _PLUGINS else []))
    lines = [
        f"Actions ({len(a_list)}): " + (", ".join(a_list) or "none"),
        f"Plugins ({len(p_list)}): " + (", ".join(p_list) or "none"),
        "\nQuick commands: /ram /stopollama /net /disk /scan /qr <text> /mode",
    ]
    await _send_text(update, "\n\n".join(lines))


async def _quick_tool(update: Update, tool_name: str, args: dict | None = None) -> None:
    if not is_authorized(update):
        await update.message.reply_text("Non autorisé.")
        return
    await update.message.chat.send_action(action="typing")
    _ok, res = await asyncio.to_thread(_execute_tool, tool_name, args or {})
    await _send_text(update, res)


async def ram_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _quick_tool(update, "process_manager", {"action": "top"})


async def stopollama_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _quick_tool(update, "process_manager", {"action": "ollama_stop"})


async def net_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _quick_tool(update, "network_check", {})


async def disk_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _quick_tool(update, "disk_cleanup", {"action": "report"})


async def scan_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _quick_tool(update, "security_scan", {"mode": "quick"})


async def qr_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        await update.message.reply_text("Non autorisé.")
        return
    payload = " ".join(context.args).strip() if context.args else ""
    if not payload:
        await update.message.reply_text("Usage: /qr <url or text>")
        return
    await update.message.chat.send_action(action="upload_photo")
    ok, res = await asyncio.to_thread(_execute_tool, "qr_tool", {"content": payload, "open_image": False})
    if ok and ": " in res:
        cand = res.split(": ")[-1].strip()
        if cand.lower().endswith(".png") and Path(cand).is_file():
            with open(cand, "rb") as fp:
                await update.message.reply_photo(photo=fp, caption=f"QR: {payload[:120]}")
            return
    await _send_text(update, res)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        await update.message.reply_text("Non autorisé.")
        return

    text = (update.message.text or "").strip()
    if not text:
        return

    await update.message.chat.send_action(action="typing")

    try:
        reply, img_path = await asyncio.to_thread(_route_and_reply, text)
    except Exception as e:
        reply, img_path = f"Error m3a l-brain: {e}", None

    if img_path and Path(img_path).is_file():
        with open(img_path, "rb") as fp:
            await update.message.reply_photo(photo=fp, caption=reply[:900])
        return
    await _send_text(update, reply)


def main() -> None:
    if not TOKEN:
        raise ValueError("BOT_TOKEN ma kaynch f fichier .env")

    a_n = len(_ACTIONS.names()) if _ACTIONS else 0
    p_n = len(_PLUGINS.list_for_ui()) if _PLUGINS else 0
    print(f"MAYA Telegram bot running (Gemini FAST + {a_n} actions + {p_n} plugins)...")

    app = ApplicationBuilder().token(TOKEN).connect_timeout(30).read_timeout(30).write_timeout(30).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("mode", mode))
    app.add_handler(CommandHandler("tools", tools_cmd))
    app.add_handler(CommandHandler("ram", ram_cmd))
    app.add_handler(CommandHandler("stopollama", stopollama_cmd))
    app.add_handler(CommandHandler("net", net_cmd))
    app.add_handler(CommandHandler("disk", disk_cmd))
    app.add_handler(CommandHandler("scan", scan_cmd))
    app.add_handler(CommandHandler("qr", qr_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.run_polling()


if __name__ == "__main__":
    main()
