#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════╗
║                LEGEND BOT v4  -  البوت الأسطوري (ملف واحد)           ║
║                      discord.py 2.x  •  app.py                       ║
╠══════════════════════════════════════════════════════════════════════╣
║ الأقسام: إدارة • حماية (AutoMod/AntiRaid/AntiNuke) • لوق • ترحيب •   ║
║ لفلات • تذاكر متطورة • اقتصاد • ألعاب • ترفيه • مقالب (ويب هوك) •   ║
║ أدوات • نصوص • حاسبات • سحوبات • ستار بورد • اقتراحات • ردود •      ║
║ رومات مؤقتة • عد • أعياد ميلاد • ريأكشن رول • موسيقى • مالك          ║
╠══════════════════════════════════════════════════════════════════════╣
║ التشغيل:                                                             ║
║   pip install -U "discord.py[voice]" aiohttp yt-dlp                  ║
║   ضع التوكن في متغير البيئة DISCORD_TOKEN أو في ملف .env بجانب       ║
║   الملف بهذا الشكل:   DISCORD_TOKEN=xxxxx                            ║
║   python app.py                                                      ║
║ مهم: فعّل Server Members Intent + Message Content Intent             ║
╚══════════════════════════════════════════════════════════════════════╝

تحسينات الأمان في هذه النسخة:
  • لا يوجد توكن داخل الكود إطلاقاً (متغير بيئة / .env / إدخال مخفي).
  • قناع تلقائي للتوكنات في السجلات (Log filter).
  • صلاحيات Intents أقل (بدون Presence) + منع منشن everyone/roles افتراضياً.
  • حاسبة آمنة بدون eval، وحدود لكل المدخلات.
  • فحص الرتب (Hierarchy) قبل كل عقوبة + حظر القائمة السوداء + حد معدل للأوامر.
  • كل استعلامات SQL مُعاملة (Parameterized) وملف القاعدة بصلاحيات خاصة.
  • نظام مقالب الويب هوك بضوابط: صلاحيات، تعطيل للأعضاء (optout)، سجل كامل،
    منع المنشن والروابط، ومنع انتحال الإدارة.
"""

import asyncio
import ast
import base64
import collections
import datetime
import getpass
import hashlib
import html
import io
import json
import logging
import math
import operator
import os
import platform
import random
import re
import sqlite3
import string
import sys
import threading
import time
import traceback
import urllib.parse
import unicodedata
import uuid
import zlib
from typing import Any, Callable, Dict, List, Literal, Optional, Tuple, Union

try:
    import aiohttp
    import discord
    from discord import app_commands
    from discord.ext import commands, tasks
except ImportError:  # pragma: no cover
    print("المكتبات غير مثبتة. شغّل الأمر التالي أولاً:")
    print('   pip install -U "discord.py[voice]" aiohttp yt-dlp')
    sys.exit(1)

try:
    import yt_dlp  # اختياري - للموسيقى
except ImportError:  # pragma: no cover
    yt_dlp = None

# ═══════════════════════════════════════════════════════════════════════
#  الإعدادات
# ═══════════════════════════════════════════════════════════════════════


def load_dotenv(path: str = ".env") -> None:
    """قراءة ملف .env بسيط بدون مكتبات خارجية."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), path), encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    except OSError:
        pass


load_dotenv()

DEFAULT_PREFIX = os.getenv("BOT_PREFIX", "!")[:5]
OWNER_IDS: List[int] = [int(x) for x in re.findall(r"\d{15,21}", os.getenv("OWNER_IDS", ""))]
DB_PATH = os.getenv("DB_PATH", "legend_bot.db")
BOT_NAME = "Legend Bot"
EMBED_COLOR = 0x5865F2
OK_COLOR = 0x2ECC71
ERR_COLOR = 0xE74C3C
WARN_COLOR = 0xF1C40F
INFO_COLOR = 0x3498DB
PRANK_COLOR = 0xFF6B9D
CURRENCY = "🪙"
VERSION = "4.0.0"
MAX_TEXT = 1900

TOKEN_RE = re.compile(r"[MNO][A-Za-z\d_-]{23,27}\.[A-Za-z\d_-]{6,7}\.[A-Za-z\d_-]{27,40}")


class TokenMaskFilter(logging.Filter):
    """يخفي أي توكن يظهر بالخطأ في السجلات."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
            if TOKEN_RE.search(msg):
                record.msg = TOKEN_RE.sub("[TOKEN-HIDDEN]", msg)
                record.args = ()
        except Exception:
            pass
        return True


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
for _h in logging.getLogger().handlers:
    _h.addFilter(TokenMaskFilter())
log = logging.getLogger("legend")

COG_CLASSES: list = []


def register(cls):
    """ديكوريتر لتسجيل الكوجات تلقائياً."""
    COG_CLASSES.append(cls)
    return cls


# ----- حد أوامر السلاش في ديسكورد = 100 أمر رئيسي -----
_slash_used = 0
SLASH_LIMIT = 92


def hybrid(name=None, **attrs):
    """hybrid_command يحترم حد 100 أمر سلاش، وما زاد يصبح بريفكس فقط."""
    global _slash_used
    if _slash_used >= SLASH_LIMIT:
        attrs["with_app_command"] = False
    else:
        _slash_used += 1
    return commands.hybrid_command(name=name, **attrs)


def hgroup(name=None, **attrs):
    """hybrid_group يحترم الحد أيضاً."""
    global _slash_used
    if _slash_used >= SLASH_LIMIT:
        attrs["with_app_command"] = False
    else:
        _slash_used += 1
    attrs.setdefault("invoke_without_command", True)
    return commands.hybrid_group(name=name, **attrs)


# ═══════════════════════════════════════════════════════════════════════
#  قاعدة البيانات
# ═══════════════════════════════════════════════════════════════════════
class Database:
    """غلاف آمن حول sqlite3 (استعلامات مُعاملة + قفل + كاش للإعدادات)."""

    SCHEMA = """
    CREATE TABLE IF NOT EXISTS settings(guild_id INTEGER, key TEXT, value TEXT, PRIMARY KEY(guild_id, key));
    CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER, user_id INTEGER, mod_id INTEGER, action TEXT, reason TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS warnings(id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER, user_id INTEGER, mod_id INTEGER, reason TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER, user_id INTEGER, mod_id INTEGER, note TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS economy(guild_id INTEGER, user_id INTEGER, wallet INTEGER DEFAULT 0, bank INTEGER DEFAULT 0, streak INTEGER DEFAULT 0, PRIMARY KEY(guild_id, user_id));
    CREATE TABLE IF NOT EXISTS cooldowns(guild_id INTEGER, user_id INTEGER, name TEXT, until REAL, PRIMARY KEY(guild_id, user_id, name));
    CREATE TABLE IF NOT EXISTS levels(guild_id INTEGER, user_id INTEGER, xp INTEGER DEFAULT 0, level INTEGER DEFAULT 0, messages INTEGER DEFAULT 0, voice_secs INTEGER DEFAULT 0, PRIMARY KEY(guild_id, user_id));
    CREATE TABLE IF NOT EXISTS level_roles(guild_id INTEGER, level INTEGER, role_id INTEGER, PRIMARY KEY(guild_id, level));
    CREATE TABLE IF NOT EXISTS inventory(guild_id INTEGER, user_id INTEGER, item TEXT, qty INTEGER DEFAULT 0, PRIMARY KEY(guild_id, user_id, item));
    CREATE TABLE IF NOT EXISTS shop(guild_id INTEGER, name TEXT, price INTEGER, description TEXT, role_id INTEGER, PRIMARY KEY(guild_id, name));
    CREATE TABLE IF NOT EXISTS tags(guild_id INTEGER, name TEXT, content TEXT, author_id INTEGER, uses INTEGER DEFAULT 0, PRIMARY KEY(guild_id, name));
    CREATE TABLE IF NOT EXISTS reminders(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, channel_id INTEGER, message TEXT, due REAL);
    CREATE TABLE IF NOT EXISTS giveaways(id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER, channel_id INTEGER, message_id INTEGER, prize TEXT, winners INTEGER, end_time REAL, ended INTEGER DEFAULT 0, host_id INTEGER, req_role INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS giveaway_entries(giveaway_id INTEGER, user_id INTEGER, PRIMARY KEY(giveaway_id, user_id));
    CREATE TABLE IF NOT EXISTS tempbans(guild_id INTEGER, user_id INTEGER, until REAL, PRIMARY KEY(guild_id, user_id));
    CREATE TABLE IF NOT EXISTS temproles(guild_id INTEGER, user_id INTEGER, role_id INTEGER, until REAL, PRIMARY KEY(guild_id, user_id, role_id));
    CREATE TABLE IF NOT EXISTS afk(guild_id INTEGER, user_id INTEGER, reason TEXT, since REAL, PRIMARY KEY(guild_id, user_id));
    CREATE TABLE IF NOT EXISTS blacklist(user_id INTEGER PRIMARY KEY, reason TEXT);
    CREATE TABLE IF NOT EXISTS birthdays(guild_id INTEGER, user_id INTEGER, day INTEGER, month INTEGER, PRIMARY KEY(guild_id, user_id));
    CREATE TABLE IF NOT EXISTS starboard(guild_id INTEGER, message_id INTEGER, star_message_id INTEGER, PRIMARY KEY(guild_id, message_id));
    CREATE TABLE IF NOT EXISTS autoresponders(guild_id INTEGER, trigger TEXT, response TEXT, PRIMARY KEY(guild_id, trigger));
    CREATE TABLE IF NOT EXISTS command_stats(name TEXT PRIMARY KEY, uses INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS reaction_roles(guild_id INTEGER, message_id INTEGER, emoji TEXT, role_id INTEGER, PRIMARY KEY(guild_id, message_id, emoji));
    CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER, channel_id INTEGER, user_id INTEGER, category TEXT, subject TEXT, claimed_by INTEGER DEFAULT 0, priority TEXT DEFAULT 'normal', status TEXT DEFAULT 'open', created REAL, closed REAL, rating INTEGER DEFAULT 0, last_activity REAL);
    CREATE TABLE IF NOT EXISTS prank_log(id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER, invoker_id INTEGER, target_id INTEGER, channel_id INTEGER, kind TEXT, content TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS prank_optout(guild_id INTEGER, user_id INTEGER, PRIMARY KEY(guild_id, user_id));
    CREATE TABLE IF NOT EXISTS sticky(guild_id INTEGER, channel_id INTEGER, content TEXT, last_id INTEGER DEFAULT 0, PRIMARY KEY(guild_id, channel_id));
    """

    def __init__(self, path: str):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self._cache: Dict[Tuple[int, str], Any] = {}
        with self.lock:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA foreign_keys=ON")
            self.conn.executescript(self.SCHEMA)
            self._migrate()
            self.conn.commit()
        try:  # صلاحيات خاصة للمالك فقط على ملف القاعدة
            if path != ":memory:":
                os.chmod(path, 0o600)
        except OSError:
            pass

    def _migrate(self):
        """ترقية قواعد البيانات القديمة (من نسخ البوت السابقة)."""
        for table, col, ddl in (
            ("levels", "voice_secs", "INTEGER DEFAULT 0"),
            ("giveaways", "req_role", "INTEGER DEFAULT 0"),
        ):
            cols = [r[1] for r in self.conn.execute(f"PRAGMA table_info({table})").fetchall()]
            if col not in cols:
                self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")

    def execute(self, sql: str, params: tuple = ()):
        with self.lock:
            cur = self.conn.execute(sql, params)
            self.conn.commit()
            return cur

    def one(self, sql: str, params: tuple = ()):
        with self.lock:
            return self.conn.execute(sql, params).fetchone()

    def all(self, sql: str, params: tuple = ()):
        with self.lock:
            return self.conn.execute(sql, params).fetchall()

    # ----- إعدادات السيرفر (key/value بصيغة JSON مع كاش) -----
    def get(self, guild_id: int, key: str, default=None):
        ck = (guild_id, key)
        if ck in self._cache:
            val = self._cache[ck]
            return default if val is _MISSING else val
        row = self.one("SELECT value FROM settings WHERE guild_id=? AND key=?", (guild_id, key))
        if row is None:
            self._cache[ck] = _MISSING
            return default
        try:
            val = json.loads(row["value"])
        except Exception:
            val = _MISSING
        self._cache[ck] = val
        return default if val is _MISSING else val

    def set(self, guild_id: int, key: str, value):
        self.execute(
            "INSERT INTO settings(guild_id,key,value) VALUES(?,?,?) "
            "ON CONFLICT(guild_id,key) DO UPDATE SET value=excluded.value",
            (guild_id, key, json.dumps(value, ensure_ascii=False)),
        )
        self._cache[(guild_id, key)] = value

    def delete(self, guild_id: int, key: str):
        self.execute("DELETE FROM settings WHERE guild_id=? AND key=?", (guild_id, key))
        self._cache[(guild_id, key)] = _MISSING


_MISSING = object()


# ----- دوال الاقتصاد المشتركة -----
def eco_get(db: Database, gid: int, uid: int):
    row = db.one("SELECT * FROM economy WHERE guild_id=? AND user_id=?", (gid, uid))
    if row is None:
        db.execute("INSERT OR IGNORE INTO economy(guild_id,user_id) VALUES(?,?)", (gid, uid))
        row = db.one("SELECT * FROM economy WHERE guild_id=? AND user_id=?", (gid, uid))
    return row


def eco_add(db: Database, gid: int, uid: int, wallet: int = 0, bank: int = 0):
    eco_get(db, gid, uid)
    db.execute(
        "UPDATE economy SET wallet=MAX(0,wallet+?), bank=MAX(0,bank+?) WHERE guild_id=? AND user_id=?",
        (wallet, bank, gid, uid),
    )


def cd_remaining(db: Database, gid: int, uid: int, name: str) -> float:
    row = db.one("SELECT until FROM cooldowns WHERE guild_id=? AND user_id=? AND name=?", (gid, uid, name))
    if not row:
        return 0.0
    return max(0.0, row["until"] - time.time())


def cd_set(db: Database, gid: int, uid: int, name: str, seconds: float):
    db.execute(
        "INSERT INTO cooldowns(guild_id,user_id,name,until) VALUES(?,?,?,?) "
        "ON CONFLICT(guild_id,user_id,name) DO UPDATE SET until=excluded.until",
        (gid, uid, name, time.time() + seconds),
    )


def add_case(db: Database, gid: int, uid: int, mod_id: int, action: str, reason: str) -> int:
    cur = db.execute(
        "INSERT INTO cases(guild_id,user_id,mod_id,action,reason,created) VALUES(?,?,?,?,?,?)",
        (gid, uid, mod_id, action, reason[:500], time.time()),
    )
    return cur.lastrowid


# ═══════════════════════════════════════════════════════════════════════
#  أدوات مساعدة عامة
# ═══════════════════════════════════════════════════════════════════════
def now_utc() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def make_embed(title: Optional[str] = None, description: Optional[str] = None,
               color: int = EMBED_COLOR, **kw) -> discord.Embed:
    return discord.Embed(title=title, description=description, color=color, **kw)


def ok_embed(text: str) -> discord.Embed:
    return discord.Embed(description=f"✅ {text}", color=OK_COLOR)


def err_embed(text: str) -> discord.Embed:
    return discord.Embed(description=f"❌ {text}", color=ERR_COLOR)


def warn_embed(text: str) -> discord.Embed:
    return discord.Embed(description=f"⚠️ {text}", color=WARN_COLOR)


def info_embed(text: str, title: Optional[str] = None) -> discord.Embed:
    return discord.Embed(title=title, description=text, color=INFO_COLOR)


async def reply_ok(ctx, text: str, **kw):
    return await ctx.send(embed=ok_embed(text), **kw)


async def reply_err(ctx, text: str, **kw):
    return await ctx.send(embed=err_embed(text), **kw)


def truncate(text: Any, limit: int = 1000) -> str:
    text = str(text)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def chunk_list(items: list, size: int) -> list:
    return [items[i:i + size] for i in range(0, len(items), size)]


_DUR_RE = re.compile(r"(\d+)\s*([a-zA-Zثدسيأ]+)")
_DUR_UNITS = {
    "s": 1, "sec": 1, "secs": 1, "second": 1, "seconds": 1, "ث": 1,
    "m": 60, "min": 60, "mins": 60, "minute": 60, "minutes": 60, "د": 60,
    "h": 3600, "hr": 3600, "hour": 3600, "hours": 3600, "س": 3600,
    "d": 86400, "day": 86400, "days": 86400, "ي": 86400,
    "w": 604800, "week": 604800, "weeks": 604800, "أ": 604800,
}


def parse_duration(text: Optional[str]) -> Optional[int]:
    """يحوّل نص مثل 1h30m أو 2d أو 10د إلى ثواني. الرقم وحده = دقائق."""
    if text is None:
        return None
    text = text.strip().lower()
    if text.isdigit():
        return int(text) * 60
    matches = _DUR_RE.findall(text)
    if not matches:
        return None
    total = 0
    for n, u in matches:
        if u not in _DUR_UNITS:
            return None
        total += int(n) * _DUR_UNITS[u]
    return total or None


def fmt_duration(seconds: float) -> str:
    seconds = int(seconds)
    if seconds <= 0:
        return "0 ثانية"
    parts = []
    for name, size in (("يوم", 86400), ("ساعة", 3600), ("دقيقة", 60), ("ثانية", 1)):
        if seconds >= size:
            n, seconds = divmod(seconds, size)
            parts.append(f"{n} {name}")
    return " و ".join(parts[:3])


def progress_bar(value: float, total: float, length: int = 12) -> str:
    ratio = 0 if total <= 0 else max(0.0, min(1.0, value / total))
    filled = int(round(ratio * length))
    return "▰" * filled + "▱" * (length - filled)


def fmt_num(n: int) -> str:
    return f"{n:,}"


def dt_fmt(dt: datetime.datetime, style: str = "R") -> str:
    return discord.utils.format_dt(dt, style)


def ts_fmt(timestamp: float, style: str = "R") -> str:
    return f"<t:{int(timestamp)}:{style}>"


def hierarchy_error(ctx, target) -> Optional[str]:
    """يتحقق من الرتب قبل تنفيذ عقوبة. يرجع نص الخطأ أو None."""
    if target.id == ctx.author.id:
        return "لا يمكنك تنفيذ هذا الأمر على نفسك."
    if target.id == ctx.bot.user.id:
        return "لا يمكنك تنفيذ هذا الأمر عليّ 😅"
    if target.id == ctx.guild.owner_id:
        return "لا يمكن تنفيذ هذا الأمر على مالك السيرفر."
    if isinstance(target, discord.Member):
        if ctx.author.id != ctx.guild.owner_id and target.top_role >= ctx.author.top_role:
            return "رتبة هذا العضو أعلى منك أو تساويك."
        if target.top_role >= ctx.guild.me.top_role:
            return "رتبة هذا العضو أعلى مني أو تساويني، ارفع رتبتي أولاً."
    return None


async def send_log(bot, guild: Optional[discord.Guild], key: str, emb: discord.Embed):
    """يرسل إيمبد إلى روم اللوق المحدد (logs / modlog ...)."""
    if guild is None:
        return
    cid = bot.db.get(guild.id, key) or (bot.db.get(guild.id, "logs") if key != "logs" else None)
    if not cid:
        return
    ch = guild.get_channel(cid)
    if ch is None:
        return
    try:
        await ch.send(embed=emb)
    except discord.HTTPException:
        pass


async def try_dm(user: Union[discord.User, discord.Member], **kw) -> bool:
    try:
        await user.send(**kw)
        return True
    except (discord.Forbidden, discord.HTTPException):
        return False


def fill_placeholders(text: str, member: discord.Member) -> str:
    g = member.guild
    return (
        text.replace("{user}", member.mention)
        .replace("{name}", member.display_name)
        .replace("{tag}", str(member))
        .replace("{server}", g.name)
        .replace("{count}", str(g.member_count))
        .replace("{id}", str(member.id))
        .replace("{date}", discord.utils.format_dt(now_utc(), "D"))
    )


def is_staff(member: discord.Member) -> bool:
    p = member.guild_permissions
    return p.administrator or p.manage_guild or p.manage_messages or p.moderate_members


def clean_text(text: str, limit: int = MAX_TEXT) -> str:
    """ينظّف النص من المنشن الجماعي والتوكنات."""
    text = TOKEN_RE.sub("[hidden]", text)
    text = text.replace("@everyone", "@\u200beveryone").replace("@here", "@\u200bhere")
    return text[:limit]


# ----- حاسبة آمنة (بدون eval) -----
_MATH_FUNCS = {
    "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan, "log": math.log,
    "log10": math.log10, "log2": math.log2, "abs": abs, "round": round, "floor": math.floor,
    "ceil": math.ceil, "factorial": math.factorial, "exp": math.exp, "radians": math.radians,
    "degrees": math.degrees, "asin": math.asin, "acos": math.acos, "atan": math.atan,
}
_MATH_CONSTS = {"pi": math.pi, "e": math.e, "tau": math.tau}


def _safe_pow(a, b):
    if abs(b) > 1000 or abs(a) > 1e9:
        raise ValueError("الأس كبير جداً")
    return a ** b


_BIN_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: _safe_pow,
}
_UN_OPS = {ast.USub: operator.neg, ast.UAdd: operator.pos}


def safe_eval(expr: str) -> float:
    """تقييم تعبير رياضي بأمان (AST مع قائمة بيضاء)."""
    expr = expr.replace("^", "**").replace("×", "*").replace("÷", "/").replace(",", "")
    if len(expr) > 200:
        raise ValueError("التعبير طويل جداً")
    tree = ast.parse(expr.strip(), mode="eval")

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
            return _BIN_OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UN_OPS:
            return _UN_OPS[type(node.op)](ev(node.operand))
        if isinstance(node, ast.Name) and node.id in _MATH_CONSTS:
            return _MATH_CONSTS[node.id]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _MATH_FUNCS:
            args = [ev(a) for a in node.args]
            if node.func.id == "factorial" and (not args or args[0] > 500):
                raise ValueError("العدد كبير")
            return _MATH_FUNCS[node.func.id](*args)
        raise ValueError("تعبير غير مسموح")

    return ev(tree)


# ═══════════════════════════════════════════════════════════════════════
#  واجهات مشتركة (Views)
# ═══════════════════════════════════════════════════════════════════════
class Paginator(discord.ui.View):
    def __init__(self, pages: List[discord.Embed], author_id: int, timeout: float = 120):
        super().__init__(timeout=timeout)
        self.pages = pages
        self.author_id = author_id
        self.index = 0
        self.message: Optional[discord.Message] = None
        self._sync()

    def _sync(self):
        self.prev_btn.disabled = self.index <= 0
        self.next_btn.disabled = self.index >= len(self.pages) - 1

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("هذه الأزرار ليست لك.", ephemeral=True)
            return False
        return True

    @discord.ui.button(emoji="◀️", style=discord.ButtonStyle.secondary)
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.index -= 1
        self._sync()
        await interaction.response.edit_message(embed=self.pages[self.index], view=self)

    @discord.ui.button(emoji="⏹️", style=discord.ButtonStyle.danger)
    async def stop_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        for c in self.children:
            c.disabled = True
        await interaction.response.edit_message(view=self)
        self.stop()

    @discord.ui.button(emoji="▶️", style=discord.ButtonStyle.secondary)
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.index += 1
        self._sync()
        await interaction.response.edit_message(embed=self.pages[self.index], view=self)

    async def on_timeout(self):
        for c in self.children:
            c.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


async def paginate(ctx, pages: List[discord.Embed]):
    if not pages:
        return await ctx.send(embed=warn_embed("لا توجد نتائج لعرضها."))
    total = len(pages)
    for i, p in enumerate(pages, 1):
        p.set_footer(text=f"صفحة {i}/{total}")
    if total == 1:
        return await ctx.send(embed=pages[0])
    view = Paginator(pages, ctx.author.id)
    view.message = await ctx.send(embed=pages[0], view=view)


def build_pages(title: str, lines: List[str], per_page: int = 10, color: int = EMBED_COLOR) -> List[discord.Embed]:
    return [make_embed(title, "\n".join(g)[:4000], color) for g in chunk_list(lines, per_page)]


class ConfirmView(discord.ui.View):
    def __init__(self, author_id: int, timeout: float = 30):
        super().__init__(timeout=timeout)
        self.author_id = author_id
        self.value: Optional[bool] = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("هذا الاختيار ليس لك.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="تأكيد", style=discord.ButtonStyle.success, emoji="✅")
    async def yes(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.value = True
        await interaction.response.defer()
        self.stop()

    @discord.ui.button(label="إلغاء", style=discord.ButtonStyle.danger, emoji="✖️")
    async def no(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.value = False
        await interaction.response.defer()
        self.stop()


async def confirm(ctx, text: str) -> bool:
    view = ConfirmView(ctx.author.id)
    msg = await ctx.send(embed=warn_embed(text), view=view)
    await view.wait()
    try:
        await msg.delete()
    except discord.HTTPException:
        pass
    return bool(view.value)


class ComponentButton(discord.ui.Button):
    """زر بلا منطق داخلي — المعالجة في on_interaction عبر custom_id
    وبهذا تبقى الأزرار تعمل بعد إعادة تشغيل البوت (Persistent)."""

    async def callback(self, interaction: discord.Interaction):
        return


class ComponentSelect(discord.ui.Select):
    async def callback(self, interaction: discord.Interaction):
        return


def component_view(*items) -> discord.ui.View:
    v = discord.ui.View(timeout=None)
    for b in items:
        v.add_item(b)
    return v


async def http_json(bot, url: str, **kw) -> Optional[Any]:
    """جلب JSON من رابط ثابت (لا نقبل روابط من المستخدمين = حماية SSRF)."""
    try:
        async with bot.session.get(url, timeout=aiohttp.ClientTimeout(total=10), **kw) as r:
            if r.status != 200:
                return None
            return await r.json(content_type=None)
    except Exception as exc:
        log.debug("http_json failed %s: %s", url, exc)
        return None


# ═══════════════════════════════════════════════════════════════════════
#  كلاس البوت
# ═══════════════════════════════════════════════════════════════════════
def _get_prefix(bot: "LegendBot", message: discord.Message):
    prefix = DEFAULT_PREFIX
    if message.guild is not None:
        prefix = bot.db.get(message.guild.id, "prefix", DEFAULT_PREFIX)
    return commands.when_mentioned_or(prefix)(bot, message)


class RateLimited(commands.CheckFailure):
    """يُرفع عند تجاوز حد الأوامر السريعة."""


class LegendBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()      # بدون Presence (أمان + أداء)
        intents.members = True
        intents.message_content = True
        super().__init__(
            command_prefix=_get_prefix,
            intents=intents,
            help_command=None,
            case_insensitive=True,
            owner_ids=set(OWNER_IDS) if OWNER_IDS else None,
            allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=True, replied_user=False),
            max_messages=2000,
            chunk_guilds_at_startup=False,
        )
        self.db = Database(DB_PATH)
        self.started = time.time()
        self.session: Optional[aiohttp.ClientSession] = None
        self.snipes: Dict[int, dict] = {}
        self.edit_snipes: Dict[int, dict] = {}
        self.blacklist: set = {r["user_id"] for r in self.db.all("SELECT user_id FROM blacklist")}
        self._rate: Dict[int, collections.deque] = {}
        self._rate_warned: Dict[int, float] = {}
        self.add_check(self._global_check)

    # ----- فحص عام: قائمة سوداء + حد معدل -----
    async def _global_check(self, ctx: commands.Context) -> bool:
        if ctx.author.bot:
            return False
        if await self.is_owner(ctx.author):
            return True
        if ctx.author.id in self.blacklist:
            return False
        now = time.time()
        dq = self._rate.setdefault(ctx.author.id, collections.deque(maxlen=10))
        while dq and now - dq[0] > 8:
            dq.popleft()
        if len(dq) >= 7:
            raise RateLimited()
        dq.append(now)
        return True

    async def setup_hook(self):
        self.session = aiohttp.ClientSession(headers={"User-Agent": f"LegendBot/{VERSION}"})
        for cls in COG_CLASSES:
            await self.add_cog(cls(self))
        self.tree.on_error = self.on_app_error
        if self.db.get(0, "synced_version") != VERSION:
            try:
                synced = await self.tree.sync()
                self.db.set(0, "synced_version", VERSION)
                log.info("تمت مزامنة %d أمر سلاش", len(synced))
            except Exception as exc:
                log.warning("فشلت مزامنة السلاش (استخدم أمر sync لاحقاً): %s", exc)

    async def close(self):
        if self.session:
            await self.session.close()
        await super().close()

    async def on_ready(self):
        total = len(set(c.qualified_name for c in self.walk_commands()))
        log.info("✅ %s جاهز | %s | %d سيرفر | %d أمر", BOT_NAME, self.user, len(self.guilds), total)
        await self.change_presence(activity=discord.Activity(
            type=discord.ActivityType.watching, name=f"{DEFAULT_PREFIX}help • {len(self.guilds)} سيرفر"))

    async def on_command_completion(self, ctx: commands.Context):
        try:
            self.db.execute(
                "INSERT INTO command_stats(name,uses) VALUES(?,1) ON CONFLICT(name) DO UPDATE SET uses=uses+1",
                (ctx.command.qualified_name,))
        except Exception:
            pass

    # ----- معالجة الأخطاء بدون كشف تفاصيل داخلية -----
    async def on_command_error(self, ctx: commands.Context, error: Exception):
        if getattr(ctx.command, "on_error", None):
            return
        seen = 0
        while isinstance(error, (commands.CommandInvokeError, commands.HybridCommandError,
                                 app_commands.CommandInvokeError)) and seen < 5:
            error = error.original
            seen += 1
        eph = {"ephemeral": True} if ctx.interaction else {}

        async def say(text, delay=15):
            try:
                await ctx.send(embed=err_embed(text), delete_after=delay, **eph)
            except discord.HTTPException:
                pass

        if isinstance(error, (commands.CommandNotFound, commands.NotOwner)):
            return
        if isinstance(error, RateLimited):
            last = self._rate_warned.get(ctx.author.id, 0)
            if time.time() - last > 8:
                self._rate_warned[ctx.author.id] = time.time()
                await say("⏳ أنت ترسل الأوامر بسرعة، تمهّل قليلاً.", 6)
            return
        if isinstance(error, commands.CheckFailure) and not isinstance(
                error, (commands.MissingPermissions, commands.BotMissingPermissions, commands.NoPrivateMessage,
                        commands.MissingRole, commands.MissingAnyRole)):
            if str(error):
                await say(str(error))
            return
        if isinstance(error, commands.MissingPermissions):
            perms = "، ".join(p.replace("_", " ") for p in error.missing_permissions)
            return await say(f"ليس لديك الصلاحيات: **{perms}**")
        if isinstance(error, commands.BotMissingPermissions):
            perms = "، ".join(p.replace("_", " ") for p in error.missing_permissions)
            return await say(f"أحتاج هذه الصلاحيات: **{perms}**")
        if isinstance(error, commands.NoPrivateMessage):
            return await say("هذا الأمر يعمل داخل السيرفرات فقط.")
        if isinstance(error, (commands.MissingRole, commands.MissingAnyRole)):
            return await say("تحتاج رتبة معينة لاستخدام هذا الأمر.")
        if isinstance(error, commands.CommandOnCooldown):
            return await say(f"⏳ انتظر **{fmt_duration(error.retry_after)}** قبل إعادة الاستخدام.", 8)
        if isinstance(error, commands.MissingRequiredArgument):
            usage = f"{ctx.clean_prefix}{ctx.command.qualified_name} {ctx.command.signature}"
            return await say(f"ينقصك معامل: `{error.param.name}`\nالاستخدام: `{usage}`")
        if isinstance(error, (commands.BadArgument, commands.BadUnionArgument, commands.BadLiteralArgument,
                              commands.TooManyArguments, commands.UserInputError)):
            usage = f"{ctx.clean_prefix}{ctx.command.qualified_name} {ctx.command.signature}"
            return await say(f"مدخل غير صحيح. الاستخدام: `{usage}`")
        if isinstance(error, discord.Forbidden):
            return await say("ليست لدي صلاحية لتنفيذ ذلك (تحقق من رتبتي وصلاحياتي).")
        if isinstance(error, discord.HTTPException):
            return await say("رفض ديسكورد الطلب. تأكد من صحة المدخلات.")
        eid = uuid.uuid4().hex[:8]
        log.error("خطأ [%s] في الأمر %s:\n%s", eid, getattr(ctx.command, "qualified_name", "?"),
                  "".join(traceback.format_exception(type(error), error, error.__traceback__)))
        await say(f"حدث خطأ غير متوقع. رقم الخطأ: `{eid}`")

    async def on_app_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        log.warning("app command error: %r", error)
        msg = "حدث خطأ أثناء تنفيذ الأمر."
        if isinstance(error, app_commands.MissingPermissions):
            msg = "ليست لديك الصلاحيات الكافية."
        try:
            if interaction.response.is_done():
                await interaction.followup.send(embed=err_embed(msg), ephemeral=True)
            else:
                await interaction.response.send_message(embed=err_embed(msg), ephemeral=True)
        except discord.HTTPException:
            pass


# ═══════════════════════════════════════════════════════════════════════
#  نظام المساعدة (Help)
# ═══════════════════════════════════════════════════════════════════════
CATEGORY_LABELS = {
    "Moderation": ("🛡️", "الإدارة"),
    "ServerTools": ("🏗️", "إدارة السيرفر"),
    "AutoMod": ("🤖", "الحماية التلقائية"),
    "AntiRaid": ("🚨", "مكافحة الرايد"),
    "AntiNuke": ("☢️", "مكافحة التخريب"),
    "Logging": ("📜", "السجلات"),
    "Welcome": ("👋", "الترحيب والتحقق"),
    "Levels": ("📊", "المستويات واللفلات"),
    "Tickets": ("🎫", "التذاكر"),
    "Economy": ("💰", "الاقتصاد"),
    "Games": ("🎮", "الألعاب"),
    "Fun": ("🎉", "الترفيه"),
    "Actions": ("💞", "التفاعلات (GIF)"),
    "TextTools": ("🔤", "أدوات النصوص"),
    "Ratings": ("📈", "القياسات"),
    "Pranks": ("🤡", "المقالب"),
    "Utility": ("🧰", "الأدوات"),
    "Info": ("🔎", "المعلومات"),
    "Converters": ("🧮", "حاسبات وتحويلات"),
    "Tags": ("🏷️", "التاقات والردود"),
    "Giveaways": ("🎁", "السحوبات"),
    "Community": ("🌐", "المجتمع"),
    "Music": ("🎵", "الموسيقى"),
    "Owner": ("👑", "المالك"),
}


def _cmd_lines(cog, prefix: str) -> List[str]:
    lines = []
    for c in sorted(cog.get_commands(), key=lambda x: x.name):
        if c.hidden:
            continue
        desc = (c.description or c.help or "").split("\n")[0]
        lines.append(f"`{prefix}{c.name}` — {truncate(desc, 60)}")
        if isinstance(c, commands.Group):
            for sc in sorted(c.commands, key=lambda x: x.name):
                d2 = (sc.description or sc.help or "").split("\n")[0]
                lines.append(f"   └ `{c.name} {sc.name}` — {truncate(d2, 50)}")
    return lines


def build_category_pages(bot, cog_name: str, prefix: str) -> List[discord.Embed]:
    emoji, label = CATEGORY_LABELS.get(cog_name, ("📁", cog_name))
    cog = bot.get_cog(cog_name)
    lines = _cmd_lines(cog, prefix) if cog else []
    pages = []
    for grp in chunk_list(lines or ["لا توجد أوامر."], 18):
        pages.append(make_embed(f"{emoji} {label}", "\n".join(grp)[:4000], EMBED_COLOR))
    return pages


class HelpSelect(discord.ui.Select):
    def __init__(self, bot, author_id, prefix):
        self.bot, self.author_id, self.prefix = bot, author_id, prefix
        options = []
        for name, (emoji, label) in CATEGORY_LABELS.items():
            cog = bot.get_cog(name)
            if cog and name != "Owner":
                n = len(list(cog.walk_commands()))
                options.append(discord.SelectOption(label=label, value=name, emoji=emoji, description=f"{n} أمر"))
        super().__init__(placeholder="اختر قسماً لعرض أوامره...", options=options[:25])

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.author_id:
            return await interaction.response.send_message("اكتب أمر المساعدة بنفسك.", ephemeral=True)
        pages = build_category_pages(self.bot, self.values[0], self.prefix)
        for i, p in enumerate(pages, 1):
            p.set_footer(text=f"صفحة {i}/{len(pages)} • {self.prefix}help <أمر> للتفاصيل")
        await interaction.response.edit_message(embed=pages[0], view=self.view)


class HelpView(discord.ui.View):
    def __init__(self, bot, author_id, prefix):
        super().__init__(timeout=180)
        self.add_item(HelpSelect(bot, author_id, prefix))


@register
class Help(commands.Cog):
    """قائمة المساعدة"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    @hybrid(name="help", aliases=["h", "مساعدة", "اوامر"], description="عرض قائمة الأوامر")
    async def help(self, ctx, *, command: Optional[str] = None):
        """عرض قائمة الأوامر أو تفاصيل أمر معين"""
        prefix = ctx.clean_prefix
        if command:
            cmd = self.bot.get_command(command.lower().strip())
            if not cmd or cmd.hidden:
                return await reply_err(ctx, "لم أجد هذا الأمر. جرّب `search` للبحث.")
            e = make_embed(f"📖 {prefix}{cmd.qualified_name}", cmd.description or cmd.help or "بدون وصف", EMBED_COLOR)
            e.add_field(name="الاستخدام", value=f"`{prefix}{cmd.qualified_name} {cmd.signature}`", inline=False)
            if cmd.aliases:
                e.add_field(name="الأسماء البديلة", value=" ".join(f"`{a}`" for a in cmd.aliases), inline=False)
            if isinstance(cmd, commands.Group):
                e.add_field(name="الأوامر الفرعية", value=" ".join(f"`{c.name}`" for c in cmd.commands)[:1000], inline=False)
            return await ctx.send(embed=e)
        total = len(set(c.qualified_name for c in self.bot.walk_commands()))
        e = make_embed(f"✨ {BOT_NAME} — مركز المساعدة", color=EMBED_COLOR)
        e.description = (
            f"أهلاً {ctx.author.mention}! أنا بوت متكامل يضم **{total}+ أمر** في **{len(CATEGORY_LABELS) - 1} قسم**.\n"
            f"البريفكس: `{prefix}` • يدعم أيضاً أوامر السلاش `/`\n"
            f"`{prefix}search كلمة` للبحث • `{prefix}allcommands` لكل الأوامر\n\n"
            "اختر قسماً من القائمة بالأسفل 👇"
        )
        for name, (emoji, label) in CATEGORY_LABELS.items():
            cog = self.bot.get_cog(name)
            if cog and name != "Owner":
                e.add_field(name=f"{emoji} {label}", value=f"`{len(list(cog.walk_commands()))}` أمر")
        e.set_thumbnail(url=self.bot.user.display_avatar.url)
        e.set_footer(text=f"{prefix}help <أمر> لتفاصيل أمر معين")
        await ctx.send(embed=e, view=HelpView(self.bot, ctx.author.id, prefix))

    @commands.command(name="search", aliases=["بحث"])
    async def search(self, ctx, *, term: str):
        """البحث عن أمر بالاسم أو الوصف"""
        term = term.lower()[:40]
        found = []
        for c in self.bot.walk_commands():
            if c.hidden or c.cog_name == "Owner":
                continue
            hay = f"{c.qualified_name} {' '.join(c.aliases)} {c.description or c.help or ''}".lower()
            if term in hay:
                found.append(f"`{ctx.clean_prefix}{c.qualified_name}` — {truncate((c.description or c.help or '').split(chr(10))[0], 60)}")
        await paginate(ctx, build_pages(f"🔎 نتائج «{term}» ({len(found)})", sorted(found) or ["لا نتائج."], 15))

    @commands.command(name="allcommands", aliases=["كل_الاوامر"])
    async def allcommands(self, ctx):
        """عرض أسماء جميع الأوامر حسب القسم"""
        pages = []
        for name, (emoji, label) in CATEGORY_LABELS.items():
            cog = self.bot.get_cog(name)
            if not cog or name == "Owner":
                continue
            names = sorted(c.qualified_name for c in cog.walk_commands())
            for grp in chunk_list(names, 80):
                pages.append(make_embed(f"{emoji} {label} ({len(names)})", " ".join(f"`{n}`" for n in grp)[:4000]))
        await paginate(ctx, pages)

    @commands.Cog.listener()
    async def on_message(self, m: discord.Message):
        if m.author.bot or not self.bot.user:
            return
        if m.content.strip() in (f"<@{self.bot.user.id}>", f"<@!{self.bot.user.id}>"):
            p = self.bot.db.get(m.guild.id, "prefix", DEFAULT_PREFIX) if m.guild else DEFAULT_PREFIX
            await m.channel.send(embed=info_embed(f"أهلاً {m.author.mention}! البريفكس: `{p}`\nاكتب `{p}help` لعرض كل الأوامر."))

    @commands.Cog.listener()
    async def on_guild_join(self, guild: discord.Guild):
        ch = guild.system_channel or next((c for c in guild.text_channels if c.permissions_for(guild.me).send_messages), None)
        if ch:
            e = make_embed("شكراً لإضافتي! 💙", f"أنا **{BOT_NAME}** — اكتب `{DEFAULT_PREFIX}help` للبدء.\nأوامر السلاش `/` مفعلة أيضاً.", EMBED_COLOR)
            try:
                await ch.send(embed=e)
            except discord.HTTPException:
                pass


# ═══════════════════════════════════════════════════════════════════════
#  أوامر مالك البوت (Owner)
# ═══════════════════════════════════════════════════════════════════════
@register
class Owner(commands.Cog):
    """أوامر خاصة بمالك البوت"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    async def cog_check(self, ctx):
        if not await self.bot.is_owner(ctx.author):
            raise commands.NotOwner()
        return True

    @commands.command(name="servers", help="قائمة السيرفرات")
    async def servers(self, ctx):
        lines = [f"**{discord.utils.escape_markdown(g.name)}** (`{g.id}`) — {g.member_count} عضو"
                 for g in sorted(self.bot.guilds, key=lambda g: -(g.member_count or 0))]
        await paginate(ctx, build_pages(f"🌍 السيرفرات ({len(lines)})", lines, 10))

    @commands.command(name="leaveguild", help="مغادرة سيرفر بالآيدي")
    async def leaveguild(self, ctx, guild_id: int):
        g = self.bot.get_guild(guild_id)
        if not g:
            return await reply_err(ctx, "لم أجد السيرفر.")
        await g.leave()
        await reply_ok(ctx, f"غادرت **{discord.utils.escape_markdown(g.name)}**")

    @commands.command(name="blacklist", help="blacklist add/remove/list [آيدي] [سبب]")
    async def blacklist(self, ctx, action: Literal["add", "remove", "list"], user_id: Optional[int] = None, *, reason: str = "بدون سبب"):
        if action == "list":
            rows = self.bot.db.all("SELECT * FROM blacklist")
            lines = [f"`{r['user_id']}` — {r['reason']}" for r in rows] or ["القائمة فارغة."]
            return await paginate(ctx, build_pages("⛔ القائمة السوداء", lines))
        if user_id is None:
            return await reply_err(ctx, "حدد آيدي المستخدم.")
        if user_id in (ctx.author.id, self.bot.user.id):
            return await reply_err(ctx, "لا يمكن.")
        if action == "add":
            self.bot.db.execute("INSERT OR REPLACE INTO blacklist(user_id,reason) VALUES(?,?)", (user_id, reason[:200]))
            self.bot.blacklist.add(user_id)
            await reply_ok(ctx, f"تمت إضافة `{user_id}` للقائمة السوداء.")
        else:
            self.bot.db.execute("DELETE FROM blacklist WHERE user_id=?", (user_id,))
            self.bot.blacklist.discard(user_id)
            await reply_ok(ctx, f"تمت إزالة `{user_id}` من القائمة السوداء.")

    @commands.command(name="setstatus", help="setstatus online/idle/dnd/invisible")
    async def setstatus(self, ctx, status: Literal["online", "idle", "dnd", "invisible"]):
        await self.bot.change_presence(status=getattr(discord.Status, status), activity=self.bot.activity)
        await reply_ok(ctx, f"الحالة: **{status}**")

    @commands.command(name="setactivity", help="setactivity playing/watching/listening/competing <نص>")
    async def setactivity(self, ctx, kind: Literal["playing", "watching", "listening", "competing"], *, text: str):
        types = {"playing": discord.ActivityType.playing, "watching": discord.ActivityType.watching,
                 "listening": discord.ActivityType.listening, "competing": discord.ActivityType.competing}
        await self.bot.change_presence(activity=discord.Activity(type=types[kind], name=text[:100]))
        await reply_ok(ctx, "تم تحديث النشاط.")

    @commands.command(name="sync", help="مزامنة أوامر السلاش")
    async def sync(self, ctx):
        synced = await self.bot.tree.sync()
        await reply_ok(ctx, f"تمت مزامنة **{len(synced)}** أمر.")

    @commands.command(name="dbbackup", help="إرسال نسخة من قاعدة البيانات في الخاص")
    async def dbbackup(self, ctx):
        try:
            await ctx.author.send(file=discord.File(DB_PATH))
            await reply_ok(ctx, "أرسلت النسخة في الخاص.")
        except discord.HTTPException:
            await reply_err(ctx, "تعذر الإرسال (الخاص مغلق أو الملف كبير).")

    @commands.command(name="announce", help="إرسال إعلان لمالكي كل السيرفرات")
    async def announce(self, ctx, *, text: str):
        if not await confirm(ctx, f"سيتم إرسال الإعلان لمالكي **{len(self.bot.guilds)}** سيرفر. متأكد؟"):
            return
        sent = 0
        for g in self.bot.guilds:
            if g.owner and await try_dm(g.owner, embed=info_embed(clean_text(text), f"📢 إعلان من {BOT_NAME}")):
                sent += 1
            await asyncio.sleep(1)
        await reply_ok(ctx, f"تم الإرسال لـ **{sent}** مالك.")

    @commands.command(name="cmdstats", help="أكثر الأوامر استخداماً")
    async def cmdstats(self, ctx):
        rows = self.bot.db.all("SELECT * FROM command_stats ORDER BY uses DESC LIMIT 25")
        lines = [f"`{i}.` **{r['name']}** — {fmt_num(r['uses'])}" for i, r in enumerate(rows, 1)]
        await ctx.send(embed=make_embed("📈 إحصائيات الأوامر", "\n".join(lines) or "لا بيانات."))

    @commands.command(name="shutdown", aliases=["اطفاء"], help="إيقاف البوت")
    async def shutdown(self, ctx):
        await reply_ok(ctx, "جاري الإيقاف... 👋")
        await self.bot.close()

    @commands.command(name="restart", help="إعادة تشغيل البوت")
    async def restart(self, ctx):
        await reply_ok(ctx, "جاري إعادة التشغيل... 🔄")
        await self.bot.close()
        os.execv(sys.executable, [sys.executable] + sys.argv)


# ═══════════════════════════════════════════════════════════════════════
#  الإدارة (Moderation)
# ═══════════════════════════════════════════════════════════════════════
DEFAULT_WARN_ACTIONS = {"3": "mute", "5": "kick", "7": "ban"}


@register
class Moderation(commands.Cog):
    """أوامر الإدارة والعقوبات"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    # ----- أدوات داخلية -----
    async def done(self, ctx, action: str, target, reason: str, color: int = WARN_COLOR, extra: str = "") -> int:
        cid = add_case(self.bot.db, ctx.guild.id, target.id, ctx.author.id, action, reason)
        e = make_embed(f"✅ {action} • حالة #{cid}", color=color)
        e.add_field(name="العضو", value=f"{discord.utils.escape_markdown(str(target))}\n`{target.id}`")
        e.add_field(name="المشرف", value=ctx.author.mention)
        e.add_field(name="السبب", value=truncate(reason, 500), inline=False)
        if extra:
            e.add_field(name="تفاصيل", value=extra, inline=False)
        await ctx.send(embed=e)
        le = e.copy()
        le.timestamp = now_utc()
        await send_log(self.bot, ctx.guild, "modlog", le)
        return cid

    async def dm_notice(self, member, ctx, action: str, reason: str, extra: str = ""):
        e = make_embed(f"⚠️ تم تطبيق ({action}) عليك في {ctx.guild.name}", color=ERR_COLOR)
        e.add_field(name="السبب", value=truncate(reason, 500))
        if extra:
            e.add_field(name="المدة", value=extra)
        await try_dm(member, embed=e)

    async def _purge(self, ctx, amount: int, check=None):
        amount = max(1, min(amount, 500))
        if ctx.interaction:
            await ctx.defer(ephemeral=True)
        deleted = await ctx.channel.purge(limit=amount + (0 if ctx.interaction else 1), check=check)
        n = len(deleted) - (0 if ctx.interaction else 1)
        await ctx.send(embed=ok_embed(f"تم حذف **{max(n, 0)}** رسالة."), delete_after=5)
        await send_log(self.bot, ctx.guild, "modlog", info_embed(
            f"{ctx.author.mention} حذف **{max(n, 0)}** رسالة في {ctx.channel.mention}", "🧹 تنظيف"))

    # ----- الطرد والحظر -----
    @hybrid(name="kick", description="طرد عضو من السيرفر")
    @commands.has_permissions(kick_members=True)
    @commands.bot_has_permissions(kick_members=True)
    async def kick(self, ctx, member: discord.Member, *, reason: str = "بدون سبب"):
        """طرد عضو"""
        if (err := hierarchy_error(ctx, member)):
            return await reply_err(ctx, err)
        await self.dm_notice(member, ctx, "طرد", reason)
        await member.kick(reason=f"{ctx.author}: {reason}"[:400])
        await self.done(ctx, "طرد", member, reason)

    @hybrid(name="ban", description="حظر عضو (يدعم الآيدي)")
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def ban(self, ctx, user: discord.User, *, reason: str = "بدون سبب"):
        """حظر عضو نهائياً"""
        member = ctx.guild.get_member(user.id)
        if (err := hierarchy_error(ctx, member or user)):
            return await reply_err(ctx, err)
        if member:
            await self.dm_notice(member, ctx, "حظر", reason)
        await ctx.guild.ban(user, reason=f"{ctx.author}: {reason}"[:400], delete_message_days=0)
        await self.done(ctx, "حظر", user, reason, ERR_COLOR)

    @hybrid(name="unban", description="فك الحظر عن مستخدم بالآيدي")
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def unban(self, ctx, user: discord.User, *, reason: str = "بدون سبب"):
        """فك حظر"""
        try:
            await ctx.guild.unban(user, reason=f"{ctx.author}: {reason}"[:400])
        except discord.NotFound:
            return await reply_err(ctx, "هذا المستخدم غير محظور.")
        self.bot.db.execute("DELETE FROM tempbans WHERE guild_id=? AND user_id=?", (ctx.guild.id, user.id))
        await self.done(ctx, "فك حظر", user, reason, OK_COLOR)

    @commands.command(name="softban", help="حظر ثم فك الحظر لحذف رسائل العضو")
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def softban(self, ctx, member: discord.Member, *, reason: str = "بدون سبب"):
        if (err := hierarchy_error(ctx, member)):
            return await reply_err(ctx, err)
        await ctx.guild.ban(member, reason=f"softban {ctx.author}: {reason}"[:400], delete_message_days=1)
        await ctx.guild.unban(member, reason="softban")
        await self.done(ctx, "سوفت بان", member, reason)

    @commands.command(name="tempban", help="حظر مؤقت: tempban @عضو 1d سبب")
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def tempban(self, ctx, user: discord.User, duration: str, *, reason: str = "بدون سبب"):
        secs = parse_duration(duration)
        if not secs or secs > 365 * 86400:
            return await reply_err(ctx, "مدة غير صالحة (مثال: 1d، 2h، 30m، حد أقصى سنة).")
        member = ctx.guild.get_member(user.id)
        if (err := hierarchy_error(ctx, member or user)):
            return await reply_err(ctx, err)
        if member:
            await self.dm_notice(member, ctx, "حظر مؤقت", reason, fmt_duration(secs))
        await ctx.guild.ban(user, reason=f"tempban {ctx.author}: {reason}"[:400], delete_message_days=0)
        self.bot.db.execute("INSERT OR REPLACE INTO tempbans VALUES(?,?,?)", (ctx.guild.id, user.id, time.time() + secs))
        await self.done(ctx, "حظر مؤقت", user, reason, ERR_COLOR, f"المدة: {fmt_duration(secs)}")

    @commands.command(name="massban", help="حظر عدة آيديات: massban id1 id2 ... (حد 15)")
    @commands.has_permissions(administrator=True)
    @commands.bot_has_permissions(ban_members=True)
    async def massban(self, ctx, users: commands.Greedy[discord.User]):
        users = list(dict.fromkeys(users))[:15]
        if not users:
            return await reply_err(ctx, "حدد مستخدمين.")
        if not await confirm(ctx, f"سيتم حظر **{len(users)}** مستخدم. متأكد؟"):
            return
        n = 0
        for u in users:
            m = ctx.guild.get_member(u.id)
            if hierarchy_error(ctx, m or u):
                continue
            try:
                await ctx.guild.ban(u, reason=f"massban by {ctx.author}")
                add_case(self.bot.db, ctx.guild.id, u.id, ctx.author.id, "حظر جماعي", "massban")
                n += 1
            except discord.HTTPException:
                pass
        await reply_ok(ctx, f"تم حظر **{n}** مستخدم.")

    @commands.command(name="banlist", help="عرض المحظورين")
    @commands.has_permissions(ban_members=True)
    async def banlist(self, ctx):
        lines = [f"`{b.user.id}` {discord.utils.escape_markdown(str(b.user))} — {truncate(b.reason or 'بدون سبب', 50)}"
                 async for b in ctx.guild.bans(limit=300)]
        await paginate(ctx, build_pages(f"🔨 المحظورون ({len(lines)})", lines or ["لا يوجد."], 10))

    @commands.command(name="baninfo", help="معلومات حظر مستخدم")
    @commands.has_permissions(ban_members=True)
    async def baninfo(self, ctx, user: discord.User):
        try:
            b = await ctx.guild.fetch_ban(user)
        except discord.NotFound:
            return await reply_err(ctx, "غير محظور.")
        await ctx.send(embed=make_embed("🔨 معلومات الحظر", f"**{user}** (`{user.id}`)\nالسبب: {b.reason or 'بدون سبب'}", ERR_COLOR))

    # ----- الكتم (Timeout) -----
    @hybrid(name="mute", aliases=["timeout", "اسكت"], description="كتم عضو (Timeout) لمدة معينة")
    @commands.has_permissions(moderate_members=True)
    @commands.bot_has_permissions(moderate_members=True)
    async def mute(self, ctx, member: discord.Member, duration: str = "10m", *, reason: str = "بدون سبب"):
        """كتم عضو مؤقتاً. مثال: mute @عضو 1h سبب"""
        secs = parse_duration(duration)
        if not secs or secs > 28 * 86400:
            return await reply_err(ctx, "مدة غير صالحة (حد أقصى 28 يوم). مثال: 10m ، 2h ، 1d")
        if (err := hierarchy_error(ctx, member)):
            return await reply_err(ctx, err)
        await member.timeout(datetime.timedelta(seconds=secs), reason=f"{ctx.author}: {reason}"[:400])
        await self.dm_notice(member, ctx, "كتم", reason, fmt_duration(secs))
        await self.done(ctx, "كتم", member, reason, extra=f"المدة: {fmt_duration(secs)}")

    @hybrid(name="unmute", aliases=["untimeout"], description="فك الكتم عن عضو")
    @commands.has_permissions(moderate_members=True)
    @commands.bot_has_permissions(moderate_members=True)
    async def unmute(self, ctx, member: discord.Member, *, reason: str = "بدون سبب"):
        """فك الكتم"""
        await member.timeout(None, reason=f"{ctx.author}: {reason}"[:400])
        await self.done(ctx, "فك كتم", member, reason, OK_COLOR)

    @commands.command(name="mutelist", help="عرض المكتومين حالياً")
    @commands.has_permissions(moderate_members=True)
    async def mutelist(self, ctx):
        lines = [f"{m.mention} — ينتهي {dt_fmt(m.timed_out_until)}" for m in ctx.guild.members if m.is_timed_out()]
        await paginate(ctx, build_pages("🔇 المكتومون", lines or ["لا أحد."], 15))

    # ----- التحذيرات -----
    @hybrid(name="warn", aliases=["انذار"], description="تحذير عضو")
    @commands.has_permissions(moderate_members=True)
    async def warn(self, ctx, member: discord.Member, *, reason: str = "بدون سبب"):
        """تحذير عضو (مع عقوبات تلقائية عند بلوغ حد معين)"""
        if (err := hierarchy_error(ctx, member)):
            return await reply_err(ctx, err)
        db = self.bot.db
        db.execute("INSERT INTO warnings(guild_id,user_id,mod_id,reason,created) VALUES(?,?,?,?,?)",
                   (ctx.guild.id, member.id, ctx.author.id, reason[:500], time.time()))
        count = db.one("SELECT COUNT(*) c FROM warnings WHERE guild_id=? AND user_id=?", (ctx.guild.id, member.id))["c"]
        await self.dm_notice(member, ctx, f"تحذير #{count}", reason)
        await self.done(ctx, f"تحذير #{count}", member, reason)
        await self._auto_punish(ctx, member, count)

    async def _auto_punish(self, ctx, member: discord.Member, count: int):
        actions = self.bot.db.get(ctx.guild.id, "warn_actions", DEFAULT_WARN_ACTIONS)
        act = actions.get(str(count))
        if not act or act == "none":
            return
        try:
            if act == "mute":
                await member.timeout(datetime.timedelta(hours=1), reason=f"{count} تحذيرات")
            elif act == "kick":
                await member.kick(reason=f"{count} تحذيرات")
            elif act == "ban":
                await ctx.guild.ban(member, reason=f"{count} تحذيرات")
            else:
                return
            add_case(self.bot.db, ctx.guild.id, member.id, self.bot.user.id, f"عقوبة تلقائية ({act})", f"{count} تحذيرات")
            await ctx.send(embed=warn_embed(f"عقوبة تلقائية على {member.mention}: **{act}** (بلغ {count} تحذيرات)"))
        except discord.HTTPException:
            pass

    @hybrid(name="warnings", aliases=["warns", "انذارات"], description="عرض تحذيرات عضو")
    @commands.has_permissions(moderate_members=True)
    async def warnings(self, ctx, member: discord.Member):
        """عرض تحذيرات عضو"""
        rows = self.bot.db.all("SELECT * FROM warnings WHERE guild_id=? AND user_id=? ORDER BY id DESC", (ctx.guild.id, member.id))
        lines = [f"`#{r['id']}` {ts_fmt(r['created'])} — <@{r['mod_id']}>: {truncate(r['reason'], 80)}" for r in rows]
        await paginate(ctx, build_pages(f"⚠️ تحذيرات {member.display_name} ({len(rows)})", lines or ["لا توجد تحذيرات ✨"], 8, WARN_COLOR))

    @commands.command(name="delwarn", help="حذف تحذير برقمه")
    @commands.has_permissions(moderate_members=True)
    async def delwarn(self, ctx, warn_id: int):
        cur = self.bot.db.execute("DELETE FROM warnings WHERE id=? AND guild_id=?", (warn_id, ctx.guild.id))
        await (reply_ok(ctx, f"تم حذف التحذير #{warn_id}") if cur.rowcount else reply_err(ctx, "رقم غير موجود."))

    @commands.command(name="clearwarns", help="مسح كل تحذيرات عضو")
    @commands.has_permissions(administrator=True)
    async def clearwarns(self, ctx, member: discord.Member):
        cur = self.bot.db.execute("DELETE FROM warnings WHERE guild_id=? AND user_id=?", (ctx.guild.id, member.id))
        await reply_ok(ctx, f"تم مسح **{cur.rowcount}** تحذير من {member.mention}")

    @commands.command(name="warnaction", help="warnaction <عدد> <mute|kick|ban|none> — عقوبة تلقائية")
    @commands.has_permissions(administrator=True)
    async def warnaction(self, ctx, count: commands.Range[int, 1, 50], action: Literal["mute", "kick", "ban", "none"]):
        acts = dict(self.bot.db.get(ctx.guild.id, "warn_actions", DEFAULT_WARN_ACTIONS))
        acts[str(count)] = action
        self.bot.db.set(ctx.guild.id, "warn_actions", acts)
        await reply_ok(ctx, f"عند **{count}** تحذيرات: **{action}**")

    @commands.command(name="warnactions", help="عرض العقوبات التلقائية للتحذيرات")
    @commands.has_permissions(manage_guild=True)
    async def warnactions(self, ctx):
        acts = self.bot.db.get(ctx.guild.id, "warn_actions", DEFAULT_WARN_ACTIONS)
        lines = [f"**{k}** تحذيرات ← `{v}`" for k, v in sorted(acts.items(), key=lambda x: int(x[0]))]
        await ctx.send(embed=make_embed("⚙️ عقوبات التحذيرات", "\n".join(lines)))

    # ----- الملاحظات والحالات -----
    @commands.command(name="note", help="إضافة ملاحظة خاصة على عضو")
    @commands.has_permissions(moderate_members=True)
    async def note(self, ctx, member: discord.Member, *, text: str):
        self.bot.db.execute("INSERT INTO notes(guild_id,user_id,mod_id,note,created) VALUES(?,?,?,?,?)",
                            (ctx.guild.id, member.id, ctx.author.id, text[:500], time.time()))
        await reply_ok(ctx, "تمت إضافة الملاحظة.")

    @commands.command(name="notes", help="عرض ملاحظات عضو")
    @commands.has_permissions(moderate_members=True)
    async def notes(self, ctx, member: discord.Member):
        rows = self.bot.db.all("SELECT * FROM notes WHERE guild_id=? AND user_id=? ORDER BY id DESC", (ctx.guild.id, member.id))
        lines = [f"`#{r['id']}` {ts_fmt(r['created'])} — <@{r['mod_id']}>: {truncate(r['note'], 100)}" for r in rows]
        await paginate(ctx, build_pages(f"📝 ملاحظات {member.display_name}", lines or ["لا توجد."], 8))

    @commands.command(name="delnote", help="حذف ملاحظة برقمها")
    @commands.has_permissions(moderate_members=True)
    async def delnote(self, ctx, note_id: int):
        cur = self.bot.db.execute("DELETE FROM notes WHERE id=? AND guild_id=?", (note_id, ctx.guild.id))
        await (reply_ok(ctx, "تم الحذف.") if cur.rowcount else reply_err(ctx, "غير موجود."))

    @hybrid(name="cases", aliases=["history", "سجل"], description="سجل العقوبات لعضو")
    @commands.has_permissions(moderate_members=True)
    async def cases(self, ctx, user: discord.User):
        """سجل العقوبات"""
        rows = self.bot.db.all("SELECT * FROM cases WHERE guild_id=? AND user_id=? ORDER BY id DESC LIMIT 100", (ctx.guild.id, user.id))
        lines = [f"`#{r['id']}` **{r['action']}** {ts_fmt(r['created'])} — {truncate(r['reason'], 60)}" for r in rows]
        await paginate(ctx, build_pages(f"📂 سجل {user}", lines or ["نظيف ✨"], 8))

    @commands.command(name="case", help="عرض حالة برقمها")
    @commands.has_permissions(moderate_members=True)
    async def case(self, ctx, case_id: int):
        r = self.bot.db.one("SELECT * FROM cases WHERE id=? AND guild_id=?", (case_id, ctx.guild.id))
        if not r:
            return await reply_err(ctx, "غير موجودة.")
        e = make_embed(f"📁 حالة #{r['id']}", color=WARN_COLOR)
        e.add_field(name="النوع", value=r["action"]).add_field(name="العضو", value=f"<@{r['user_id']}>")
        e.add_field(name="المشرف", value=f"<@{r['mod_id']}>").add_field(name="الوقت", value=ts_fmt(r["created"]))
        e.add_field(name="السبب", value=r["reason"] or "-", inline=False)
        await ctx.send(embed=e)

    @commands.command(name="modstats", help="إحصائيات عقوبات المشرف")
    @commands.has_permissions(moderate_members=True)
    async def modstats(self, ctx, mod: Optional[discord.Member] = None):
        mod = mod or ctx.author
        rows = self.bot.db.all("SELECT action, COUNT(*) c FROM cases WHERE guild_id=? AND mod_id=? GROUP BY action", (ctx.guild.id, mod.id))
        lines = [f"**{r['action']}**: {r['c']}" for r in rows] or ["لا شيء."]
        await ctx.send(embed=make_embed(f"📊 إحصائيات {mod.display_name}", "\n".join(lines)))

    # ----- التنظيف -----
    @hybrid(name="purge", aliases=["clear", "مسح"], description="حذف عدد من الرسائل")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True, read_message_history=True)
    async def purge(self, ctx, amount: commands.Range[int, 1, 500]):
        """حذف رسائل (حد 500)"""
        await self._purge(ctx, amount)

    @commands.command(name="purgeuser", help="حذف رسائل عضو معين")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True, read_message_history=True)
    async def purgeuser(self, ctx, member: discord.Member, amount: commands.Range[int, 1, 500] = 50):
        await self._purge(ctx, amount, lambda m: m.author.id == member.id)

    @commands.command(name="purgebots", help="حذف رسائل البوتات")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True, read_message_history=True)
    async def purgebots(self, ctx, amount: commands.Range[int, 1, 500] = 50):
        await self._purge(ctx, amount, lambda m: m.author.bot)

    @commands.command(name="purgehumans", help="حذف رسائل الأعضاء فقط")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True, read_message_history=True)
    async def purgehumans(self, ctx, amount: commands.Range[int, 1, 500] = 50):
        await self._purge(ctx, amount, lambda m: not m.author.bot)

    @commands.command(name="purgelinks", help="حذف الرسائل التي فيها روابط")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True, read_message_history=True)
    async def purgelinks(self, ctx, amount: commands.Range[int, 1, 500] = 50):
        await self._purge(ctx, amount, lambda m: bool(URL_RE.search(m.content)))

    @commands.command(name="purgeimages", help="حذف الرسائل التي فيها مرفقات/صور")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True, read_message_history=True)
    async def purgeimages(self, ctx, amount: commands.Range[int, 1, 500] = 50):
        await self._purge(ctx, amount, lambda m: bool(m.attachments))

    @commands.command(name="purgeembeds", help="حذف الرسائل التي فيها إيمبد")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True, read_message_history=True)
    async def purgeembeds(self, ctx, amount: commands.Range[int, 1, 500] = 50):
        await self._purge(ctx, amount, lambda m: bool(m.embeds))

    @commands.command(name="purgecontains", help="حذف الرسائل التي تحتوي نصاً: purgecontains كلمة [عدد]")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True, read_message_history=True)
    async def purgecontains(self, ctx, word: str, amount: commands.Range[int, 1, 500] = 50):
        w = word.lower()
        await self._purge(ctx, amount, lambda m: w in m.content.lower())

    @commands.command(name="purgemention", help="حذف الرسائل التي فيها منشن")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True, read_message_history=True)
    async def purgemention(self, ctx, amount: commands.Range[int, 1, 500] = 50):
        await self._purge(ctx, amount, lambda m: bool(m.mentions or m.role_mentions))

    @commands.command(name="purgeafter", help="حذف الرسائل بعد رسالة (آيدي الرسالة)")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True, read_message_history=True)
    async def purgeafter(self, ctx, message_id: int):
        deleted = await ctx.channel.purge(limit=500, after=discord.Object(id=message_id))
        await ctx.send(embed=ok_embed(f"تم حذف **{len(deleted)}** رسالة."), delete_after=5)

    @commands.command(name="cleanbots", help="حذف أوامر وردود البوتات")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True, read_message_history=True)
    async def cleanbots(self, ctx, amount: commands.Range[int, 1, 300] = 50):
        pfx = ctx.clean_prefix
        await self._purge(ctx, amount, lambda m: m.author.bot or m.content.startswith(pfx))

    @commands.command(name="nuke", help="إعادة إنشاء الروم (مسح كل رسائله)")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def nuke(self, ctx):
        if not await confirm(ctx, "سيتم حذف الروم وإعادة إنشائه فارغاً. متأكد؟"):
            return
        new = await ctx.channel.clone(reason=f"nuke by {ctx.author}")
        await new.edit(position=ctx.channel.position)
        await ctx.channel.delete(reason=f"nuke by {ctx.author}")
        await new.send(embed=make_embed("💥 تم تنظيف الروم", f"بواسطة {ctx.author.mention}", OK_COLOR))

    # ----- الرومات -----
    @hybrid(name="slowmode", aliases=["بطيء"], description="ضبط الوضع البطيء للروم (بالثواني)")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def slowmode(self, ctx, seconds: commands.Range[int, 0, 21600], channel: Optional[discord.TextChannel] = None):
        """الوضع البطيء"""
        channel = channel or ctx.channel
        await channel.edit(slowmode_delay=seconds)
        await reply_ok(ctx, f"الوضع البطيء في {channel.mention}: **{seconds}** ثانية" if seconds else f"تم إلغاء الوضع البطيء في {channel.mention}")

    async def _set_send(self, ctx, channel, value: Optional[bool]):
        ow = channel.overwrites_for(ctx.guild.default_role)
        ow.send_messages = value
        await channel.set_permissions(ctx.guild.default_role, overwrite=ow, reason=f"{ctx.author}")

    @hybrid(name="lock", aliases=["قفل"], description="قفل الروم عن الأعضاء")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def lock(self, ctx, channel: Optional[discord.TextChannel] = None):
        """قفل روم"""
        channel = channel or ctx.channel
        await self._set_send(ctx, channel, False)
        await reply_ok(ctx, f"🔒 تم قفل {channel.mention}")

    @hybrid(name="unlock", aliases=["فتح"], description="فتح الروم للأعضاء")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def unlock(self, ctx, channel: Optional[discord.TextChannel] = None):
        """فتح روم"""
        channel = channel or ctx.channel
        await self._set_send(ctx, channel, None)
        await reply_ok(ctx, f"🔓 تم فتح {channel.mention}")

    @commands.command(name="lockdown", help="قفل كل رومات الكتابة")
    @commands.has_permissions(administrator=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def lockdown(self, ctx):
        if not await confirm(ctx, "قفل جميع الرومات النصية؟"):
            return
        n = 0
        for ch in ctx.guild.text_channels:
            try:
                await self._set_send(ctx, ch, False)
                n += 1
            except discord.HTTPException:
                pass
        await reply_ok(ctx, f"🔒 تم قفل **{n}** روم. استخدم `unlockdown` للفتح.")

    @commands.command(name="unlockdown", help="فتح كل الرومات النصية")
    @commands.has_permissions(administrator=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def unlockdown(self, ctx):
        n = 0
        for ch in ctx.guild.text_channels:
            try:
                await self._set_send(ctx, ch, None)
                n += 1
            except discord.HTTPException:
                pass
        await reply_ok(ctx, f"🔓 تم فتح **{n}** روم.")

    @commands.command(name="hide", help="إخفاء الروم عن الأعضاء")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def hide(self, ctx, channel: Optional[discord.abc.GuildChannel] = None):
        channel = channel or ctx.channel
        ow = channel.overwrites_for(ctx.guild.default_role)
        ow.view_channel = False
        await channel.set_permissions(ctx.guild.default_role, overwrite=ow)
        await reply_ok(ctx, "🙈 تم الإخفاء.")

    @commands.command(name="unhide", help="إظهار الروم")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def unhide(self, ctx, channel: Optional[discord.abc.GuildChannel] = None):
        channel = channel or ctx.channel
        ow = channel.overwrites_for(ctx.guild.default_role)
        ow.view_channel = None
        await channel.set_permissions(ctx.guild.default_role, overwrite=ow)
        await reply_ok(ctx, "👀 تم الإظهار.")

    # ----- الأسماء والرتب -----
    @hybrid(name="nick", aliases=["لقب"], description="تغيير لقب عضو")
    @commands.has_permissions(manage_nicknames=True)
    @commands.bot_has_permissions(manage_nicknames=True)
    async def nick(self, ctx, member: discord.Member, *, nickname: Optional[str] = None):
        """تغيير/إزالة لقب"""
        if (err := hierarchy_error(ctx, member)) and member.id != ctx.author.id:
            return await reply_err(ctx, err)
        await member.edit(nick=nickname[:32] if nickname else None)
        await reply_ok(ctx, f"تم تحديث لقب {member.mention}")

    @commands.command(name="addrole", aliases=["ar"], help="إعطاء رتبة لعضو")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def addrole(self, ctx, member: discord.Member, *, role: discord.Role):
        if role >= ctx.guild.me.top_role or (role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id):
            return await reply_err(ctx, "لا يمكنني/يمكنك إعطاء هذه الرتبة (أعلى من رتبتك أو رتبتي).")
        await member.add_roles(role, reason=f"{ctx.author}")
        await reply_ok(ctx, f"تمت إضافة **{role.name}** إلى {member.mention}")

    @commands.command(name="removerole", aliases=["rr"], help="سحب رتبة من عضو")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def removerole(self, ctx, member: discord.Member, *, role: discord.Role):
        if role >= ctx.guild.me.top_role or (role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id):
            return await reply_err(ctx, "لا يمكنني/يمكنك سحب هذه الرتبة.")
        await member.remove_roles(role, reason=f"{ctx.author}")
        await reply_ok(ctx, f"تم سحب **{role.name}** من {member.mention}")

    @commands.command(name="temprole", help="رتبة مؤقتة: temprole @عضو 1d @رتبة")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def temprole(self, ctx, member: discord.Member, duration: str, *, role: discord.Role):
        secs = parse_duration(duration)
        if not secs:
            return await reply_err(ctx, "مدة غير صالحة.")
        if role >= ctx.guild.me.top_role or (role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id):
            return await reply_err(ctx, "لا يمكن إعطاء هذه الرتبة.")
        await member.add_roles(role, reason=f"temprole {ctx.author}")
        self.bot.db.execute("INSERT OR REPLACE INTO temproles VALUES(?,?,?,?)", (ctx.guild.id, member.id, role.id, time.time() + secs))
        await reply_ok(ctx, f"تمت إضافة **{role.name}** إلى {member.mention} لمدة {fmt_duration(secs)}")

    @commands.command(name="roleall", help="إعطاء رتبة لكل الأعضاء (بطيء)")
    @commands.has_permissions(administrator=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def roleall(self, ctx, *, role: discord.Role):
        if role >= ctx.guild.me.top_role:
            return await reply_err(ctx, "الرتبة أعلى مني.")
        targets = [m for m in ctx.guild.members if not m.bot and role not in m.roles]
        if not await confirm(ctx, f"إعطاء **{role.name}** لـ **{len(targets)}** عضو؟"):
            return
        n = 0
        for m in targets:
            try:
                await m.add_roles(role)
                n += 1
                await asyncio.sleep(0.6)
            except discord.HTTPException:
                pass
        await reply_ok(ctx, f"تم إعطاء الرتبة لـ **{n}** عضو.")

    @commands.command(name="createrole", help="إنشاء رتبة: createrole اسم [#لون]")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def createrole(self, ctx, name: str, color: Optional[discord.Color] = None):
        role = await ctx.guild.create_role(name=name[:100], color=color or discord.Color.default(), reason=str(ctx.author))
        await reply_ok(ctx, f"تم إنشاء {role.mention}")

    @commands.command(name="deleterole", help="حذف رتبة")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def deleterole(self, ctx, *, role: discord.Role):
        if role >= ctx.guild.me.top_role or (role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id):
            return await reply_err(ctx, "لا يمكن حذف هذه الرتبة.")
        await role.delete(reason=str(ctx.author))
        await reply_ok(ctx, "تم حذف الرتبة.")

    @commands.command(name="rolecolor", help="تغيير لون رتبة: rolecolor @رتبة #ff0000")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def rolecolor(self, ctx, role: discord.Role, color: discord.Color):
        if role >= ctx.guild.me.top_role:
            return await reply_err(ctx, "الرتبة أعلى مني.")
        await role.edit(color=color)
        await reply_ok(ctx, "تم تغيير اللون.")

    @commands.command(name="rolerename", help="تغيير اسم رتبة: rolerename @رتبة الاسم_الجديد")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def rolerename(self, ctx, role: discord.Role, *, name: str):
        if role >= ctx.guild.me.top_role:
            return await reply_err(ctx, "الرتبة أعلى مني.")
        await role.edit(name=name[:100])
        await reply_ok(ctx, "تم تغيير الاسم.")

    @commands.command(name="rolehoist", help="تبديل عرض الرتبة منفصلة")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def rolehoist(self, ctx, *, role: discord.Role):
        if role >= ctx.guild.me.top_role:
            return await reply_err(ctx, "الرتبة أعلى مني.")
        await role.edit(hoist=not role.hoist)
        await reply_ok(ctx, f"العرض المنفصل: **{'مفعل' if not role.hoist else 'معطل'}**")

    @commands.command(name="rolementionable", help="تبديل إمكانية منشن الرتبة")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def rolementionable(self, ctx, *, role: discord.Role):
        if role >= ctx.guild.me.top_role:
            return await reply_err(ctx, "الرتبة أعلى مني.")
        await role.edit(mentionable=not role.mentionable)
        await reply_ok(ctx, f"قابلة للمنشن: **{'نعم' if not role.mentionable else 'لا'}**")

    # ----- الصوت -----
    async def _vc(self, ctx, member, **kw):
        if not member.voice:
            return await reply_err(ctx, "العضو ليس في روم صوتي.")
        if (err := hierarchy_error(ctx, member)):
            return await reply_err(ctx, err)
        await member.edit(**kw)
        await reply_ok(ctx, "تم ✅")

    @commands.command(name="vcmute", help="كتم عضو في الصوت")
    @commands.has_permissions(mute_members=True)
    @commands.bot_has_permissions(mute_members=True)
    async def vcmute(self, ctx, member: discord.Member):
        await self._vc(ctx, member, mute=True)

    @commands.command(name="vcunmute", help="فك كتم عضو في الصوت")
    @commands.has_permissions(mute_members=True)
    @commands.bot_has_permissions(mute_members=True)
    async def vcunmute(self, ctx, member: discord.Member):
        await self._vc(ctx, member, mute=False)

    @commands.command(name="vcdeafen", help="تصميم عضو في الصوت")
    @commands.has_permissions(deafen_members=True)
    @commands.bot_has_permissions(deafen_members=True)
    async def vcdeafen(self, ctx, member: discord.Member):
        await self._vc(ctx, member, deafen=True)

    @commands.command(name="vcundeafen", help="فك تصميم عضو")
    @commands.has_permissions(deafen_members=True)
    @commands.bot_has_permissions(deafen_members=True)
    async def vcundeafen(self, ctx, member: discord.Member):
        await self._vc(ctx, member, deafen=False)

    @commands.command(name="vckick", aliases=["disconnect_user"], help="فصل عضو من الصوت")
    @commands.has_permissions(move_members=True)
    @commands.bot_has_permissions(move_members=True)
    async def vckick(self, ctx, member: discord.Member):
        await self._vc(ctx, member, voice_channel=None)

    @commands.command(name="vcmove", help="نقل عضو لروم صوتي: vcmove @عضو #روم")
    @commands.has_permissions(move_members=True)
    @commands.bot_has_permissions(move_members=True)
    async def vcmove(self, ctx, member: discord.Member, channel: discord.VoiceChannel):
        await self._vc(ctx, member, voice_channel=channel)

    @commands.command(name="vcmoveall", help="نقل كل من في روم صوتي لروم آخر")
    @commands.has_permissions(move_members=True)
    @commands.bot_has_permissions(move_members=True)
    async def vcmoveall(self, ctx, src: discord.VoiceChannel, dst: discord.VoiceChannel):
        n = 0
        for m in list(src.members):
            try:
                await m.move_to(dst)
                n += 1
            except discord.HTTPException:
                pass
        await reply_ok(ctx, f"تم نقل **{n}** عضو.")

    @commands.command(name="vcdisconnectall", help="فصل كل من في روم صوتي")
    @commands.has_permissions(move_members=True)
    @commands.bot_has_permissions(move_members=True)
    async def vcdisconnectall(self, ctx, channel: discord.VoiceChannel):
        n = 0
        for m in list(channel.members):
            try:
                await m.move_to(None)
                n += 1
            except discord.HTTPException:
                pass
        await reply_ok(ctx, f"تم فصل **{n}** عضو.")

    @commands.command(name="vclimit", help="تحديد عدد الأعضاء في روم صوتي (0 = بلا حد)")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def vclimit(self, ctx, limit: commands.Range[int, 0, 99], channel: Optional[discord.VoiceChannel] = None):
        channel = channel or (ctx.author.voice.channel if ctx.author.voice else None)
        if not channel:
            return await reply_err(ctx, "حدد روماً صوتياً.")
        await channel.edit(user_limit=limit)
        await reply_ok(ctx, f"الحد: **{limit}**")

    @commands.command(name="vclock", help="قفل روم صوتي")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def vclock(self, ctx, channel: Optional[discord.VoiceChannel] = None):
        channel = channel or (ctx.author.voice.channel if ctx.author.voice else None)
        if not channel:
            return await reply_err(ctx, "حدد روماً صوتياً.")
        ow = channel.overwrites_for(ctx.guild.default_role)
        ow.connect = False
        await channel.set_permissions(ctx.guild.default_role, overwrite=ow)
        await reply_ok(ctx, "🔒 تم قفل الروم الصوتي.")

    @commands.command(name="vcunlock", help="فتح روم صوتي")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def vcunlock(self, ctx, channel: Optional[discord.VoiceChannel] = None):
        channel = channel or (ctx.author.voice.channel if ctx.author.voice else None)
        if not channel:
            return await reply_err(ctx, "حدد روماً صوتياً.")
        ow = channel.overwrites_for(ctx.guild.default_role)
        ow.connect = None
        await channel.set_permissions(ctx.guild.default_role, overwrite=ow)
        await reply_ok(ctx, "🔓 تم فتح الروم الصوتي.")

    # ----- رسائل البوت -----
    @hybrid(name="say", aliases=["قل"], description="جعل البوت يقول رسالة")
    @commands.has_permissions(manage_messages=True)
    async def say(self, ctx, channel: Optional[discord.TextChannel] = None, *, text: str):
        """البوت يرسل رسالة (بدون منشن جماعي)"""
        channel = channel or ctx.channel
        if not channel.permissions_for(ctx.author).send_messages:
            return await reply_err(ctx, "لا تملك صلاحية الإرسال هناك.")
        await channel.send(clean_text(text))
        if ctx.interaction:
            await ctx.send("✅", ephemeral=True)
        else:
            try:
                await ctx.message.delete()
            except discord.HTTPException:
                pass

    @commands.command(name="dm", help="إرسال رسالة خاصة لعضو باسم الإدارة")
    @commands.has_permissions(administrator=True)
    async def dm(self, ctx, member: discord.Member, *, text: str):
        e = make_embed(f"📩 رسالة من إدارة {ctx.guild.name}", clean_text(text, 3500), EMBED_COLOR)
        e.set_footer(text=f"المرسل: {ctx.author}")
        ok = await try_dm(member, embed=e)
        await (reply_ok(ctx, "تم الإرسال.") if ok else reply_err(ctx, "الخاص مغلق."))


URL_RE = re.compile(r"(https?://|www\.)\S+", re.I)
INVITE_RE = re.compile(r"(discord\.gg|discord(?:app)?\.com/invite|dsc\.gg|discord\.me)/[\w-]+", re.I)


# ═══════════════════════════════════════════════════════════════════════
#  إدارة السيرفر (ServerTools)
# ═══════════════════════════════════════════════════════════════════════
@register
class ServerTools(commands.Cog):
    """أدوات إنشاء وتعديل الرومات والإيموجي والسيرفر"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    @commands.command(name="createtext", help="إنشاء روم نصي")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def createtext(self, ctx, *, name: str):
        ch = await ctx.guild.create_text_channel(name[:100], reason=str(ctx.author))
        await reply_ok(ctx, f"تم إنشاء {ch.mention}")

    @commands.command(name="createvoice", help="إنشاء روم صوتي")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def createvoice(self, ctx, *, name: str):
        ch = await ctx.guild.create_voice_channel(name[:100], reason=str(ctx.author))
        await reply_ok(ctx, f"تم إنشاء **{ch.name}**")

    @commands.command(name="createcategory", help="إنشاء كاتيجوري")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def createcategory(self, ctx, *, name: str):
        ch = await ctx.guild.create_category(name[:100], reason=str(ctx.author))
        await reply_ok(ctx, f"تم إنشاء الكاتيجوري **{ch.name}**")

    @commands.command(name="deletechannel", help="حذف روم")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def deletechannel(self, ctx, channel: discord.abc.GuildChannel):
        if not await confirm(ctx, f"حذف **{channel.name}** نهائياً؟"):
            return
        await channel.delete(reason=str(ctx.author))
        if channel.id != ctx.channel.id:
            await reply_ok(ctx, "تم الحذف.")

    @commands.command(name="renamechannel", help="إعادة تسمية روم: renamechannel #روم اسم")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def renamechannel(self, ctx, channel: discord.abc.GuildChannel, *, name: str):
        await channel.edit(name=name[:100])
        await reply_ok(ctx, "تم تغيير الاسم.")

    @commands.command(name="clonechannel", help="نسخ روم")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def clonechannel(self, ctx, channel: discord.abc.GuildChannel):
        new = await channel.clone(reason=str(ctx.author))
        await reply_ok(ctx, f"تم النسخ: {new.mention}")

    @commands.command(name="settopic", help="تعيين وصف الروم")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def settopic(self, ctx, *, topic: str):
        await ctx.channel.edit(topic=topic[:1024])
        await reply_ok(ctx, "تم تحديث الوصف.")

    @commands.command(name="togglensfw", help="تبديل NSFW للروم")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def togglensfw(self, ctx):
        await ctx.channel.edit(nsfw=not ctx.channel.is_nsfw())
        await reply_ok(ctx, f"NSFW: **{'مفعل' if not ctx.channel.is_nsfw() else 'معطل'}**")

    @commands.command(name="setprefix", aliases=["prefix"], help="تغيير بريفكس البوت")
    @commands.has_permissions(manage_guild=True)
    async def setprefix(self, ctx, prefix: Optional[str] = None):
        if prefix is None:
            return await reply_ok(ctx, f"البريفكس الحالي: `{ctx.clean_prefix}`")
        if len(prefix) > 5 or any(c.isspace() for c in prefix):
            return await reply_err(ctx, "البريفكس يجب ألا يتجاوز 5 أحرف بدون مسافات.")
        self.bot.db.set(ctx.guild.id, "prefix", prefix)
        await reply_ok(ctx, f"تم تغيير البريفكس إلى `{prefix}`")

    @commands.command(name="setservername", help="تغيير اسم السيرفر")
    @commands.has_permissions(manage_guild=True)
    @commands.bot_has_permissions(manage_guild=True)
    async def setservername(self, ctx, *, name: str):
        await ctx.guild.edit(name=name[:100])
        await reply_ok(ctx, "تم تغيير اسم السيرفر.")

    @commands.command(name="addemoji", help="إضافة إيموجي من صورة مرفقة: addemoji اسم + مرفق")
    @commands.has_permissions(manage_emojis=True)
    @commands.bot_has_permissions(manage_emojis=True)
    async def addemoji(self, ctx, name: str):
        if not ctx.message.attachments:
            return await reply_err(ctx, "أرفق صورة مع الأمر.")
        att = ctx.message.attachments[0]
        if att.size > 256 * 1024 or not (att.content_type or "").startswith("image/"):
            return await reply_err(ctx, "الملف يجب أن يكون صورة حتى 256KB.")
        emoji = await ctx.guild.create_custom_emoji(name=re.sub(r"\W", "_", name)[:32], image=await att.read())
        await reply_ok(ctx, f"تمت إضافة {emoji}")

    @commands.command(name="stealemoji", help="سرقة إيموجي من سيرفر آخر: stealemoji <emoji> [اسم]")
    @commands.has_permissions(manage_emojis=True)
    @commands.bot_has_permissions(manage_emojis=True)
    async def stealemoji(self, ctx, emoji: str, name: Optional[str] = None):
        m = re.match(r"<(a?):(\w+):(\d+)>", emoji)
        if not m:
            return await reply_err(ctx, "أرسل إيموجي مخصص.")
        animated, ename, eid = m.group(1) == "a", m.group(2), m.group(3)
        url = f"https://cdn.discordapp.com/emojis/{eid}.{'gif' if animated else 'png'}"
        async with self.bot.session.get(url) as r:
            if r.status != 200:
                return await reply_err(ctx, "تعذر تحميل الإيموجي.")
            data = await r.read()
        new = await ctx.guild.create_custom_emoji(name=(name or ename)[:32], image=data)
        await reply_ok(ctx, f"تمت إضافة {new}")

    @commands.command(name="deleteemoji", help="حذف إيموجي مخصص")
    @commands.has_permissions(manage_emojis=True)
    @commands.bot_has_permissions(manage_emojis=True)
    async def deleteemoji(self, ctx, emoji: discord.Emoji):
        if emoji.guild_id != ctx.guild.id:
            return await reply_err(ctx, "هذا الإيموجي ليس من هذا السيرفر.")
        await emoji.delete()
        await reply_ok(ctx, "تم الحذف.")

    @commands.command(name="renameemoji", help="تغيير اسم إيموجي")
    @commands.has_permissions(manage_emojis=True)
    @commands.bot_has_permissions(manage_emojis=True)
    async def renameemoji(self, ctx, emoji: discord.Emoji, name: str):
        if emoji.guild_id != ctx.guild.id:
            return await reply_err(ctx, "هذا الإيموجي ليس من هذا السيرفر.")
        await emoji.edit(name=re.sub(r"\W", "_", name)[:32])
        await reply_ok(ctx, "تم.")

    @commands.command(name="announce_embed", aliases=["ann"], help="إعلان بإيمبد: ann #روم العنوان | النص")
    @commands.has_permissions(manage_guild=True)
    async def announce_embed(self, ctx, channel: discord.TextChannel, *, content: str):
        title, _, body = content.partition("|")
        e = make_embed(title.strip()[:256], clean_text(body.strip() or "\u200b", 3800), EMBED_COLOR)
        e.set_footer(text=f"بواسطة {ctx.author.display_name}")
        await channel.send(embed=e)
        await reply_ok(ctx, "تم النشر.")

    @commands.command(name="pin", help="تثبيت رسالة بالرد عليها")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True)
    async def pin(self, ctx):
        if not ctx.message.reference:
            return await reply_err(ctx, "رد على الرسالة المراد تثبيتها.")
        msg = await ctx.channel.fetch_message(ctx.message.reference.message_id)
        await msg.pin()
        await reply_ok(ctx, "📌 تم التثبيت.")

    @commands.command(name="unpin", help="إلغاء تثبيت رسالة بالرد عليها")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True)
    async def unpin(self, ctx):
        if not ctx.message.reference:
            return await reply_err(ctx, "رد على الرسالة.")
        msg = await ctx.channel.fetch_message(ctx.message.reference.message_id)
        await msg.unpin()
        await reply_ok(ctx, "تم إلغاء التثبيت.")

    @commands.command(name="listbots", help="عرض البوتات في السيرفر")
    async def listbots(self, ctx):
        lines = [f"{m.mention} (`{m.id}`)" for m in ctx.guild.members if m.bot]
        await paginate(ctx, build_pages(f"🤖 البوتات ({len(lines)})", lines or ["لا يوجد."], 15))

    @commands.command(name="listadmins", help="عرض أصحاب صلاحية الأدمن")
    async def listadmins(self, ctx):
        lines = [f"{m.mention}" for m in ctx.guild.members if m.guild_permissions.administrator and not m.bot]
        await paginate(ctx, build_pages(f"👮 الأدمنية ({len(lines)})", lines or ["لا يوجد."], 20))

    @commands.command(name="listboosters", help="عرض الداعمين (بوست)")
    async def listboosters(self, ctx):
        lines = [f"{m.mention} — منذ {dt_fmt(m.premium_since)}" for m in ctx.guild.premium_subscribers]
        await paginate(ctx, build_pages(f"💎 الداعمون ({len(lines)})", lines or ["لا يوجد."], 15))

    @commands.command(name="inrole", help="عرض أعضاء رتبة")
    async def inrole(self, ctx, *, role: discord.Role):
        lines = [m.mention for m in role.members]
        await paginate(ctx, build_pages(f"👥 أعضاء {role.name} ({len(lines)})", lines or ["لا أحد."], 20))

    @commands.command(name="oldestmembers", help="أقدم الأعضاء انضماماً")
    async def oldestmembers(self, ctx):
        ms = sorted([m for m in ctx.guild.members if m.joined_at], key=lambda m: m.joined_at)[:20]
        await ctx.send(embed=make_embed("🏛️ أقدم الأعضاء", "\n".join(f"`{i}.` {m.mention} {dt_fmt(m.joined_at, 'D')}" for i, m in enumerate(ms, 1))))

    @commands.command(name="newestmembers", help="أحدث الأعضاء انضماماً")
    async def newestmembers(self, ctx):
        ms = sorted([m for m in ctx.guild.members if m.joined_at], key=lambda m: m.joined_at, reverse=True)[:20]
        await ctx.send(embed=make_embed("🆕 أحدث الأعضاء", "\n".join(f"`{i}.` {m.mention} {dt_fmt(m.joined_at)}" for i, m in enumerate(ms, 1))))

    @commands.command(name="emojis", help="عرض إيموجي السيرفر")
    async def emojis(self, ctx):
        items = [str(e) for e in ctx.guild.emojis]
        if not items:
            return await reply_err(ctx, "لا يوجد إيموجي.")
        await paginate(ctx, [make_embed(f"😀 الإيموجي ({len(items)})", " ".join(g)) for g in chunk_list(items, 60)])

    @commands.command(name="roles", help="عرض كل رتب السيرفر")
    async def roles(self, ctx):
        lines = [f"{r.mention} — {len(r.members)}" for r in reversed(ctx.guild.roles) if r != ctx.guild.default_role]
        await paginate(ctx, build_pages(f"🎭 الرتب ({len(lines)})", lines, 20))

    @commands.command(name="channels", help="عرض رومات السيرفر")
    async def channels(self, ctx):
        lines = [f"{c.mention}" for c in ctx.guild.text_channels] + [f"🔊 {c.name}" for c in ctx.guild.voice_channels]
        await paginate(ctx, build_pages(f"📚 الرومات ({len(lines)})", lines, 25))


# ═══════════════════════════════════════════════════════════════════════
#  الحماية التلقائية (AutoMod)
# ═══════════════════════════════════════════════════════════════════════
AM_MODULES = {
    "invites": "منع روابط دعوات ديسكورد",
    "links": "منع الروابط",
    "caps": "منع الكتابة بالكابيتال",
    "spam": "منع السبام (رسائل سريعة)",
    "mentions": "منع المنشن الجماعي",
    "badwords": "الكلمات الممنوعة",
    "emojis": "منع سبام الإيموجي",
    "zalgo": "منع الكتابة المشوهة",
    "dupes": "منع الرسائل المكررة",
    "newlines": "منع سبام الأسطر",
}
AM_NUMERIC = {
    "max_mentions": (2, 30, 5), "caps_pct": (30, 100, 70), "spam_count": (3, 20, 5),
    "spam_secs": (2, 30, 5), "max_emojis": (3, 50, 10), "strikes": (1, 10, 3), "max_lines": (5, 40, 12),
}
EMOJI_RE = re.compile(r"(<a?:\w+:\d+>|[\U0001F300-\U0001FAFF\u2600-\u27BF])")
ModuleLit = Literal["invites", "links", "caps", "spam", "mentions", "badwords", "emojis", "zalgo", "dupes", "newlines"]


@register
class AutoMod(commands.Cog):
    """حماية تلقائية ضد السبام والروابط والكلمات الممنوعة"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.spam: Dict[Tuple[int, int], collections.deque] = {}
        self.last_msgs: Dict[Tuple[int, int], collections.deque] = {}
        self.strikes: Dict[Tuple[int, int], collections.deque] = {}

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    def num(self, gid: int, key: str) -> int:
        return self.bot.db.get(gid, f"am:{key}", AM_NUMERIC[key][2])

    # ----- الأوامر -----
    @hgroup(name="automod", aliases=["am"], description="إعدادات الحماية التلقائية")
    @commands.has_permissions(manage_guild=True)
    async def automod(self, ctx):
        """لوحة الحماية التلقائية"""
        await self.status(ctx)

    @automod.command(name="status", description="عرض حالة وحدات الحماية")
    @commands.has_permissions(manage_guild=True)
    async def status(self, ctx):
        db, gid = self.bot.db, ctx.guild.id
        lines = [f"{'🟢' if db.get(gid, f'am:{k}', False) else '🔴'} **{k}** — {v}" for k, v in AM_MODULES.items()]
        e = make_embed("🤖 الحماية التلقائية", "\n".join(lines), EMBED_COLOR)
        e.add_field(name="العقوبة", value=f"`{db.get(gid, 'am:action', 'delete')}`")
        e.add_field(name="الحدود", value="\n".join(f"`{k}` = {self.num(gid, k)}" for k in AM_NUMERIC))
        e.set_footer(text=f"{ctx.clean_prefix}automod enable <وحدة> • automod preset strict")
        await ctx.send(embed=e)

    @automod.command(name="enable", description="تفعيل وحدة حماية")
    @commands.has_permissions(manage_guild=True)
    async def enable(self, ctx, module: ModuleLit):
        self.bot.db.set(ctx.guild.id, f"am:{module}", True)
        await reply_ok(ctx, f"تم تفعيل **{module}**")

    @automod.command(name="disable", description="تعطيل وحدة حماية")
    @commands.has_permissions(manage_guild=True)
    async def disable(self, ctx, module: ModuleLit):
        self.bot.db.set(ctx.guild.id, f"am:{module}", False)
        await reply_ok(ctx, f"تم تعطيل **{module}**")

    @automod.command(name="preset", description="إعداد جاهز: basic أو strict أو off")
    @commands.has_permissions(manage_guild=True)
    async def preset(self, ctx, level: Literal["basic", "strict", "off"]):
        sets = {"basic": ["invites", "spam", "mentions", "zalgo"],
                "strict": list(AM_MODULES), "off": []}[level]
        for k in AM_MODULES:
            self.bot.db.set(ctx.guild.id, f"am:{k}", k in sets)
        if level == "strict" and self.bot.db.get(ctx.guild.id, "am:action", "delete") == "delete":
            self.bot.db.set(ctx.guild.id, "am:action", "warn")
        await reply_ok(ctx, f"تم تطبيق الإعداد **{level}**")

    @automod.command(name="action", description="العقوبة عند التكرار: delete/warn/mute/kick/ban")
    @commands.has_permissions(manage_guild=True)
    async def action(self, ctx, action: Literal["delete", "warn", "mute", "kick", "ban"]):
        self.bot.db.set(ctx.guild.id, "am:action", action)
        await reply_ok(ctx, f"العقوبة: **{action}**")

    @automod.command(name="set", description="ضبط حد رقمي (مثل max_mentions)")
    @commands.has_permissions(manage_guild=True)
    async def set_num(self, ctx, setting: Literal["max_mentions", "caps_pct", "spam_count", "spam_secs", "max_emojis", "strikes", "max_lines"], value: int):
        lo, hi, _ = AM_NUMERIC[setting]
        if not lo <= value <= hi:
            return await reply_err(ctx, f"القيمة بين {lo} و {hi}.")
        self.bot.db.set(ctx.guild.id, f"am:{setting}", value)
        await reply_ok(ctx, f"`{setting}` = **{value}**")

    @automod.command(name="addword", description="إضافة كلمة ممنوعة")
    @commands.has_permissions(manage_guild=True)
    async def addword(self, ctx, *, word: str):
        words = self.bot.db.get(ctx.guild.id, "am:words", [])
        w = word.lower().strip()[:50]
        if w in words:
            return await reply_err(ctx, "موجودة مسبقاً.")
        if len(words) >= 300:
            return await reply_err(ctx, "وصلت للحد الأقصى (300).")
        words.append(w)
        self.bot.db.set(ctx.guild.id, "am:words", words)
        try:
            await ctx.message.delete()
        except (discord.HTTPException, AttributeError):
            pass
        await ctx.send(embed=ok_embed("تمت إضافة الكلمة (تم إخفاء الرسالة)."), delete_after=5)

    @automod.command(name="delword", description="حذف كلمة ممنوعة")
    @commands.has_permissions(manage_guild=True)
    async def delword(self, ctx, *, word: str):
        words = self.bot.db.get(ctx.guild.id, "am:words", [])
        w = word.lower().strip()
        if w not in words:
            return await reply_err(ctx, "غير موجودة.")
        words.remove(w)
        self.bot.db.set(ctx.guild.id, "am:words", words)
        await reply_ok(ctx, "تم الحذف.")

    @automod.command(name="words", description="عرض الكلمات الممنوعة (في الخاص)")
    @commands.has_permissions(manage_guild=True)
    async def words(self, ctx):
        words = self.bot.db.get(ctx.guild.id, "am:words", [])
        ok = await try_dm(ctx.author, embed=make_embed("🚫 الكلمات الممنوعة", "||" + ("، ".join(words) or "لا توجد") + "||"))
        await (reply_ok(ctx, "أرسلتها في الخاص.") if ok else reply_err(ctx, "افتح الخاص."))

    @automod.command(name="ignorechannel", description="تبديل استثناء روم من الحماية")
    @commands.has_permissions(manage_guild=True)
    async def ignorechannel(self, ctx, channel: discord.TextChannel):
        lst = self.bot.db.get(ctx.guild.id, "am:ignch", [])
        if channel.id in lst:
            lst.remove(channel.id)
            msg = f"تمت إزالة {channel.mention} من الاستثناء."
        else:
            lst.append(channel.id)
            msg = f"تم استثناء {channel.mention}."
        self.bot.db.set(ctx.guild.id, "am:ignch", lst)
        await reply_ok(ctx, msg)

    @automod.command(name="ignorerole", description="تبديل استثناء رتبة من الحماية")
    @commands.has_permissions(manage_guild=True)
    async def ignorerole(self, ctx, role: discord.Role):
        lst = self.bot.db.get(ctx.guild.id, "am:ignrole", [])
        if role.id in lst:
            lst.remove(role.id)
            msg = f"تمت إزالة **{role.name}** من الاستثناء."
        else:
            lst.append(role.id)
            msg = f"تم استثناء **{role.name}**."
        self.bot.db.set(ctx.guild.id, "am:ignrole", lst)
        await reply_ok(ctx, msg)

    @automod.command(name="allowdomain", description="تبديل نطاق مسموح (مثل youtube.com)")
    @commands.has_permissions(manage_guild=True)
    async def allowdomain(self, ctx, domain: str):
        d = domain.lower().replace("https://", "").replace("http://", "").strip("/")[:80]
        lst = self.bot.db.get(ctx.guild.id, "am:domains", [])
        if d in lst:
            lst.remove(d)
            msg = f"تمت إزالة `{d}`."
        else:
            lst.append(d)
            msg = f"تم السماح بـ `{d}`."
        self.bot.db.set(ctx.guild.id, "am:domains", lst)
        await reply_ok(ctx, msg)

    # ----- الفحص -----
    def _evaluate(self, m: discord.Message) -> Optional[Tuple[str, str]]:
        db, gid, text = self.bot.db, m.guild.id, m.content
        on = lambda k: db.get(gid, f"am:{k}", False)  # noqa: E731
        key = (gid, m.author.id)
        now = time.time()
        if on("invites") and INVITE_RE.search(text):
            return "invites", "روابط دعوات ممنوعة"
        if on("links"):
            allowed = db.get(gid, "am:domains", [])
            for mt in URL_RE.finditer(text):
                url = mt.group(0).lower()
                if not any(d in url for d in allowed):
                    return "links", "الروابط ممنوعة"
        if on("caps") and len(text) >= 12:
            letters = [c for c in text if c.isalpha()]
            if len(letters) >= 10 and sum(c.isupper() for c in letters) / len(letters) * 100 >= self.num(gid, "caps_pct"):
                return "caps", "كتابة بالكابيتال"
        if on("mentions"):
            n = len(set(m.mentions)) + len(set(m.role_mentions))
            if n >= self.num(gid, "max_mentions") or m.mention_everyone:
                return "mentions", "منشن جماعي"
        if on("badwords"):
            low = re.sub(r"[\W_]+", " ", text.lower())
            for w in db.get(gid, "am:words", []):
                if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", low) or w in text.lower().replace(" ", ""):
                    return "badwords", "كلمة ممنوعة"
        if on("emojis") and len(EMOJI_RE.findall(text)) >= self.num(gid, "max_emojis"):
            return "emojis", "سبام إيموجي"
        if on("zalgo") and sum(1 for c in text if unicodedata.category(c) == "Mn") >= 8:
            return "zalgo", "كتابة مشوهة"
        if on("newlines") and text.count("\n") >= self.num(gid, "max_lines"):
            return "newlines", "سبام أسطر"
        if on("dupes") and len(text) >= 4:
            dq = self.last_msgs.setdefault(key, collections.deque(maxlen=4))
            while dq and now - dq[0][1] > 30:
                dq.popleft()
            same = sum(1 for t, _ in dq if t == text.lower())
            dq.append((text.lower(), now))
            if same >= 2:
                return "dupes", "رسائل مكررة"
        if on("spam"):
            dq = self.spam.setdefault(key, collections.deque(maxlen=30))
            dq.append(now)
            secs = self.num(gid, "spam_secs")
            while dq and now - dq[0] > secs:
                dq.popleft()
            if len(dq) >= self.num(gid, "spam_count"):
                return "spam", "رسائل سريعة (سبام)"
        return None

    @commands.Cog.listener()
    async def on_message(self, m: discord.Message):
        if m.author.bot or not m.guild or not isinstance(m.author, discord.Member):
            return
        gid = m.guild.id
        if not any(self.bot.db.get(gid, f"am:{k}", False) for k in AM_MODULES):
            return
        if is_staff(m.author) or m.channel.id in self.bot.db.get(gid, "am:ignch", []):
            return
        ignroles = set(self.bot.db.get(gid, "am:ignrole", []))
        if ignroles and any(r.id in ignroles for r in m.author.roles):
            return
        res = self._evaluate(m)
        if not res:
            return
        module, reason = res
        await self._punish(m, module, reason)

    async def _punish(self, m: discord.Message, module: str, reason: str):
        gid, member = m.guild.id, m.author
        try:
            await m.delete()
            if module == "spam":
                await m.channel.purge(limit=15, check=lambda x: x.author.id == member.id and time.time() - x.created_at.timestamp() < 20)
        except discord.HTTPException:
            pass
        try:
            await m.channel.send(embed=warn_embed(f"{member.mention} — {reason}"), delete_after=6)
        except discord.HTTPException:
            pass
        await send_log(self.bot, m.guild, "modlog", make_embed(
            "🤖 مخالفة تلقائية", f"{member.mention} (`{member.id}`)\nالنوع: **{module}** — {reason}\nالروم: {m.channel.mention}\n"
            f"المحتوى: {truncate(discord.utils.escape_markdown(m.content), 300)}", WARN_COLOR))
        action = self.bot.db.get(gid, "am:action", "delete")
        if action == "delete":
            return
        if action == "warn":
            self.bot.db.execute("INSERT INTO warnings(guild_id,user_id,mod_id,reason,created) VALUES(?,?,?,?,?)",
                                (gid, member.id, self.bot.user.id, f"AutoMod: {reason}", time.time()))
            return
        key = (gid, member.id)
        dq = self.strikes.setdefault(key, collections.deque(maxlen=20))
        now = time.time()
        while dq and now - dq[0] > 600:
            dq.popleft()
        dq.append(now)
        if len(dq) < self.num(gid, "strikes"):
            return
        dq.clear()
        try:
            if action == "mute":
                await member.timeout(datetime.timedelta(minutes=10), reason=f"AutoMod: {reason}")
            elif action == "kick":
                await member.kick(reason=f"AutoMod: {reason}")
            elif action == "ban":
                await m.guild.ban(member, reason=f"AutoMod: {reason}", delete_message_days=1)
            add_case(self.bot.db, gid, member.id, self.bot.user.id, f"AutoMod ({action})", reason)
        except discord.HTTPException:
            pass


# ═══════════════════════════════════════════════════════════════════════
#  مكافحة الرايد (AntiRaid)
# ═══════════════════════════════════════════════════════════════════════
@register
class AntiRaid(commands.Cog):
    """حماية من هجمات الانضمام الجماعي والحسابات الجديدة"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.joins: Dict[int, collections.deque] = {}
        self.raid_until: Dict[int, float] = {}

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    def cfg(self, gid: int, key: str, default):
        return self.bot.db.get(gid, f"ar:{key}", default)

    @hgroup(name="antiraid", aliases=["ar_cfg"], description="إعدادات مكافحة الرايد")
    @commands.has_permissions(administrator=True)
    async def antiraid(self, ctx):
        """حالة مكافحة الرايد"""
        await self.ar_status(ctx)

    @antiraid.command(name="status", description="عرض الإعدادات")
    @commands.has_permissions(administrator=True)
    async def ar_status(self, ctx):
        g = ctx.guild.id
        e = make_embed("🚨 مكافحة الرايد", color=ERR_COLOR if self.raid_until.get(g, 0) > time.time() else EMBED_COLOR)
        e.add_field(name="الحالة", value="🟢 مفعل" if self.cfg(g, "on", False) else "🔴 معطل")
        e.add_field(name="الحد", value=f"{self.cfg(g, 'joins', 6)} انضمام / {self.cfg(g, 'secs', 10)} ثانية")
        e.add_field(name="العقوبة", value=self.cfg(g, "action", "kick"))
        e.add_field(name="أقل عمر حساب", value=f"{self.cfg(g, 'minage', 0)} يوم")
        e.add_field(name="منع بدون صورة", value="نعم" if self.cfg(g, "noavatar", False) else "لا")
        e.add_field(name="وضع الرايد الآن", value="⚠️ نشط" if self.raid_until.get(g, 0) > time.time() else "لا")
        await ctx.send(embed=e)

    @antiraid.command(name="enable", description="تفعيل مكافحة الرايد")
    @commands.has_permissions(administrator=True)
    async def ar_enable(self, ctx):
        self.bot.db.set(ctx.guild.id, "ar:on", True)
        await reply_ok(ctx, "تم التفعيل.")

    @antiraid.command(name="disable", description="تعطيل مكافحة الرايد")
    @commands.has_permissions(administrator=True)
    async def ar_disable(self, ctx):
        self.bot.db.set(ctx.guild.id, "ar:on", False)
        self.raid_until.pop(ctx.guild.id, None)
        await reply_ok(ctx, "تم التعطيل.")

    @antiraid.command(name="joins", description="عدد الانضمامات خلال ثواني يعتبر رايد")
    @commands.has_permissions(administrator=True)
    async def ar_joins(self, ctx, joins: commands.Range[int, 2, 50], seconds: commands.Range[int, 3, 120] = 10):
        self.bot.db.set(ctx.guild.id, "ar:joins", joins)
        self.bot.db.set(ctx.guild.id, "ar:secs", seconds)
        await reply_ok(ctx, f"رايد = **{joins}** انضمام خلال **{seconds}** ثانية.")

    @antiraid.command(name="minage", description="أقل عمر للحساب بالأيام (0 = معطل)")
    @commands.has_permissions(administrator=True)
    async def ar_minage(self, ctx, days: commands.Range[int, 0, 365]):
        self.bot.db.set(ctx.guild.id, "ar:minage", days)
        await reply_ok(ctx, f"أقل عمر حساب: **{days}** يوم.")

    @antiraid.command(name="action", description="عقوبة المنضمين وقت الرايد: kick/ban/mute")
    @commands.has_permissions(administrator=True)
    async def ar_action(self, ctx, action: Literal["kick", "ban", "mute"]):
        self.bot.db.set(ctx.guild.id, "ar:action", action)
        await reply_ok(ctx, f"العقوبة: **{action}**")

    @antiraid.command(name="noavatar", description="تبديل منع الحسابات بدون صورة")
    @commands.has_permissions(administrator=True)
    async def ar_noavatar(self, ctx):
        v = not self.cfg(ctx.guild.id, "noavatar", False)
        self.bot.db.set(ctx.guild.id, "ar:noavatar", v)
        await reply_ok(ctx, f"منع بدون صورة: **{'مفعل' if v else 'معطل'}**")

    @antiraid.command(name="panic", description="وضع الطوارئ: قفل كل الرومات + تفعيل الحماية")
    @commands.has_permissions(administrator=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def ar_panic(self, ctx):
        await ctx.defer() if ctx.interaction else None
        locked = []
        for ch in ctx.guild.text_channels:
            ow = ch.overwrites_for(ctx.guild.default_role)
            if ow.send_messages is not False:
                try:
                    ow.send_messages = False
                    await ch.set_permissions(ctx.guild.default_role, overwrite=ow, reason="AntiRaid panic")
                    locked.append(ch.id)
                except discord.HTTPException:
                    pass
        self.bot.db.set(ctx.guild.id, "ar:locked", locked)
        self.bot.db.set(ctx.guild.id, "ar:on", True)
        self.raid_until[ctx.guild.id] = time.time() + 3600
        await reply_ok(ctx, f"🚨 وضع الطوارئ: تم قفل **{len(locked)}** روم. استخدم `antiraid unpanic` للفتح.")

    @antiraid.command(name="unpanic", description="إنهاء وضع الطوارئ وفتح الرومات")
    @commands.has_permissions(administrator=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def ar_unpanic(self, ctx):
        await ctx.defer() if ctx.interaction else None
        n = 0
        for cid in self.bot.db.get(ctx.guild.id, "ar:locked", []):
            ch = ctx.guild.get_channel(cid)
            if ch:
                ow = ch.overwrites_for(ctx.guild.default_role)
                ow.send_messages = None
                try:
                    await ch.set_permissions(ctx.guild.default_role, overwrite=ow, reason="AntiRaid unpanic")
                    n += 1
                except discord.HTTPException:
                    pass
        self.bot.db.set(ctx.guild.id, "ar:locked", [])
        self.raid_until.pop(ctx.guild.id, None)
        await reply_ok(ctx, f"تم فتح **{n}** روم وإنهاء الطوارئ.")

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        g = member.guild
        if not self.cfg(g.id, "on", False) or member.bot:
            return
        now = time.time()
        dq = self.joins.setdefault(g.id, collections.deque(maxlen=100))
        dq.append((now, member.id))
        secs = self.cfg(g.id, "secs", 10)
        recent = [uid for t, uid in dq if now - t <= secs]
        reason = None
        if len(recent) >= self.cfg(g.id, "joins", 6):
            if self.raid_until.get(g.id, 0) < now:
                await send_log(self.bot, g, "modlog", make_embed(
                    "🚨 تم رصد رايد!", f"**{len(recent)}** انضمام خلال {secs} ثانية. تم تفعيل وضع الرايد 10 دقائق.", ERR_COLOR))
            self.raid_until[g.id] = now + 600
            reason = "raid"
            # عاقب من انضموا قبل تفعيل الوضع
            for uid in recent[:-1]:
                m = g.get_member(uid)
                if m:
                    await self._act(m, "raid")
        elif self.raid_until.get(g.id, 0) > now:
            reason = "raid-mode"
        minage = self.cfg(g.id, "minage", 0)
        if not reason and minage and (now_utc() - member.created_at).days < minage:
            reason = "young-account"
        if not reason and self.cfg(g.id, "noavatar", False) and member.avatar is None:
            reason = "no-avatar"
        if reason:
            await self._act(member, reason)

    async def _act(self, member: discord.Member, reason: str):
        action = self.cfg(member.guild.id, "action", "kick")
        try:
            await try_dm(member, embed=warn_embed(f"تم رفضك من **{member.guild.name}** بواسطة الحماية ({reason})."))
            if action == "ban":
                await member.guild.ban(member, reason=f"AntiRaid: {reason}")
            elif action == "mute":
                await member.timeout(datetime.timedelta(hours=1), reason=f"AntiRaid: {reason}")
            else:
                await member.kick(reason=f"AntiRaid: {reason}")
            add_case(self.bot.db, member.guild.id, member.id, self.bot.user.id, f"AntiRaid ({action})", reason)
            await send_log(self.bot, member.guild, "modlog", make_embed(
                "🚨 AntiRaid", f"{member} (`{member.id}`) — **{action}** — {reason}", ERR_COLOR))
        except discord.HTTPException:
            pass


# ═══════════════════════════════════════════════════════════════════════
#  مكافحة التخريب (AntiNuke)
# ═══════════════════════════════════════════════════════════════════════
NUKE_ACTIONS = {
    discord.AuditLogAction.channel_delete: "channel_delete",
    discord.AuditLogAction.channel_create: "channel_create",
    discord.AuditLogAction.role_delete: "role_delete",
    discord.AuditLogAction.role_create: "role_create",
    discord.AuditLogAction.ban: "ban",
    discord.AuditLogAction.kick: "kick",
    discord.AuditLogAction.webhook_create: "webhook_create",
    discord.AuditLogAction.emoji_delete: "emoji_delete",
}


@register
class AntiNuke(commands.Cog):
    """حماية السيرفر من المخربين (حذف جماعي للرومات/الرتب/حظر جماعي)"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.counters: Dict[Tuple[int, int, str], collections.deque] = {}

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    def cfg(self, gid: int, key: str, default):
        return self.bot.db.get(gid, f"an:{key}", default)

    @hgroup(name="antinuke", aliases=["an"], description="إعدادات مكافحة التخريب")
    @commands.has_permissions(administrator=True)
    async def antinuke(self, ctx):
        """حالة مكافحة التخريب"""
        await self.an_status(ctx)

    @antinuke.command(name="status", description="عرض الإعدادات")
    @commands.has_permissions(administrator=True)
    async def an_status(self, ctx):
        g = ctx.guild.id
        wl = self.cfg(g, "wl", [])
        e = make_embed("☢️ مكافحة التخريب", color=EMBED_COLOR)
        e.add_field(name="الحالة", value="🟢 مفعل" if self.cfg(g, "on", False) else "🔴 معطل")
        e.add_field(name="الحد", value=f"{self.cfg(g, 'limit', 5)} عمليات / {self.cfg(g, 'secs', 15)} ثانية")
        e.add_field(name="العقوبة", value=self.cfg(g, "punish", "ban"))
        e.add_field(name="منع إضافة بوتات", value="نعم" if self.cfg(g, "antibot", True) else "لا")
        e.add_field(name="القائمة البيضاء", value=" ".join(f"<@{u}>" for u in wl) or "فارغة", inline=False)
        e.set_footer(text="أعطِ البوت صلاحية View Audit Log + رتبة عالية ليعمل بكفاءة")
        await ctx.send(embed=e)

    @antinuke.command(name="enable", description="تفعيل (لمالك السيرفر فقط)")
    async def an_enable(self, ctx):
        if ctx.author.id != ctx.guild.owner_id:
            return await reply_err(ctx, "هذا الأمر لمالك السيرفر فقط.")
        self.bot.db.set(ctx.guild.id, "an:on", True)
        await reply_ok(ctx, "تم تفعيل مكافحة التخريب ☢️")

    @antinuke.command(name="disable", description="تعطيل (لمالك السيرفر فقط)")
    async def an_disable(self, ctx):
        if ctx.author.id != ctx.guild.owner_id:
            return await reply_err(ctx, "هذا الأمر لمالك السيرفر فقط.")
        self.bot.db.set(ctx.guild.id, "an:on", False)
        await reply_ok(ctx, "تم التعطيل.")

    @antinuke.command(name="limit", description="عدد العمليات المسموح خلال المدة")
    @commands.has_permissions(administrator=True)
    async def an_limit(self, ctx, limit: commands.Range[int, 1, 20], seconds: commands.Range[int, 5, 120] = 15):
        self.bot.db.set(ctx.guild.id, "an:limit", limit)
        self.bot.db.set(ctx.guild.id, "an:secs", seconds)
        await reply_ok(ctx, f"الحد: **{limit}** خلال **{seconds}** ثانية.")

    @antinuke.command(name="punish", description="العقوبة: ban / kick / strip (سحب كل الرتب)")
    @commands.has_permissions(administrator=True)
    async def an_punish(self, ctx, punishment: Literal["ban", "kick", "strip"]):
        self.bot.db.set(ctx.guild.id, "an:punish", punishment)
        await reply_ok(ctx, f"العقوبة: **{punishment}**")

    @antinuke.command(name="antibot", description="تبديل منع إضافة بوتات غير مصرح بها")
    @commands.has_permissions(administrator=True)
    async def an_antibot(self, ctx):
        v = not self.cfg(ctx.guild.id, "antibot", True)
        self.bot.db.set(ctx.guild.id, "an:antibot", v)
        await reply_ok(ctx, f"منع البوتات: **{'مفعل' if v else 'معطل'}**")

    @antinuke.command(name="whitelist", description="تبديل شخص في القائمة البيضاء (للمالك)")
    async def an_whitelist(self, ctx, user: discord.User):
        if ctx.author.id != ctx.guild.owner_id:
            return await reply_err(ctx, "هذا الأمر لمالك السيرفر فقط.")
        wl = self.cfg(ctx.guild.id, "wl", [])
        if user.id in wl:
            wl.remove(user.id)
            msg = f"تمت إزالة {user.mention} من القائمة البيضاء."
        else:
            wl.append(user.id)
            msg = f"تمت إضافة {user.mention} للقائمة البيضاء."
        self.bot.db.set(ctx.guild.id, "an:wl", wl)
        await reply_ok(ctx, msg)

    def _trusted(self, guild: discord.Guild, user_id: int) -> bool:
        return (user_id == guild.owner_id or user_id == self.bot.user.id
                or user_id in self.cfg(guild.id, "wl", []))

    @commands.Cog.listener()
    async def on_audit_log_entry_create(self, entry: discord.AuditLogEntry):
        guild = entry.guild
        if not self.cfg(guild.id, "on", False) or entry.user is None:
            return
        uid = entry.user.id
        if self._trusted(guild, uid):
            return
        # منع إضافة البوتات
        if entry.action == discord.AuditLogAction.bot_add and self.cfg(guild.id, "antibot", True):
            target = guild.get_member(getattr(entry.target, "id", 0))
            if target:
                try:
                    await target.kick(reason="AntiNuke: إضافة بوت غير مصرح")
                except discord.HTTPException:
                    pass
            await self._punish(guild, uid, "إضافة بوت غير مصرح به")
            return
        kind = NUKE_ACTIONS.get(entry.action)
        if not kind:
            return
        key = (guild.id, uid, kind)
        dq = self.counters.setdefault(key, collections.deque(maxlen=30))
        now = time.time()
        dq.append(now)
        secs = self.cfg(guild.id, "secs", 15)
        while dq and now - dq[0] > secs:
            dq.popleft()
        if len(dq) >= self.cfg(guild.id, "limit", 5):
            dq.clear()
            await self._punish(guild, uid, f"عمليات جماعية: {kind}")

    async def _punish(self, guild: discord.Guild, uid: int, reason: str):
        member = guild.get_member(uid)
        punish = self.cfg(guild.id, "punish", "ban")
        done = "لم يتم (صلاحيات ناقصة)"
        try:
            if member and punish == "strip":
                roles = [r for r in member.roles if r != guild.default_role and r < guild.me.top_role and not r.managed]
                await member.remove_roles(*roles, reason=f"AntiNuke: {reason}")
                done = f"سحب {len(roles)} رتبة"
            elif member and punish == "kick":
                await member.kick(reason=f"AntiNuke: {reason}")
                done = "طرد"
            else:
                await guild.ban(discord.Object(id=uid), reason=f"AntiNuke: {reason}")
                done = "حظر"
        except discord.HTTPException as exc:
            log.warning("antinuke punish failed: %s", exc)
        add_case(self.bot.db, guild.id, uid, self.bot.user.id, "AntiNuke", reason)
        e = make_embed("☢️ تم إيقاف مخرّب محتمل", f"المنفذ: <@{uid}> (`{uid}`)\nالسبب: **{reason}**\nالإجراء: **{done}**", ERR_COLOR)
        await send_log(self.bot, guild, "modlog", e)
        if guild.owner:
            await try_dm(guild.owner, embed=e)


# ═══════════════════════════════════════════════════════════════════════
#  السجلات (Logging)
# ═══════════════════════════════════════════════════════════════════════
LOG_TYPES = {
    "logs": "السجل العام (احتياطي لكل الأنواع)",
    "modlog": "سجل الإدارة والعقوبات",
    "msglog": "سجل الرسائل (حذف/تعديل)",
    "joinlog": "سجل الدخول والخروج",
    "voicelog": "سجل الصوت",
    "serverlog": "سجل تغييرات السيرفر (رومات/رتب)",
}
LogLit = Literal["logs", "modlog", "msglog", "joinlog", "voicelog", "serverlog"]


@register
class Logging(commands.Cog):
    """سجلات شاملة لكل ما يحدث في السيرفر"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    @hgroup(name="logging", aliases=["log"], description="إعدادات السجلات")
    @commands.has_permissions(manage_guild=True)
    async def logging(self, ctx):
        """عرض إعدادات السجلات"""
        await self.lg_status(ctx)

    @logging.command(name="status", description="عرض الرومات المحددة للسجلات")
    @commands.has_permissions(manage_guild=True)
    async def lg_status(self, ctx):
        lines = []
        for k, v in LOG_TYPES.items():
            cid = self.bot.db.get(ctx.guild.id, k)
            lines.append(f"**{k}** — {f'<#{cid}>' if cid else '❌ غير محدد'}\n┗ {v}")
        await ctx.send(embed=make_embed("📜 السجلات", "\n".join(lines)))

    @logging.command(name="set", description="تحديد روم لنوع سجل")
    @commands.has_permissions(manage_guild=True)
    async def lg_set(self, ctx, log_type: LogLit, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, log_type, channel.id)
        await reply_ok(ctx, f"سجل **{log_type}** ← {channel.mention}")

    @logging.command(name="off", description="إيقاف نوع سجل")
    @commands.has_permissions(manage_guild=True)
    async def lg_off(self, ctx, log_type: LogLit):
        self.bot.db.delete(ctx.guild.id, log_type)
        await reply_ok(ctx, f"تم إيقاف **{log_type}**")

    @logging.command(name="setup", description="إنشاء رومات السجلات تلقائياً (مخفية)")
    @commands.has_permissions(administrator=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def lg_setup(self, ctx):
        if ctx.interaction:
            await ctx.defer()
        ow = {ctx.guild.default_role: discord.PermissionOverwrite(view_channel=False),
              ctx.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True)}
        cat = await ctx.guild.create_category("📜 السجلات", overwrites=ow)
        for k in LOG_TYPES:
            ch = await ctx.guild.create_text_channel(k, category=cat)
            self.bot.db.set(ctx.guild.id, k, ch.id)
        await reply_ok(ctx, "تم إنشاء رومات السجلات وربطها.")

    @logging.command(name="ignore", description="تبديل تجاهل روم من سجل الرسائل")
    @commands.has_permissions(manage_guild=True)
    async def lg_ignore(self, ctx, channel: discord.TextChannel):
        lst = self.bot.db.get(ctx.guild.id, "log_ignore", [])
        if channel.id in lst:
            lst.remove(channel.id)
        else:
            lst.append(channel.id)
        self.bot.db.set(ctx.guild.id, "log_ignore", lst)
        await reply_ok(ctx, f"تجاهل {channel.mention}: **{'نعم' if channel.id in lst else 'لا'}**")

    async def emit(self, guild, key, title, desc="", color=INFO_COLOR, fields=(), user=None):
        e = make_embed(title, desc[:4000], color, timestamp=now_utc())
        for n, v in fields:
            e.add_field(name=n, value=truncate(v, 1000) or "-", inline=False)
        if user:
            e.set_author(name=str(user), icon_url=user.display_avatar.url)
        await send_log(self.bot, guild, key, e)

    # ----- الرسائل -----
    @commands.Cog.listener()
    async def on_message_delete(self, m: discord.Message):
        if not m.guild or m.author.bot:
            return
        self.bot.snipes[m.channel.id] = {"content": m.content, "author": m.author, "time": time.time(),
                                         "attachments": [a.url for a in m.attachments]}
        if m.channel.id in self.bot.db.get(m.guild.id, "log_ignore", []):
            return
        await self.emit(m.guild, "msglog", "🗑️ حذف رسالة", f"في {m.channel.mention}", ERR_COLOR, [
            ("المحتوى", discord.utils.escape_markdown(m.content) or "(بدون نص)"),
            *([("المرفقات", "\n".join(a.url for a in m.attachments))] if m.attachments else [])], m.author)

    @commands.Cog.listener()
    async def on_message_edit(self, b: discord.Message, a: discord.Message):
        if not b.guild or b.author.bot or b.content == a.content:
            return
        self.bot.edit_snipes[b.channel.id] = {"before": b.content, "after": a.content, "author": b.author, "time": time.time()}
        if b.channel.id in self.bot.db.get(b.guild.id, "log_ignore", []):
            return
        await self.emit(b.guild, "msglog", "✏️ تعديل رسالة", f"في {b.channel.mention} — [اذهب للرسالة]({a.jump_url})", WARN_COLOR, [
            ("قبل", discord.utils.escape_markdown(b.content) or "-"), ("بعد", discord.utils.escape_markdown(a.content) or "-")], b.author)

    @commands.Cog.listener()
    async def on_bulk_message_delete(self, msgs: List[discord.Message]):
        if msgs and msgs[0].guild:
            await self.emit(msgs[0].guild, "msglog", "🧹 حذف جماعي", f"تم حذف **{len(msgs)}** رسالة في {msgs[0].channel.mention}", ERR_COLOR)

    # ----- الأعضاء -----
    @commands.Cog.listener()
    async def on_member_join(self, m: discord.Member):
        age = (now_utc() - m.created_at).days
        await self.emit(m.guild, "joinlog", "📥 انضم عضو", f"{m.mention} (`{m.id}`)", OK_COLOR,
                        [("عمر الحساب", f"{age} يوم ({dt_fmt(m.created_at, 'D')})"), ("الأعضاء", str(m.guild.member_count))], m)

    @commands.Cog.listener()
    async def on_member_remove(self, m: discord.Member):
        roles = " ".join(r.mention for r in m.roles[1:]) or "-"
        await self.emit(m.guild, "joinlog", "📤 غادر عضو", f"{m.mention} (`{m.id}`)", ERR_COLOR,
                        [("الرتب", roles), ("انضم", dt_fmt(m.joined_at) if m.joined_at else "-")], m)

    @commands.Cog.listener()
    async def on_member_update(self, b: discord.Member, a: discord.Member):
        if b.nick != a.nick:
            await self.emit(a.guild, "serverlog", "📛 تغيير لقب", a.mention, INFO_COLOR,
                            [("قبل", b.nick or "-"), ("بعد", a.nick or "-")], a)
        added = [r for r in a.roles if r not in b.roles]
        removed = [r for r in b.roles if r not in a.roles]
        if added or removed:
            fields = []
            if added:
                fields.append(("➕ أضيفت", " ".join(r.mention for r in added)))
            if removed:
                fields.append(("➖ سحبت", " ".join(r.mention for r in removed)))
            await self.emit(a.guild, "serverlog", "🎭 تغيير رتب", a.mention, INFO_COLOR, fields, a)
        if b.timed_out_until != a.timed_out_until and a.timed_out_until:
            await self.emit(a.guild, "modlog", "🔇 كتم", f"{a.mention} حتى {dt_fmt(a.timed_out_until)}", WARN_COLOR, user=a)

    @commands.Cog.listener()
    async def on_member_ban(self, guild, user):
        await self.emit(guild, "serverlog", "🔨 حظر", f"{user} (`{user.id}`)", ERR_COLOR, user=user)

    @commands.Cog.listener()
    async def on_member_unban(self, guild, user):
        await self.emit(guild, "serverlog", "🕊️ فك حظر", f"{user} (`{user.id}`)", OK_COLOR, user=user)

    # ----- السيرفر -----
    @commands.Cog.listener()
    async def on_guild_channel_create(self, ch):
        await self.emit(ch.guild, "serverlog", "📁 روم جديد", f"{ch.mention} (`{ch.name}`)", OK_COLOR)

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, ch):
        await self.emit(ch.guild, "serverlog", "🗑️ حذف روم", f"`{ch.name}`", ERR_COLOR)

    @commands.Cog.listener()
    async def on_guild_channel_update(self, b, a):
        changes = []
        if b.name != a.name:
            changes.append(("الاسم", f"{b.name} → {a.name}"))
        if getattr(b, "topic", None) != getattr(a, "topic", None):
            changes.append(("الوصف", f"{b.topic or '-'} → {a.topic or '-'}"))
        if getattr(b, "slowmode_delay", 0) != getattr(a, "slowmode_delay", 0):
            changes.append(("الوضع البطيء", f"{b.slowmode_delay} → {a.slowmode_delay}"))
        if changes:
            await self.emit(a.guild, "serverlog", "🛠️ تعديل روم", getattr(a, "mention", a.name), INFO_COLOR, changes)

    @commands.Cog.listener()
    async def on_guild_role_create(self, r):
        await self.emit(r.guild, "serverlog", "🎭 رتبة جديدة", f"{r.mention} (`{r.name}`)", OK_COLOR)

    @commands.Cog.listener()
    async def on_guild_role_delete(self, r):
        await self.emit(r.guild, "serverlog", "🗑️ حذف رتبة", f"`{r.name}`", ERR_COLOR)

    @commands.Cog.listener()
    async def on_guild_role_update(self, b, a):
        ch = []
        if b.name != a.name:
            ch.append(("الاسم", f"{b.name} → {a.name}"))
        if b.permissions != a.permissions:
            diff = [p for p, v in a.permissions if getattr(b.permissions, p) != v]
            ch.append(("الصلاحيات", "، ".join(diff[:15])))
        if b.color != a.color:
            ch.append(("اللون", f"{b.color} → {a.color}"))
        if ch:
            await self.emit(a.guild, "serverlog", "🛠️ تعديل رتبة", a.mention, INFO_COLOR, ch)

    @commands.Cog.listener()
    async def on_guild_update(self, b, a):
        ch = []
        if b.name != a.name:
            ch.append(("الاسم", f"{b.name} → {a.name}"))
        if b.icon != a.icon:
            ch.append(("الأيقونة", "تم تغييرها"))
        if ch:
            await self.emit(a, "serverlog", "🏰 تعديل السيرفر", "", INFO_COLOR, ch)

    @commands.Cog.listener()
    async def on_invite_create(self, inv):
        if inv.guild:
            await self.emit(inv.guild, "serverlog", "🔗 دعوة جديدة", f"`{inv.code}` بواسطة {inv.inviter}", INFO_COLOR)

    @commands.Cog.listener()
    async def on_voice_state_update(self, m, b, a):
        if b.channel == a.channel:
            return
        if b.channel is None:
            await self.emit(m.guild, "voicelog", "🔊 دخول صوتي", f"{m.mention} دخل **{a.channel.name}**", OK_COLOR, user=m)
        elif a.channel is None:
            await self.emit(m.guild, "voicelog", "🔇 خروج صوتي", f"{m.mention} غادر **{b.channel.name}**", ERR_COLOR, user=m)
        else:
            await self.emit(m.guild, "voicelog", "🔁 انتقال صوتي", f"{m.mention}: **{b.channel.name}** → **{a.channel.name}**", INFO_COLOR, user=m)


# ═══════════════════════════════════════════════════════════════════════
#  الترحيب والتحقق (Welcome / Verify / AutoRole)
# ═══════════════════════════════════════════════════════════════════════
DEFAULT_WELCOME = "أهلاً بك {user} في **{server}** 🎉\nأنت العضو رقم **{count}**"
DEFAULT_LEAVE = "👋 **{name}** غادر السيرفر. نتمنى له التوفيق."
DEFAULT_BOOST = "💎 شكراً {user} على دعم **{server}** بالبوست! 🚀"
HTTPS_RE = re.compile(r"^https://[^\s]{4,300}$")


class CaptchaModal(discord.ui.Modal):
    def __init__(self, cog, question: str, answer: int):
        super().__init__(title="التحقق من أنك إنسان", timeout=120)
        self.cog, self.answer = cog, answer
        self.box = discord.ui.TextInput(label=question[:45], max_length=6, min_length=1)
        self.add_item(self.box)

    async def on_submit(self, interaction: discord.Interaction):
        if self.box.value.strip() == str(self.answer):
            await self.cog.grant(interaction)
        else:
            self.cog.fails[interaction.user.id] = self.cog.fails.get(interaction.user.id, 0) + 1
            if self.cog.fails[interaction.user.id] >= 3:
                self.cog.locked[interaction.user.id] = time.time() + 120
                self.cog.fails[interaction.user.id] = 0
            await interaction.response.send_message(embed=err_embed("إجابة خاطئة، حاول مرة أخرى."), ephemeral=True)


@register
class Welcome(commands.Cog):
    """الترحيب والمغادرة والرتب التلقائية والتحقق"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.fails: Dict[int, int] = {}
        self.locked: Dict[int, float] = {}

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    def g(self, gid, key, default=None):
        return self.bot.db.get(gid, key, default)

    # ═════ ترحيب ═════
    @hgroup(name="welcome", aliases=["ترحيب"], description="إعدادات الترحيب والمغادرة")
    @commands.has_permissions(manage_guild=True)
    async def welcome(self, ctx):
        """عرض إعدادات الترحيب"""
        await self.w_status(ctx)

    @welcome.command(name="status", description="عرض إعدادات الترحيب")
    @commands.has_permissions(manage_guild=True)
    async def w_status(self, ctx):
        gid = ctx.guild.id
        ch = lambda k: f"<#{self.g(gid, k)}>" if self.g(gid, k) else "❌"  # noqa: E731
        e = make_embed("👋 إعدادات الترحيب", color=EMBED_COLOR)
        e.add_field(name="روم الترحيب", value=ch("wel:channel")).add_field(name="روم المغادرة", value=ch("leave:channel"))
        e.add_field(name="روم البوست", value=ch("boost:channel"))
        e.add_field(name="الإيمبد", value="نعم" if self.g(gid, "wel:embed", True) else "لا")
        e.add_field(name="رسالة خاصة", value="مفعلة" if self.g(gid, "wel:dm") else "معطلة")
        e.add_field(name="الرتب التلقائية", value=" ".join(f"<@&{r}>" for r in self.g(gid, "autoroles", [])) or "لا يوجد")
        e.add_field(name="الرسالة", value=truncate(self.g(gid, "wel:msg", DEFAULT_WELCOME), 300), inline=False)
        e.set_footer(text="المتغيرات: {user} {name} {tag} {server} {count} {id} {date}")
        await ctx.send(embed=e)

    @welcome.command(name="channel", description="تحديد روم الترحيب")
    @commands.has_permissions(manage_guild=True)
    async def w_channel(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "wel:channel", channel.id)
        await reply_ok(ctx, f"روم الترحيب: {channel.mention}")

    @welcome.command(name="message", description="رسالة الترحيب (المتغيرات {user} {server} {count})")
    @commands.has_permissions(manage_guild=True)
    async def w_message(self, ctx, *, text: str):
        self.bot.db.set(ctx.guild.id, "wel:msg", clean_text(text, 1500))
        await reply_ok(ctx, "تم حفظ رسالة الترحيب. جرّبها بـ `welcome test`")

    @welcome.command(name="embed", description="تبديل الترحيب بإيمبد/نص")
    @commands.has_permissions(manage_guild=True)
    async def w_embed(self, ctx):
        v = not self.g(ctx.guild.id, "wel:embed", True)
        self.bot.db.set(ctx.guild.id, "wel:embed", v)
        await reply_ok(ctx, f"الإيمبد: **{'مفعل' if v else 'معطل'}**")

    @welcome.command(name="title", description="عنوان إيمبد الترحيب")
    @commands.has_permissions(manage_guild=True)
    async def w_title(self, ctx, *, title: str):
        self.bot.db.set(ctx.guild.id, "wel:title", title[:200])
        await reply_ok(ctx, "تم.")

    @welcome.command(name="color", description="لون إيمبد الترحيب")
    @commands.has_permissions(manage_guild=True)
    async def w_color(self, ctx, color: discord.Color):
        self.bot.db.set(ctx.guild.id, "wel:color", color.value)
        await reply_ok(ctx, "تم.")

    @welcome.command(name="image", description="صورة إيمبد الترحيب (رابط https أو off)")
    @commands.has_permissions(manage_guild=True)
    async def w_image(self, ctx, url: str):
        if url.lower() == "off":
            self.bot.db.delete(ctx.guild.id, "wel:image")
            return await reply_ok(ctx, "تم حذف الصورة.")
        if not HTTPS_RE.match(url):
            return await reply_err(ctx, "الرابط يجب أن يبدأ بـ https://")
        self.bot.db.set(ctx.guild.id, "wel:image", url)
        await reply_ok(ctx, "تم حفظ الصورة.")

    @welcome.command(name="dm", description="رسالة خاصة للقادمين الجدد (أو off)")
    @commands.has_permissions(manage_guild=True)
    async def w_dm(self, ctx, *, text: str):
        if text.lower() == "off":
            self.bot.db.delete(ctx.guild.id, "wel:dm")
            return await reply_ok(ctx, "تم إيقاف الرسالة الخاصة.")
        self.bot.db.set(ctx.guild.id, "wel:dm", clean_text(text, 1500))
        await reply_ok(ctx, "تم حفظ الرسالة الخاصة.")

    @welcome.command(name="leavechannel", description="تحديد روم المغادرة")
    @commands.has_permissions(manage_guild=True)
    async def w_leavech(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "leave:channel", channel.id)
        await reply_ok(ctx, f"روم المغادرة: {channel.mention}")

    @welcome.command(name="leavemsg", description="رسالة المغادرة")
    @commands.has_permissions(manage_guild=True)
    async def w_leavemsg(self, ctx, *, text: str):
        self.bot.db.set(ctx.guild.id, "leave:msg", clean_text(text, 1500))
        await reply_ok(ctx, "تم الحفظ.")

    @welcome.command(name="boostchannel", description="تحديد روم شكر الداعمين")
    @commands.has_permissions(manage_guild=True)
    async def w_boostch(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "boost:channel", channel.id)
        await reply_ok(ctx, f"روم البوست: {channel.mention}")

    @welcome.command(name="boostmsg", description="رسالة شكر البوست")
    @commands.has_permissions(manage_guild=True)
    async def w_boostmsg(self, ctx, *, text: str):
        self.bot.db.set(ctx.guild.id, "boost:msg", clean_text(text, 1500))
        await reply_ok(ctx, "تم الحفظ.")

    @welcome.command(name="test", description="تجربة رسالة الترحيب")
    @commands.has_permissions(manage_guild=True)
    async def w_test(self, ctx):
        await self.send_welcome(ctx.author, force_channel=ctx.channel)

    @welcome.command(name="reset", description="مسح كل إعدادات الترحيب")
    @commands.has_permissions(manage_guild=True)
    async def w_reset(self, ctx):
        for k in ("wel:channel", "wel:msg", "wel:embed", "wel:title", "wel:color", "wel:image", "wel:dm",
                  "leave:channel", "leave:msg", "boost:channel", "boost:msg"):
            self.bot.db.delete(ctx.guild.id, k)
        await reply_ok(ctx, "تم مسح الإعدادات.")

    async def send_welcome(self, member: discord.Member, force_channel=None):
        gid = member.guild.id
        cid = self.g(gid, "wel:channel")
        ch = force_channel or (member.guild.get_channel(cid) if cid else None)
        if not ch:
            return
        text = fill_placeholders(self.g(gid, "wel:msg", DEFAULT_WELCOME), member)
        try:
            if self.g(gid, "wel:embed", True):
                e = make_embed(fill_placeholders(self.g(gid, "wel:title", "مرحباً بك! 👋"), member), text,
                               self.g(gid, "wel:color", OK_COLOR))
                e.set_thumbnail(url=member.display_avatar.url)
                if self.g(gid, "wel:image"):
                    e.set_image(url=self.g(gid, "wel:image"))
                e.set_footer(text=f"{member.guild.name} • {member.guild.member_count} عضو")
                await ch.send(content=member.mention, embed=e, allowed_mentions=discord.AllowedMentions(users=True))
            else:
                await ch.send(text, allowed_mentions=discord.AllowedMentions(users=True))
        except discord.HTTPException:
            pass

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        gid = member.guild.id
        roles = self.g(gid, "botroles", []) if member.bot else self.g(gid, "autoroles", [])
        unv = self.g(gid, "vf:unverified")
        ids = list(roles) + ([unv] if unv and not member.bot else [])
        to_add = [member.guild.get_role(r) for r in ids]
        to_add = [r for r in to_add if r and r < member.guild.me.top_role and not r.managed]
        if to_add:
            try:
                await member.add_roles(*to_add, reason="AutoRole")
            except discord.HTTPException:
                pass
        if member.bot:
            return
        await self.send_welcome(member)
        dm = self.g(gid, "wel:dm")
        if dm:
            await try_dm(member, embed=make_embed(f"أهلاً بك في {member.guild.name}", fill_placeholders(dm, member), EMBED_COLOR))

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        gid = member.guild.id
        cid = self.g(gid, "leave:channel")
        ch = member.guild.get_channel(cid) if cid else None
        if ch and not member.bot:
            try:
                await ch.send(embed=make_embed("", fill_placeholders(self.g(gid, "leave:msg", DEFAULT_LEAVE), member), ERR_COLOR))
            except discord.HTTPException:
                pass

    @commands.Cog.listener()
    async def on_member_update(self, b: discord.Member, a: discord.Member):
        if b.premium_since is None and a.premium_since is not None:
            cid = self.g(a.guild.id, "boost:channel")
            ch = a.guild.get_channel(cid) if cid else None
            if ch:
                try:
                    await ch.send(embed=make_embed("💎 بوست جديد!", fill_placeholders(self.g(a.guild.id, "boost:msg", DEFAULT_BOOST), a), 0xF47FFF))
                except discord.HTTPException:
                    pass

    # ═════ الرتب التلقائية ═════
    @hgroup(name="autorole", aliases=["autoroles"], description="رتب تُعطى تلقائياً للقادمين الجدد")
    @commands.has_permissions(manage_roles=True)
    async def autorole(self, ctx):
        """عرض الرتب التلقائية"""
        await self.ar_list(ctx)

    @autorole.command(name="list", description="عرض الرتب التلقائية")
    @commands.has_permissions(manage_roles=True)
    async def ar_list(self, ctx):
        h = " ".join(f"<@&{r}>" for r in self.g(ctx.guild.id, "autoroles", [])) or "لا يوجد"
        b = " ".join(f"<@&{r}>" for r in self.g(ctx.guild.id, "botroles", [])) or "لا يوجد"
        await ctx.send(embed=make_embed("🎭 الرتب التلقائية", f"**الأعضاء:** {h}\n**البوتات:** {b}"))

    @autorole.command(name="add", description="إضافة رتبة تلقائية للأعضاء")
    @commands.has_permissions(manage_roles=True)
    async def ar_add(self, ctx, role: discord.Role):
        if role >= ctx.guild.me.top_role or role.managed:
            return await reply_err(ctx, "لا أستطيع إعطاء هذه الرتبة.")
        if role.permissions.administrator or role.permissions.manage_guild or role.permissions.ban_members:
            if ctx.author.id != ctx.guild.owner_id:
                return await reply_err(ctx, "رتبة بصلاحيات إدارية: يسمح فقط لمالك السيرفر بجعلها تلقائية (حماية).")
        lst = self.g(ctx.guild.id, "autoroles", [])
        if role.id not in lst:
            lst.append(role.id)
        self.bot.db.set(ctx.guild.id, "autoroles", lst[:10])
        await reply_ok(ctx, f"تمت إضافة {role.mention}")

    @autorole.command(name="remove", description="إزالة رتبة تلقائية")
    @commands.has_permissions(manage_roles=True)
    async def ar_remove(self, ctx, role: discord.Role):
        lst = [r for r in self.g(ctx.guild.id, "autoroles", []) if r != role.id]
        self.bot.db.set(ctx.guild.id, "autoroles", lst)
        await reply_ok(ctx, "تمت الإزالة.")

    @autorole.command(name="bot", description="تبديل رتبة تلقائية للبوتات")
    @commands.has_permissions(manage_roles=True)
    async def ar_bot(self, ctx, role: discord.Role):
        lst = self.g(ctx.guild.id, "botroles", [])
        if role.id in lst:
            lst.remove(role.id)
        elif role < ctx.guild.me.top_role and not role.managed:
            lst.append(role.id)
        self.bot.db.set(ctx.guild.id, "botroles", lst[:10])
        await reply_ok(ctx, "تم التحديث.")

    # ═════ التحقق ═════
    @hgroup(name="verify", aliases=["تحقق"], description="نظام التحقق للقادمين الجدد")
    @commands.has_permissions(administrator=True)
    async def verify(self, ctx):
        """عرض إعدادات التحقق"""
        gid = ctx.guild.id
        r, u = self.g(gid, "vf:role"), self.g(gid, "vf:unverified")
        await ctx.send(embed=make_embed("✅ نظام التحقق", f"رتبة التحقق: {f'<@&{r}>' if r else '❌'}\n"
                                        f"رتبة غير المتحقق: {f'<@&{u}>' if u else '❌'}\n"
                                        f"النمط: `{self.g(gid, 'vf:mode', 'button')}`"))

    @verify.command(name="setup", description="إرسال لوحة التحقق في روم مع رتبة التحقق")
    @commands.has_permissions(administrator=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def vf_setup(self, ctx, channel: discord.TextChannel, role: discord.Role, mode: Literal["button", "captcha"] = "button"):
        if role >= ctx.guild.me.top_role or role.managed:
            return await reply_err(ctx, "لا أستطيع إعطاء هذه الرتبة (ارفع رتبتي).")
        self.bot.db.set(ctx.guild.id, "vf:role", role.id)
        self.bot.db.set(ctx.guild.id, "vf:mode", mode)
        e = make_embed("✅ التحقق", "اضغط الزر بالأسفل لتأكيد أنك إنسان والدخول للسيرفر.", OK_COLOR)
        view = component_view(ComponentButton(label="تحقق", emoji="✅", style=discord.ButtonStyle.success, custom_id="vf:go"))
        await channel.send(embed=e, view=view)
        await reply_ok(ctx, f"تم إرسال لوحة التحقق في {channel.mention}")

    @verify.command(name="unverified", description="رتبة تعطى عند الدخول وتسحب عند التحقق")
    @commands.has_permissions(administrator=True)
    async def vf_unverified(self, ctx, role: Optional[discord.Role] = None):
        if role is None:
            self.bot.db.delete(ctx.guild.id, "vf:unverified")
            return await reply_ok(ctx, "تم إلغاء رتبة غير المتحقق.")
        self.bot.db.set(ctx.guild.id, "vf:unverified", role.id)
        await reply_ok(ctx, f"رتبة غير المتحقق: {role.mention}")

    async def grant(self, interaction: discord.Interaction):
        gid = interaction.guild_id
        role = interaction.guild.get_role(self.g(gid, "vf:role", 0))
        if not role:
            return await interaction.response.send_message(embed=err_embed("لم يتم ضبط التحقق."), ephemeral=True)
        member = interaction.user
        try:
            await member.add_roles(role, reason="Verified")
            unv = interaction.guild.get_role(self.g(gid, "vf:unverified", 0))
            if unv and unv in member.roles:
                await member.remove_roles(unv, reason="Verified")
        except discord.HTTPException:
            return await interaction.response.send_message(embed=err_embed("تعذر إعطاؤك الرتبة، تواصل مع الإدارة."), ephemeral=True)
        await interaction.response.send_message(embed=ok_embed("تم التحقق بنجاح! أهلاً بك 🎉"), ephemeral=True)

    @commands.Cog.listener()
    async def on_interaction(self, interaction: discord.Interaction):
        if interaction.type != discord.InteractionType.component or not interaction.guild:
            return
        data = interaction.data or {}
        cid = data.get("custom_id", "")
        if cid == "vf:go":
            member = interaction.user
            if time.time() < self.locked.get(member.id, 0):
                return await interaction.response.send_message(embed=err_embed("محاولات كثيرة، انتظر دقيقتين."), ephemeral=True)
            role = interaction.guild.get_role(self.g(interaction.guild_id, "vf:role", 0))
            if role and role in member.roles:
                return await interaction.response.send_message(embed=ok_embed("أنت متحقق بالفعل."), ephemeral=True)
            if self.g(interaction.guild_id, "vf:mode", "button") == "captcha":
                a, b = random.randint(2, 15), random.randint(2, 15)
                return await interaction.response.send_modal(CaptchaModal(self, f"كم ناتج {a} + {b} ؟", a + b))
            await self.grant(interaction)
        elif cid.startswith("rr:"):
            await self.react_role_button(interaction, cid)

    async def react_role_button(self, interaction, cid):
        try:
            role = interaction.guild.get_role(int(cid.split(":")[1]))
        except ValueError:
            return
        if not role or role >= interaction.guild.me.top_role:
            return await interaction.response.send_message(embed=err_embed("الرتبة غير متاحة."), ephemeral=True)
        if role.permissions.administrator or role.permissions.manage_guild or role.permissions.ban_members:
            return await interaction.response.send_message(embed=err_embed("لا يمكن أخذ رتب إدارية بالأزرار."), ephemeral=True)
        m = interaction.user
        if role in m.roles:
            await m.remove_roles(role, reason="Role button")
            txt = f"تم سحب **{role.name}** منك."
        else:
            await m.add_roles(role, reason="Role button")
            txt = f"تم إعطاؤك **{role.name}** ✅"
        await interaction.response.send_message(embed=ok_embed(txt), ephemeral=True)

    # ═════ ريأكشن رول (أزرار) ═════
    @commands.command(name="rolepanel", help="لوحة رتب بأزرار: rolepanel العنوان @رتبة1 @رتبة2 ... (حد 10)")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def rolepanel(self, ctx, title: str, roles: commands.Greedy[discord.Role]):
        roles = [r for r in roles if r < ctx.guild.me.top_role and not r.managed and not r.permissions.administrator][:10]
        if not roles:
            return await reply_err(ctx, "حدد رتب صالحة (غير إدارية وأدنى من رتبتي).")
        view = component_view(*[ComponentButton(label=r.name[:40], style=discord.ButtonStyle.primary, custom_id=f"rr:{r.id}") for r in roles])
        await ctx.send(embed=make_embed(title[:200], "اضغط على الزر للحصول على الرتبة أو سحبها.", EMBED_COLOR), view=view)
        try:
            await ctx.message.delete()
        except (discord.HTTPException, AttributeError):
            pass

    @commands.command(name="reactionrole", aliases=["rr_add"], help="reactionrole <آيدي رسالة> <إيموجي> @رتبة")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True, add_reactions=True)
    async def reactionrole(self, ctx, message: discord.Message, emoji: str, role: discord.Role):
        if role >= ctx.guild.me.top_role or role.permissions.administrator or role.managed:
            return await reply_err(ctx, "رتبة غير صالحة.")
        try:
            await message.add_reaction(emoji)
        except discord.HTTPException:
            return await reply_err(ctx, "إيموجي غير صالح.")
        self.bot.db.execute("INSERT OR REPLACE INTO reaction_roles VALUES(?,?,?,?)", (ctx.guild.id, message.id, emoji, role.id))
        await reply_ok(ctx, "تم الربط.")

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, p: discord.RawReactionActionEvent):
        await self._rr(p, True)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, p: discord.RawReactionActionEvent):
        await self._rr(p, False)

    async def _rr(self, p, add: bool):
        if not p.guild_id or (p.member and p.member.bot):
            return
        row = self.bot.db.one("SELECT role_id FROM reaction_roles WHERE guild_id=? AND message_id=? AND emoji=?",
                              (p.guild_id, p.message_id, str(p.emoji)))
        if not row:
            return
        guild = self.bot.get_guild(p.guild_id)
        role = guild.get_role(row["role_id"]) if guild else None
        member = guild.get_member(p.user_id) if guild else None
        if not role or not member or member.bot or role >= guild.me.top_role:
            return
        try:
            await (member.add_roles(role, reason="reaction role") if add else member.remove_roles(role, reason="reaction role"))
        except discord.HTTPException:
            pass


# ═══════════════════════════════════════════════════════════════════════
#  المستويات واللفلات (Levels)
# ═══════════════════════════════════════════════════════════════════════
MAX_LEVEL = 500


def xp_needed(level: int) -> int:
    return 5 * level ** 2 + 50 * level + 100


def level_from_xp(xp: int) -> Tuple[int, int, int]:
    """يرجع (المستوى، XP الحالي داخل المستوى، المطلوب للمستوى التالي)."""
    lvl = 0
    while lvl < MAX_LEVEL and xp >= xp_needed(lvl):
        xp -= xp_needed(lvl)
        lvl += 1
    return lvl, xp, xp_needed(lvl)


def total_xp_for_level(level: int) -> int:
    return sum(xp_needed(i) for i in range(level))


@register
class Levels(commands.Cog):
    """نظام اللفلات والخبرة (رسائل + صوت) مع رتب مكافأة"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.cd: Dict[Tuple[int, int], float] = {}
        self.voice_loop.start()

    def cog_unload(self):
        self.voice_loop.cancel()

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    def g(self, gid, key, default=None):
        return self.bot.db.get(gid, f"lv:{key}", default)

    def get_row(self, gid, uid):
        row = self.bot.db.one("SELECT * FROM levels WHERE guild_id=? AND user_id=?", (gid, uid))
        if not row:
            self.bot.db.execute("INSERT OR IGNORE INTO levels(guild_id,user_id) VALUES(?,?)", (gid, uid))
            row = self.bot.db.one("SELECT * FROM levels WHERE guild_id=? AND user_id=?", (gid, uid))
        return row

    async def add_xp(self, member: discord.Member, amount: int, channel=None, messages: int = 0, voice: int = 0):
        gid = member.guild.id
        row = self.get_row(gid, member.id)
        old_lvl = level_from_xp(row["xp"])[0]
        new_xp = max(0, row["xp"] + amount)
        new_lvl = level_from_xp(new_xp)[0]
        self.bot.db.execute("UPDATE levels SET xp=?, level=?, messages=messages+?, voice_secs=voice_secs+? WHERE guild_id=? AND user_id=?",
                            (new_xp, new_lvl, messages, voice, gid, member.id))
        if new_lvl != old_lvl:
            await self.sync_roles(member, new_lvl)
        if new_lvl > old_lvl:
            await self.announce(member, new_lvl, channel)

    async def announce(self, member, level, channel):
        gid = member.guild.id
        mode = self.g(gid, "announce", "current")
        if mode == "off":
            return
        text = self.g(gid, "msg", "🎉 {user} وصلت إلى المستوى **{level}**!").replace("{level}", str(level))
        text = fill_placeholders(text, member)
        try:
            if mode == "dm":
                await try_dm(member, embed=make_embed("🆙 مستوى جديد", text, OK_COLOR))
                return
            ch = member.guild.get_channel(self.g(gid, "channel", 0)) if mode == "channel" else channel
            if ch:
                await ch.send(text, allowed_mentions=discord.AllowedMentions(users=True))
        except discord.HTTPException:
            pass

    async def sync_roles(self, member: discord.Member, level: int):
        gid = member.guild.id
        rows = self.bot.db.all("SELECT level, role_id FROM level_roles WHERE guild_id=? ORDER BY level", (gid,))
        if not rows:
            return
        earned = [r for r in rows if r["level"] <= level]
        want = {r["role_id"] for r in earned} if self.g(gid, "stack", True) else ({earned[-1]["role_id"]} if earned else set())
        all_ids = {r["role_id"] for r in rows}
        add = [member.guild.get_role(i) for i in want if i not in {x.id for x in member.roles}]
        rem = [r for r in member.roles if r.id in all_ids and r.id not in want]
        add = [r for r in add if r and r < member.guild.me.top_role]
        rem = [r for r in rem if r < member.guild.me.top_role]
        try:
            if add:
                await member.add_roles(*add, reason="Level reward")
            if rem:
                await member.remove_roles(*rem, reason="Level reward")
        except discord.HTTPException:
            pass

    @commands.Cog.listener()
    async def on_message(self, m: discord.Message):
        if m.author.bot or not m.guild or not isinstance(m.author, discord.Member):
            return
        gid = m.guild.id
        if not self.g(gid, "on", True) or m.channel.id in self.g(gid, "noxp_ch", []):
            return
        noroles = set(self.g(gid, "noxp_roles", []))
        if noroles and any(r.id in noroles for r in m.author.roles):
            return
        key = (gid, m.author.id)
        now = time.time()
        if now - self.cd.get(key, 0) < self.g(gid, "cooldown", 60):
            return
        self.cd[key] = now
        lo, hi = self.g(gid, "range", [15, 25])
        amount = int(random.randint(lo, hi) * float(self.g(gid, "mult", 1.0)))
        await self.add_xp(m.author, amount, m.channel, messages=1)

    @tasks.loop(minutes=1)
    async def voice_loop(self):
        for guild in self.bot.guilds:
            if not self.g(guild.id, "on", True) or not self.g(guild.id, "voicexp", True):
                continue
            for vc in guild.voice_channels:
                humans = [m for m in vc.members if not m.bot]
                if len(humans) < 2 or vc == guild.afk_channel:
                    continue
                for m in humans:
                    if m.voice and not m.voice.self_deaf and not m.voice.deaf:
                        try:
                            await self.add_xp(m, int(10 * float(self.g(guild.id, "mult", 1.0))), voice=60)
                        except Exception as exc:
                            log.debug("voice xp: %s", exc)

    @voice_loop.before_loop
    async def _before_voice(self):
        await self.bot.wait_until_ready()

    # ----- أوامر الأعضاء -----
    @hybrid(name="rank", aliases=["level", "لفل", "رانك"], description="عرض مستواك أو مستوى عضو")
    async def rank(self, ctx, member: Optional[discord.Member] = None):
        """عرض بطاقة المستوى"""
        member = member or ctx.author
        row = self.get_row(ctx.guild.id, member.id)
        lvl, cur, need = level_from_xp(row["xp"])
        pos = self.bot.db.one("SELECT COUNT(*)+1 c FROM levels WHERE guild_id=? AND xp>?", (ctx.guild.id, row["xp"]))["c"]
        e = make_embed(f"📊 مستوى {member.display_name}", color=member.color if member.color.value else EMBED_COLOR)
        e.set_thumbnail(url=member.display_avatar.url)
        e.add_field(name="المستوى", value=f"**{lvl}**").add_field(name="الترتيب", value=f"**#{pos}**")
        e.add_field(name="الإجمالي", value=f"{fmt_num(row['xp'])} XP")
        e.add_field(name="التقدم", value=f"{progress_bar(cur, need, 14)}\n`{fmt_num(cur)} / {fmt_num(need)} XP`", inline=False)
        e.add_field(name="الرسائل", value=fmt_num(row["messages"])).add_field(name="وقت الصوت", value=fmt_duration(row["voice_secs"]))
        await ctx.send(embed=e)

    @hybrid(name="top", aliases=["leaderboard", "lb", "المتصدرين"], description="لوحة المتصدرين")
    async def top(self, ctx, kind: Literal["xp", "messages", "voice"] = "xp"):
        """لوحة المتصدرين حسب الخبرة/الرسائل/الصوت"""
        col = {"xp": "xp", "messages": "messages", "voice": "voice_secs"}[kind]
        rows = self.bot.db.all(f"SELECT * FROM levels WHERE guild_id=? AND {col}>0 ORDER BY {col} DESC LIMIT 100", (ctx.guild.id,))
        medals = {1: "🥇", 2: "🥈", 3: "🥉"}
        lines = []
        for i, r in enumerate(rows, 1):
            val = {"xp": f"المستوى **{level_from_xp(r['xp'])[0]}** • {fmt_num(r['xp'])} XP",
                   "messages": f"{fmt_num(r['messages'])} رسالة", "voice": fmt_duration(r["voice_secs"])}[kind]
            lines.append(f"{medals.get(i, f'`{i}.`')} <@{r['user_id']}> — {val}")
        await paginate(ctx, build_pages(f"🏆 المتصدرون ({kind})", lines or ["لا توجد بيانات بعد."], 10, WARN_COLOR))

    @commands.command(name="rewards", aliases=["levelroles"], help="عرض رتب المكافآت")
    async def rewards(self, ctx):
        rows = self.bot.db.all("SELECT * FROM level_roles WHERE guild_id=? ORDER BY level", (ctx.guild.id,))
        lines = [f"المستوى **{r['level']}** ← <@&{r['role_id']}>" for r in rows] or ["لا توجد رتب مكافآت."]
        await ctx.send(embed=make_embed("🎁 مكافآت المستويات", "\n".join(lines)))

    @commands.command(name="xpneeded", help="كم تحتاج للوصول لمستوى معين")
    async def xpneeded(self, ctx, level: commands.Range[int, 1, MAX_LEVEL]):
        row = self.get_row(ctx.guild.id, ctx.author.id)
        left = max(0, total_xp_for_level(level) - row["xp"])
        await ctx.send(embed=info_embed(f"تحتاج **{fmt_num(left)} XP** للوصول للمستوى **{level}**"))

    # ----- الإعدادات -----
    @hgroup(name="levelset", aliases=["lvset"], description="إعدادات نظام المستويات")
    @commands.has_permissions(manage_guild=True)
    async def levelset(self, ctx):
        """عرض إعدادات المستويات"""
        await self.ls_status(ctx)

    @levelset.command(name="status", description="عرض الإعدادات")
    @commands.has_permissions(manage_guild=True)
    async def ls_status(self, ctx):
        gid = ctx.guild.id
        e = make_embed("⚙️ إعدادات المستويات", color=EMBED_COLOR)
        e.add_field(name="الحالة", value="🟢" if self.g(gid, "on", True) else "🔴")
        e.add_field(name="XP صوتي", value="🟢" if self.g(gid, "voicexp", True) else "🔴")
        e.add_field(name="المضاعف", value=f"x{self.g(gid, 'mult', 1.0)}")
        e.add_field(name="الكولداون", value=f"{self.g(gid, 'cooldown', 60)}ث")
        e.add_field(name="نطاق XP", value="-".join(map(str, self.g(gid, "range", [15, 25]))))
        e.add_field(name="الإعلان", value=self.g(gid, "announce", "current"))
        e.add_field(name="تراكم الرتب", value="نعم" if self.g(gid, "stack", True) else "لا (الأعلى فقط)")
        await ctx.send(embed=e)

    @levelset.command(name="toggle", description="تشغيل/إيقاف نظام المستويات")
    @commands.has_permissions(manage_guild=True)
    async def ls_toggle(self, ctx):
        v = not self.g(ctx.guild.id, "on", True)
        self.bot.db.set(ctx.guild.id, "lv:on", v)
        await reply_ok(ctx, f"المستويات: **{'مفعلة' if v else 'معطلة'}**")

    @levelset.command(name="voicexp", description="تبديل XP الصوتي")
    @commands.has_permissions(manage_guild=True)
    async def ls_voicexp(self, ctx):
        v = not self.g(ctx.guild.id, "voicexp", True)
        self.bot.db.set(ctx.guild.id, "lv:voicexp", v)
        await reply_ok(ctx, f"XP الصوتي: **{'مفعل' if v else 'معطل'}**")

    @levelset.command(name="announce", description="مكان إعلان اللفل: current/channel/dm/off")
    @commands.has_permissions(manage_guild=True)
    async def ls_announce(self, ctx, mode: Literal["current", "channel", "dm", "off"], channel: Optional[discord.TextChannel] = None):
        self.bot.db.set(ctx.guild.id, "lv:announce", mode)
        if channel:
            self.bot.db.set(ctx.guild.id, "lv:channel", channel.id)
        await reply_ok(ctx, f"الإعلان: **{mode}**")

    @levelset.command(name="message", description="رسالة اللفل ({user} {level} {server})")
    @commands.has_permissions(manage_guild=True)
    async def ls_message(self, ctx, *, text: str):
        self.bot.db.set(ctx.guild.id, "lv:msg", clean_text(text, 500))
        await reply_ok(ctx, "تم الحفظ.")

    @levelset.command(name="multiplier", description="مضاعف الخبرة (0.5 - 5)")
    @commands.has_permissions(manage_guild=True)
    async def ls_mult(self, ctx, value: commands.Range[float, 0.1, 5.0]):
        self.bot.db.set(ctx.guild.id, "lv:mult", float(value))
        await reply_ok(ctx, f"المضاعف: **x{value}**")

    @levelset.command(name="cooldown", description="ثواني الانتظار بين كل XP")
    @commands.has_permissions(manage_guild=True)
    async def ls_cooldown(self, ctx, seconds: commands.Range[int, 5, 600]):
        self.bot.db.set(ctx.guild.id, "lv:cooldown", seconds)
        await reply_ok(ctx, f"الكولداون: **{seconds}** ثانية.")

    @levelset.command(name="xprange", description="الحد الأدنى والأعلى للخبرة لكل رسالة")
    @commands.has_permissions(manage_guild=True)
    async def ls_range(self, ctx, low: commands.Range[int, 1, 200], high: commands.Range[int, 1, 500]):
        if low > high:
            return await reply_err(ctx, "الأدنى أكبر من الأعلى.")
        self.bot.db.set(ctx.guild.id, "lv:range", [low, high])
        await reply_ok(ctx, f"النطاق: **{low}-{high}**")

    @levelset.command(name="stack", description="تبديل تراكم رتب المكافآت")
    @commands.has_permissions(manage_guild=True)
    async def ls_stack(self, ctx):
        v = not self.g(ctx.guild.id, "stack", True)
        self.bot.db.set(ctx.guild.id, "lv:stack", v)
        await reply_ok(ctx, f"التراكم: **{'نعم' if v else 'لا'}**")

    @levelset.command(name="noxpchannel", description="تبديل منع XP في روم")
    @commands.has_permissions(manage_guild=True)
    async def ls_noxpch(self, ctx, channel: discord.TextChannel):
        lst = self.g(ctx.guild.id, "noxp_ch", [])
        lst.remove(channel.id) if channel.id in lst else lst.append(channel.id)
        self.bot.db.set(ctx.guild.id, "lv:noxp_ch", lst)
        await reply_ok(ctx, f"منع XP في {channel.mention}: **{'نعم' if channel.id in lst else 'لا'}**")

    @levelset.command(name="noxprole", description="تبديل منع XP لرتبة")
    @commands.has_permissions(manage_guild=True)
    async def ls_noxprole(self, ctx, role: discord.Role):
        lst = self.g(ctx.guild.id, "noxp_roles", [])
        lst.remove(role.id) if role.id in lst else lst.append(role.id)
        self.bot.db.set(ctx.guild.id, "lv:noxp_roles", lst)
        await reply_ok(ctx, f"منع XP للرتبة **{role.name}**: **{'نعم' if role.id in lst else 'لا'}**")

    @levelset.command(name="addrole", description="رتبة مكافأة عند مستوى معين")
    @commands.has_permissions(manage_roles=True)
    async def ls_addrole(self, ctx, level: commands.Range[int, 1, MAX_LEVEL], role: discord.Role):
        if role >= ctx.guild.me.top_role or role.managed or role.permissions.administrator:
            return await reply_err(ctx, "رتبة غير صالحة (أعلى مني / إدارية / خاصة ببوت).")
        self.bot.db.execute("INSERT OR REPLACE INTO level_roles VALUES(?,?,?)", (ctx.guild.id, level, role.id))
        await reply_ok(ctx, f"المستوى **{level}** ← {role.mention}")

    @levelset.command(name="delrole", description="حذف رتبة مكافأة لمستوى")
    @commands.has_permissions(manage_roles=True)
    async def ls_delrole(self, ctx, level: int):
        cur = self.bot.db.execute("DELETE FROM level_roles WHERE guild_id=? AND level=?", (ctx.guild.id, level))
        await (reply_ok(ctx, "تم الحذف.") if cur.rowcount else reply_err(ctx, "لا توجد رتبة لهذا المستوى."))

    @levelset.command(name="setxp", description="تعيين خبرة عضو")
    @commands.has_permissions(administrator=True)
    async def ls_setxp(self, ctx, member: discord.Member, xp: commands.Range[int, 0, 100000000]):
        row = self.get_row(ctx.guild.id, member.id)
        await self.add_xp(member, xp - row["xp"])
        await reply_ok(ctx, f"خبرة {member.mention} = **{fmt_num(xp)}**")

    @levelset.command(name="addxp", description="إضافة/خصم خبرة لعضو")
    @commands.has_permissions(administrator=True)
    async def ls_addxp(self, ctx, member: discord.Member, amount: commands.Range[int, -10000000, 10000000]):
        await self.add_xp(member, amount, ctx.channel)
        await reply_ok(ctx, f"تم تعديل خبرة {member.mention} بـ **{amount:+,}**")

    @levelset.command(name="setlevel", description="تعيين مستوى عضو")
    @commands.has_permissions(administrator=True)
    async def ls_setlevel(self, ctx, member: discord.Member, level: commands.Range[int, 0, MAX_LEVEL]):
        row = self.get_row(ctx.guild.id, member.id)
        await self.add_xp(member, total_xp_for_level(level) - row["xp"])
        await reply_ok(ctx, f"مستوى {member.mention} = **{level}**")

    @levelset.command(name="reset", description="تصفير مستوى عضو")
    @commands.has_permissions(administrator=True)
    async def ls_reset(self, ctx, member: discord.Member):
        self.bot.db.execute("DELETE FROM levels WHERE guild_id=? AND user_id=?", (ctx.guild.id, member.id))
        await reply_ok(ctx, "تم التصفير.")

    @levelset.command(name="resetall", description="تصفير مستويات كل السيرفر")
    @commands.has_permissions(administrator=True)
    async def ls_resetall(self, ctx):
        if not await confirm(ctx, "سيتم تصفير **كل** المستويات! متأكد؟"):
            return
        self.bot.db.execute("DELETE FROM levels WHERE guild_id=?", (ctx.guild.id,))
        await reply_ok(ctx, "تم تصفير كل المستويات.")


# ═══════════════════════════════════════════════════════════════════════
#  التذاكر (Tickets) — نسخة متطورة
#  أنواع متعددة • مودال • استلام • أولويات • ترانسكريبت HTML • تقييم • إغلاق تلقائي
# ═══════════════════════════════════════════════════════════════════════
TICKET_TYPES_DEFAULT = [
    {"label": "دعم فني", "emoji": "🛠️", "desc": "مشكلة تقنية أو استفسار عن خدمة"},
    {"label": "استفسار عام", "emoji": "❓", "desc": "أي سؤال لديك"},
    {"label": "شكوى / بلاغ", "emoji": "📢", "desc": "الإبلاغ عن عضو أو مشكلة"},
]
PRIORITIES = {"low": ("🟢", "منخفضة"), "normal": ("🟡", "عادية"), "high": ("🟠", "عالية"), "urgent": ("🔴", "عاجلة")}
PrioLit = Literal["low", "normal", "high", "urgent"]


class TicketOpenModal(discord.ui.Modal):
    def __init__(self, cog: "Tickets", idx: int):
        super().__init__(title="فتح تذكرة جديدة", timeout=300)
        self.cog, self.idx = cog, idx
        self.subject = discord.ui.TextInput(label="موضوع التذكرة", max_length=100, placeholder="اكتب عنواناً مختصراً")
        self.details = discord.ui.TextInput(label="التفاصيل", style=discord.TextStyle.paragraph,
                                            required=False, max_length=900, placeholder="اشرح مشكلتك بالتفصيل")
        self.add_item(self.subject)
        self.add_item(self.details)

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.create_ticket(interaction, self.idx, self.subject.value, self.details.value)


class TicketCloseModal(discord.ui.Modal):
    def __init__(self, cog: "Tickets", ticket_id: int):
        super().__init__(title="إغلاق التذكرة", timeout=300)
        self.cog, self.ticket_id = cog, ticket_id
        self.reason = discord.ui.TextInput(label="سبب الإغلاق (اختياري)", required=False, max_length=200)
        self.add_item(self.reason)

    async def on_submit(self, interaction: discord.Interaction):
        row = self.cog.bot.db.one("SELECT * FROM tickets WHERE id=?", (self.ticket_id,))
        if not row or row["status"] != "open":
            return await interaction.response.send_message(embed=err_embed("التذكرة مغلقة بالفعل."), ephemeral=True)
        await interaction.response.send_message(embed=ok_embed("جاري إغلاق التذكرة وحفظ المحادثة..."), ephemeral=True)
        await self.cog.close_ticket(interaction.channel, row, interaction.user, self.reason.value or "بدون سبب")


@register
class Tickets(commands.Cog):
    """نظام تذاكر متكامل"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.active: Dict[int, float] = {}    # channel_id -> آخر تحديث للنشاط في القاعدة
        self.autoclose_loop.start()

    async def cog_load(self):
        for r in self.bot.db.all("SELECT channel_id FROM tickets WHERE status='open'"):
            self.active[r["channel_id"]] = 0

    def cog_unload(self):
        self.autoclose_loop.cancel()

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    def cfg(self, gid, key, default=None):
        return self.bot.db.get(gid, f"tk:{key}", default)

    # ───────────── أدوات ─────────────
    def is_staff(self, member: discord.Member) -> bool:
        p = member.guild_permissions
        if p.administrator or p.manage_guild:
            return True
        support = set(self.cfg(member.guild.id, "support", []))
        return any(r.id in support for r in member.roles)

    def row_by_channel(self, channel_id: int):
        return self.bot.db.one("SELECT * FROM tickets WHERE channel_id=? AND status IN ('open','closed')", (channel_id,))

    def panel_embed(self, row, guild: discord.Guild) -> discord.Embed:
        pe, pn = PRIORITIES.get(row["priority"], PRIORITIES["normal"])
        status = "🟢 مفتوحة" if row["status"] == "open" else "🔒 مغلقة"
        e = make_embed(f"🎫 تذكرة #{row['id']:04d} — {row['category']}", color=OK_COLOR if row["status"] == "open" else ERR_COLOR)
        e.add_field(name="صاحب التذكرة", value=f"<@{row['user_id']}>")
        e.add_field(name="الحالة", value=status)
        e.add_field(name="الأولوية", value=f"{pe} {pn}")
        e.add_field(name="المستلم", value=f"<@{row['claimed_by']}>" if row["claimed_by"] else "— لم تُستلم بعد —")
        e.add_field(name="تاريخ الفتح", value=ts_fmt(row["created"], "f"))
        e.add_field(name="الموضوع", value=truncate(row["subject"] or "-", 1000), inline=False)
        e.set_footer(text=f"Ticket ID: {row['id']}")
        return e

    def control_view(self, row) -> discord.ui.View:
        if row["status"] == "open":
            items = [
                ComponentButton(label="إغلاق", emoji="🔒", style=discord.ButtonStyle.danger, custom_id="tk:close"),
                ComponentButton(label="استلام", emoji="🙋", style=discord.ButtonStyle.success, custom_id="tk:claim"),
                ComponentButton(label="نسخة المحادثة", emoji="📝", style=discord.ButtonStyle.secondary, custom_id="tk:transcript"),
                ComponentSelect(custom_id="tk:prio", placeholder="تغيير الأولوية (للطاقم)", options=[
                    discord.SelectOption(label=n, value=k, emoji=e) for k, (e, n) in PRIORITIES.items()], row=1),
            ]
        else:
            items = [
                ComponentButton(label="إعادة فتح", emoji="🔓", style=discord.ButtonStyle.success, custom_id="tk:reopen"),
                ComponentButton(label="حذف التذكرة", emoji="🗑️", style=discord.ButtonStyle.danger, custom_id="tk:delete"),
                ComponentButton(label="نسخة المحادثة", emoji="📝", style=discord.ButtonStyle.secondary, custom_id="tk:transcript"),
            ]
        return component_view(*items)

    async def refresh_panel(self, channel: discord.TextChannel, row, message: Optional[discord.Message] = None):
        row = self.bot.db.one("SELECT * FROM tickets WHERE id=?", (row["id"],))
        msg = message
        if msg is None:
            async for m in channel.history(limit=15, oldest_first=True):
                if m.author.id == self.bot.user.id and m.embeds and (m.embeds[0].footer.text or "") == f"Ticket ID: {row['id']}":
                    msg = m
                    break
        if msg:
            try:
                await msg.edit(embed=self.panel_embed(row, channel.guild), view=self.control_view(row))
            except discord.HTTPException:
                pass

    async def build_transcript(self, channel: discord.TextChannel, row) -> Tuple[io.BytesIO, int]:
        msgs = [m async for m in channel.history(limit=2000, oldest_first=True)]
        blocks = []
        for m in msgs:
            body = html.escape(m.content).replace("\n", "<br>")
            for a in m.attachments:
                body += f'<div><a href="{html.escape(a.url)}">📎 {html.escape(a.filename)}</a></div>'
            for em in m.embeds:
                body += f'<div class="emb"><b>{html.escape(em.title or "")}</b> {html.escape(em.description or "")}</div>'
            blocks.append(
                f'<div class="m"><img src="{m.author.display_avatar.url}"><div><b>{html.escape(m.author.display_name)}</b> '
                f'<span>{m.created_at:%Y-%m-%d %H:%M} UTC</span><div>{body}</div></div></div>')
        doc = (
            "<!doctype html><html dir='rtl' lang='ar'><head><meta charset='utf-8'>"
            f"<title>Ticket #{row['id']}</title><style>body{{background:#313338;color:#dbdee1;font-family:sans-serif;padding:20px}}"
            ".m{display:flex;gap:10px;margin:10px 0}.m img{width:40px;height:40px;border-radius:50%}"
            ".m span{color:#949ba4;font-size:12px}.emb{border-right:4px solid #5865f2;padding:6px 10px;background:#2b2d31;margin-top:4px}"
            "a{color:#00a8fc}</style></head><body>"
            f"<h2>🎫 Ticket #{row['id']:04d} — {html.escape(row['category'] or '')}</h2>"
            f"<p>{html.escape(channel.guild.name)} • {len(msgs)} messages</p><hr>{''.join(blocks)}</body></html>")
        return io.BytesIO(doc.encode("utf-8")), len(msgs)

    # ───────────── إنشاء/إغلاق ─────────────
    async def create_ticket(self, it: discord.Interaction, idx: int, subject: str, details: str = ""):
        guild, user, db = it.guild, it.user, self.bot.db
        if not it.response.is_done():
            await it.response.defer(ephemeral=True)
        gid = guild.id
        if user.id in self.cfg(gid, "banned", []):
            return await it.followup.send(embed=err_embed("أنت محظور من فتح التذاكر."), ephemeral=True)
        mx = self.cfg(gid, "max", 1)
        existing = db.all("SELECT channel_id FROM tickets WHERE guild_id=? AND user_id=? AND status='open'", (gid, user.id))
        if len(existing) >= mx:
            ch = " ".join(f"<#{r['channel_id']}>" for r in existing)
            return await it.followup.send(embed=err_embed(f"لديك تذاكر مفتوحة بالفعل ({mx} حد أقصى): {ch}"), ephemeral=True)
        types = self.cfg(gid, "types", TICKET_TYPES_DEFAULT)
        t = types[idx] if 0 <= idx < len(types) else types[0]
        num = db.one("SELECT COUNT(*)+1 c FROM tickets WHERE guild_id=?", (gid,))["c"]
        support = [guild.get_role(r) for r in self.cfg(gid, "support", [])]
        support = [r for r in support if r]
        ow = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            user: discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True, read_message_history=True, embed_links=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, manage_messages=True,
                                                  embed_links=True, attach_files=True, read_message_history=True),
        }
        for r in support:
            ow[r] = discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True, manage_messages=True, read_message_history=True)
        category = guild.get_channel(self.cfg(gid, "category", 0))
        safe = re.sub(r"[^a-z0-9\u0600-\u06FF_-]", "", user.name.lower())[:14] or "user"
        try:
            channel = await guild.create_text_channel(
                f"ticket-{num:04d}-{safe}", category=category if isinstance(category, discord.CategoryChannel) else None,
                overwrites=ow, topic=f"تذكرة #{num} | {user} | ID:{user.id}", reason=f"Ticket by {user}")
        except discord.HTTPException as exc:
            log.warning("ticket create failed: %s", exc)
            return await it.followup.send(embed=err_embed("تعذر إنشاء الروم. تأكد من صلاحياتي (Manage Channels) وحد الرومات."), ephemeral=True)
        full_subject = subject.strip() + (f"\n{details.strip()}" if details and details.strip() else "")
        cur = db.execute(
            "INSERT INTO tickets(guild_id,channel_id,user_id,category,subject,created,last_activity) VALUES(?,?,?,?,?,?,?)",
            (gid, channel.id, user.id, f"{t.get('emoji', '')} {t['label']}".strip(), full_subject[:1500], time.time(), time.time()))
        row = db.one("SELECT * FROM tickets WHERE id=?", (cur.lastrowid,))
        self.active[channel.id] = 0
        welcome = self.cfg(gid, "welcome", "أهلاً {user}! سيقوم الطاقم بالرد عليك قريباً. يرجى شرح مشكلتك بوضوح.")
        pings = " ".join(r.mention for r in support) if self.cfg(gid, "ping", True) else ""
        await channel.send(content=f"{user.mention} {pings}".strip(), embed=self.panel_embed(row, guild), view=self.control_view(row),
                           allowed_mentions=discord.AllowedMentions(users=True, roles=support))
        await channel.send(embed=make_embed("", welcome.replace("{user}", user.mention).replace("{server}", guild.name), EMBED_COLOR))
        await it.followup.send(embed=ok_embed(f"تم فتح تذكرتك: {channel.mention}"), ephemeral=True)
        await send_log(self.bot, guild, "tk:tk_log", make_embed(
            "🎫 تذكرة جديدة", f"#{row['id']:04d} — {channel.mention}\nبواسطة {user.mention}\nالنوع: {row['category']}", OK_COLOR))

    async def close_ticket(self, channel, row, closer, reason: str):
        db, guild = self.bot.db, channel.guild
        if row["status"] != "open":
            return
        db.execute("UPDATE tickets SET status='closed', closed=? WHERE id=?", (time.time(), row["id"]))
        self.active.pop(channel.id, None)
        row = db.one("SELECT * FROM tickets WHERE id=?", (row["id"],))
        file_bytes, count = await self.build_transcript(channel, row)
        data = file_bytes.getvalue()
        fname = f"ticket-{row['id']:04d}.html"
        user = guild.get_member(row["user_id"])
        if user is None:
            try:
                user = await self.bot.fetch_user(row["user_id"])
            except discord.HTTPException:
                user = None
        summary = make_embed(f"📕 تذكرة #{row['id']:04d} أُغلقت", color=ERR_COLOR, timestamp=now_utc())
        summary.add_field(name="صاحب التذكرة", value=f"<@{row['user_id']}>").add_field(name="أغلقها", value=closer.mention)
        summary.add_field(name="المستلم", value=f"<@{row['claimed_by']}>" if row["claimed_by"] else "-")
        summary.add_field(name="الرسائل", value=str(count)).add_field(name="المدة", value=fmt_duration(time.time() - row["created"]))
        summary.add_field(name="السبب", value=truncate(reason, 300), inline=False)
        log_ch = guild.get_channel(self.cfg(guild.id, "tk_log", 0))
        if log_ch:
            try:
                await log_ch.send(embed=summary, file=discord.File(io.BytesIO(data), filename=fname))
            except discord.HTTPException:
                pass
        if self.cfg(guild.id, "dm_transcript", True) and user:
            rate_view = None
            if self.cfg(guild.id, "rating", True):
                rate_view = component_view(*[
                    ComponentButton(label=str(n), emoji="⭐", style=discord.ButtonStyle.secondary, custom_id=f"tk:rate:{row['id']}:{n}")
                    for n in range(1, 6)])
            dm = make_embed(f"🎫 تذكرتك في {guild.name} أُغلقت", f"السبب: {truncate(reason, 300)}\nنرجو تقييم الخدمة بالأسفل 👇" if rate_view else f"السبب: {truncate(reason, 300)}", EMBED_COLOR)
            await try_dm(user, embed=dm, file=discord.File(io.BytesIO(data), filename=fname), **({"view": rate_view} if rate_view else {}))
        # أرشفة الروم
        try:
            owner = guild.get_member(row["user_id"])
            if owner:
                await channel.set_permissions(owner, overwrite=None)
            closed_cat = guild.get_channel(self.cfg(guild.id, "closed_category", 0))
            kwargs = {"name": f"closed-{row['id']:04d}"}
            if isinstance(closed_cat, discord.CategoryChannel):
                kwargs["category"] = closed_cat
            await channel.edit(**kwargs)
        except discord.HTTPException:
            pass
        await channel.send(embed=make_embed("🔒 تم إغلاق التذكرة", f"بواسطة {closer.mention}\nالسبب: {truncate(reason, 300)}\n\n"
                                            "يمكن للطاقم **إعادة فتحها** أو **حذفها** من الأزرار.", ERR_COLOR),
                           view=self.control_view(row))
        await self.refresh_panel(channel, row)

    # ───────────── معالج التفاعلات (يعمل بعد إعادة التشغيل) ─────────────
    @commands.Cog.listener()
    async def on_interaction(self, it: discord.Interaction):
        if it.type != discord.InteractionType.component:
            return
        cid = (it.data or {}).get("custom_id", "")
        if not cid.startswith("tk:"):
            return
        try:
            await self.handle(it, cid)
        except Exception:
            log.exception("ticket interaction error")
            try:
                msg = err_embed("حدث خطأ أثناء تنفيذ العملية.")
                if it.response.is_done():
                    await it.followup.send(embed=msg, ephemeral=True)
                else:
                    await it.response.send_message(embed=msg, ephemeral=True)
            except discord.HTTPException:
                pass

    async def handle(self, it: discord.Interaction, cid: str):
        parts = cid.split(":")
        action = parts[1]
        if action == "rate":
            return await self.on_rate(it, int(parts[2]), int(parts[3]))
        if not it.guild:
            return
        send = it.response.send_message
        if action == "open":
            values = (it.data or {}).get("values")
            idx = int(values[0]) if values else 0
            if it.user.id in self.cfg(it.guild.id, "banned", []):
                return await send(embed=err_embed("أنت محظور من فتح التذاكر."), ephemeral=True)
            if self.cfg(it.guild.id, "modal", True):
                return await it.response.send_modal(TicketOpenModal(self, idx))
            types = self.cfg(it.guild.id, "types", TICKET_TYPES_DEFAULT)
            return await self.create_ticket(it, idx, types[idx]["label"] if idx < len(types) else "تذكرة", "")
        row = self.row_by_channel(it.channel_id)
        if not row:
            return await send(embed=err_embed("هذه ليست قناة تذكرة."), ephemeral=True)
        staff = self.is_staff(it.user)
        owner = it.user.id == row["user_id"]
        if action == "close":
            if not (staff or owner):
                return await send(embed=err_embed("لا تملك صلاحية."), ephemeral=True)
            if row["status"] != "open":
                return await send(embed=err_embed("التذكرة مغلقة بالفعل."), ephemeral=True)
            return await it.response.send_modal(TicketCloseModal(self, row["id"]))
        if action == "claim":
            if not staff:
                return await send(embed=err_embed("للطاقم فقط."), ephemeral=True)
            if row["claimed_by"]:
                return await send(embed=err_embed(f"التذكرة مستلمة من <@{row['claimed_by']}>"), ephemeral=True)
            self.bot.db.execute("UPDATE tickets SET claimed_by=? WHERE id=?", (it.user.id, row["id"]))
            await send(embed=ok_embed(f"{it.user.mention} استلم هذه التذكرة 🙋"))
            return await self.refresh_panel(it.channel, row, it.message)
        if action == "prio":
            if not staff:
                return await send(embed=err_embed("للطاقم فقط."), ephemeral=True)
            val = (it.data.get("values") or ["normal"])[0]
            if val not in PRIORITIES:
                return
            self.bot.db.execute("UPDATE tickets SET priority=? WHERE id=?", (val, row["id"]))
            await send(embed=ok_embed(f"الأولوية: {PRIORITIES[val][0]} **{PRIORITIES[val][1]}**"))
            return await self.refresh_panel(it.channel, row)
        if action == "transcript":
            if not (staff or owner):
                return await send(embed=err_embed("لا تملك صلاحية."), ephemeral=True)
            await it.response.defer(ephemeral=True)
            data, n = await self.build_transcript(it.channel, row)
            return await it.followup.send(f"📝 نسخة المحادثة ({n} رسالة)", file=discord.File(data, filename=f"ticket-{row['id']:04d}.html"), ephemeral=True)
        if action == "reopen":
            if not staff:
                return await send(embed=err_embed("للطاقم فقط."), ephemeral=True)
            if row["status"] != "closed":
                return await send(embed=err_embed("التذكرة مفتوحة."), ephemeral=True)
            await it.response.defer()
            await self.reopen(it.channel, row, it.user)
            return await it.followup.send(embed=ok_embed(f"{it.user.mention} أعاد فتح التذكرة 🔓"))
        if action == "delete":
            if not staff:
                return await send(embed=err_embed("للطاقم فقط."), ephemeral=True)
            await send(embed=warn_embed("🗑️ سيتم حذف هذه التذكرة بعد 5 ثوانٍ..."))
            self.bot.db.execute("UPDATE tickets SET status='deleted' WHERE id=?", (row["id"],))
            await asyncio.sleep(5)
            await it.channel.delete(reason=f"Ticket deleted by {it.user}")

    async def reopen(self, channel, row, by):
        guild = channel.guild
        self.bot.db.execute("UPDATE tickets SET status='open', closed=NULL, last_activity=? WHERE id=?", (time.time(), row["id"]))
        self.active[channel.id] = 0
        owner = guild.get_member(row["user_id"])
        try:
            if owner:
                await channel.set_permissions(owner, overwrite=discord.PermissionOverwrite(
                    view_channel=True, send_messages=True, attach_files=True, read_message_history=True))
            kw = {"name": f"ticket-{row['id']:04d}"}
            cat = guild.get_channel(self.cfg(guild.id, "category", 0))
            if isinstance(cat, discord.CategoryChannel):
                kw["category"] = cat
            await channel.edit(**kw)
        except discord.HTTPException:
            pass
        await self.refresh_panel(channel, row)

    async def on_rate(self, it: discord.Interaction, ticket_id: int, stars: int):
        row = self.bot.db.one("SELECT * FROM tickets WHERE id=?", (ticket_id,))
        if not row or row["user_id"] != it.user.id or not 1 <= stars <= 5:
            return await it.response.send_message(embed=err_embed("لا يمكنك تقييم هذه التذكرة."), ephemeral=True)
        self.bot.db.execute("UPDATE tickets SET rating=? WHERE id=?", (stars, ticket_id))
        await it.response.edit_message(embed=make_embed("شكراً لتقييمك! 💙", f"قيّمت الخدمة بـ {'⭐' * stars}", OK_COLOR), view=None, attachments=[])
        guild = self.bot.get_guild(row["guild_id"])
        if guild:
            await send_log(self.bot, guild, "tk:tk_log", info_embed(f"تقييم التذكرة #{ticket_id:04d} من <@{it.user.id}>: {'⭐' * stars}", "⭐ تقييم"))

    # ───────────── نشاط التذاكر + الإغلاق التلقائي ─────────────
    @commands.Cog.listener()
    async def on_message(self, m: discord.Message):
        if m.author.bot or not m.guild or m.channel.id not in self.active:
            return
        now = time.time()
        if now - self.active[m.channel.id] > 30:
            self.active[m.channel.id] = now
            self.bot.db.execute("UPDATE tickets SET last_activity=? WHERE channel_id=?", (now, m.channel.id))

    @tasks.loop(minutes=10)
    async def autoclose_loop(self):
        for guild in self.bot.guilds:
            hours = self.cfg(guild.id, "autoclose", 0)
            if not hours:
                continue
            rows = self.bot.db.all("SELECT * FROM tickets WHERE guild_id=? AND status='open' AND last_activity<?",
                                   (guild.id, time.time() - hours * 3600))
            for r in rows:
                ch = guild.get_channel(r["channel_id"])
                if ch:
                    try:
                        await self.close_ticket(ch, r, self.bot.user, f"إغلاق تلقائي لعدم النشاط ({hours} ساعة)")
                    except Exception as exc:
                        log.warning("autoclose failed: %s", exc)

    @autoclose_loop.before_loop
    async def _before(self):
        await self.bot.wait_until_ready()

    # ───────────── الأوامر: ticket ─────────────
    def _need_ticket(self, ctx):
        row = self.row_by_channel(ctx.channel.id)
        if not row:
            raise commands.CheckFailure("هذا الأمر يعمل داخل قناة تذكرة فقط.")
        return row

    @hgroup(name="ticket", aliases=["tk", "تذكرة"], description="نظام التذاكر")
    async def ticket(self, ctx):
        """أوامر التذاكر"""
        await ctx.send(embed=make_embed("🎫 نظام التذاكر", (
            f"`{ctx.clean_prefix}ticket setup` — إعداد تلقائي كامل\n`{ctx.clean_prefix}ticket panel` — إرسال لوحة التذاكر\n"
            f"`{ctx.clean_prefix}ticketset` — كل الإعدادات\n"
            "داخل التذكرة: `close` `claim` `add` `remove` `rename` `priority` `transfer` `transcript` `info`")))

    @ticket.command(name="setup", description="إعداد التذاكر تلقائياً (كاتيجوري + لوج + رتبة دعم + لوحة)")
    @commands.has_permissions(administrator=True)
    @commands.bot_has_permissions(manage_channels=True, manage_roles=True)
    async def t_setup(self, ctx, support_role: Optional[discord.Role] = None):
        if ctx.interaction:
            await ctx.defer()
        g = ctx.guild
        role = support_role or await g.create_role(name="طاقم الدعم", color=discord.Color.blue(), reason="ticket setup")
        hidden = {g.default_role: discord.PermissionOverwrite(view_channel=False), role: discord.PermissionOverwrite(view_channel=True),
                  g.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)}
        cat = await g.create_category("🎫 التذاكر", overwrites=hidden)
        closed = await g.create_category("🔒 التذاكر المغلقة", overwrites=hidden)
        logch = await g.create_text_channel("ticket-logs", overwrites=hidden)
        panel = await g.create_text_channel("افتح-تذكرة", overwrites={
            g.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False, read_message_history=True),
            g.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True)})
        db = self.bot.db
        db.set(g.id, "tk:category", cat.id)
        db.set(g.id, "tk:closed_category", closed.id)
        db.set(g.id, "tk:tk_log", logch.id)
        db.set(g.id, "tk:support", [role.id])
        await self.send_panel(panel)
        await reply_ok(ctx, f"تم الإعداد!\nاللوحة: {panel.mention}\nاللوج: {logch.mention}\nرتبة الدعم: {role.mention}")

    async def send_panel(self, channel: discord.TextChannel):
        gid = channel.guild.id
        types = self.cfg(gid, "types", TICKET_TYPES_DEFAULT)
        title = self.cfg(gid, "panel_title", "🎫 مركز الدعم")
        desc = self.cfg(gid, "panel_desc", "هل تحتاج مساعدة؟ اختر نوع التذكرة من القائمة بالأسفل وسيتواصل معك الطاقم.\n\n"
                                          "⏱️ نرد عادةً خلال وقت قصير.\n⚠️ يرجى عدم فتح تذاكر مزعجة.")
        e = make_embed(title, desc, EMBED_COLOR)
        e.set_footer(text=channel.guild.name, icon_url=channel.guild.icon.url if channel.guild.icon else None)
        if len(types) == 1:
            view = component_view(ComponentButton(label=types[0]["label"][:80], emoji=types[0].get("emoji") or "🎫",
                                                  style=discord.ButtonStyle.primary, custom_id="tk:open"))
        else:
            opts = [discord.SelectOption(label=t["label"][:100], value=str(i), emoji=t.get("emoji") or None,
                                         description=(t.get("desc") or None)) for i, t in enumerate(types[:25])]
            view = component_view(ComponentSelect(custom_id="tk:open", placeholder="📩 اختر نوع التذكرة...", options=opts))
        await channel.send(embed=e, view=view)

    @ticket.command(name="panel", description="إرسال لوحة فتح التذاكر في روم")
    @commands.has_permissions(manage_guild=True)
    async def t_panel(self, ctx, channel: Optional[discord.TextChannel] = None):
        channel = channel or ctx.channel
        await self.send_panel(channel)
        await reply_ok(ctx, f"تم إرسال اللوحة في {channel.mention}")

    @ticket.command(name="close", description="إغلاق التذكرة الحالية")
    async def t_close(self, ctx, *, reason: str = "بدون سبب"):
        row = self._need_ticket(ctx)
        if not (self.is_staff(ctx.author) or ctx.author.id == row["user_id"]):
            return await reply_err(ctx, "لا تملك صلاحية.")
        if row["status"] != "open":
            return await reply_err(ctx, "التذكرة مغلقة بالفعل.")
        await reply_ok(ctx, "جاري إغلاق التذكرة...")
        await self.close_ticket(ctx.channel, row, ctx.author, reason)

    @ticket.command(name="claim", description="استلام التذكرة")
    async def t_claim(self, ctx):
        row = self._need_ticket(ctx)
        if not self.is_staff(ctx.author):
            return await reply_err(ctx, "للطاقم فقط.")
        if row["claimed_by"]:
            return await reply_err(ctx, f"مستلمة من <@{row['claimed_by']}>")
        self.bot.db.execute("UPDATE tickets SET claimed_by=? WHERE id=?", (ctx.author.id, row["id"]))
        await reply_ok(ctx, f"{ctx.author.mention} استلم التذكرة 🙋")
        await self.refresh_panel(ctx.channel, row)

    @ticket.command(name="unclaim", description="التخلي عن استلام التذكرة")
    async def t_unclaim(self, ctx):
        row = self._need_ticket(ctx)
        if not self.is_staff(ctx.author):
            return await reply_err(ctx, "للطاقم فقط.")
        self.bot.db.execute("UPDATE tickets SET claimed_by=0 WHERE id=?", (row["id"],))
        await reply_ok(ctx, "تم التخلي عن التذكرة.")
        await self.refresh_panel(ctx.channel, row)

    @ticket.command(name="add", description="إضافة عضو للتذكرة")
    async def t_add(self, ctx, member: discord.Member):
        self._need_ticket(ctx)
        if not self.is_staff(ctx.author):
            return await reply_err(ctx, "للطاقم فقط.")
        await ctx.channel.set_permissions(member, view_channel=True, send_messages=True, read_message_history=True, attach_files=True)
        await reply_ok(ctx, f"تمت إضافة {member.mention}")

    @ticket.command(name="remove", description="إزالة عضو من التذكرة")
    async def t_remove(self, ctx, member: discord.Member):
        row = self._need_ticket(ctx)
        if not self.is_staff(ctx.author):
            return await reply_err(ctx, "للطاقم فقط.")
        if member.id == row["user_id"]:
            return await reply_err(ctx, "لا يمكن إزالة صاحب التذكرة (أغلقها بدلاً من ذلك).")
        await ctx.channel.set_permissions(member, overwrite=None)
        await reply_ok(ctx, f"تمت إزالة {member.mention}")

    @ticket.command(name="rename", description="تغيير اسم قناة التذكرة")
    async def t_rename(self, ctx, *, name: str):
        self._need_ticket(ctx)
        if not self.is_staff(ctx.author):
            return await reply_err(ctx, "للطاقم فقط.")
        await ctx.channel.edit(name=name[:90])
        await reply_ok(ctx, "تم تغيير الاسم.")

    @ticket.command(name="priority", description="تحديد أولوية التذكرة")
    async def t_priority(self, ctx, level: PrioLit):
        row = self._need_ticket(ctx)
        if not self.is_staff(ctx.author):
            return await reply_err(ctx, "للطاقم فقط.")
        self.bot.db.execute("UPDATE tickets SET priority=? WHERE id=?", (level, row["id"]))
        await reply_ok(ctx, f"الأولوية: {PRIORITIES[level][0]} **{PRIORITIES[level][1]}**")
        await self.refresh_panel(ctx.channel, row)

    @ticket.command(name="transfer", description="تحويل التذكرة لعضو آخر من الطاقم")
    async def t_transfer(self, ctx, member: discord.Member):
        row = self._need_ticket(ctx)
        if not self.is_staff(ctx.author) or not self.is_staff(member):
            return await reply_err(ctx, "يجب أن يكون الطرفان من الطاقم.")
        self.bot.db.execute("UPDATE tickets SET claimed_by=? WHERE id=?", (member.id, row["id"]))
        await ctx.channel.send(f"🔁 {member.mention} تم تحويل التذكرة إليك من {ctx.author.mention}",
                               allowed_mentions=discord.AllowedMentions(users=True))
        await self.refresh_panel(ctx.channel, row)

    @ticket.command(name="reopen", description="إعادة فتح تذكرة مغلقة")
    async def t_reopen(self, ctx):
        row = self._need_ticket(ctx)
        if not self.is_staff(ctx.author):
            return await reply_err(ctx, "للطاقم فقط.")
        if row["status"] != "closed":
            return await reply_err(ctx, "التذكرة مفتوحة.")
        await self.reopen(ctx.channel, row, ctx.author)
        await reply_ok(ctx, "تمت إعادة فتح التذكرة 🔓")

    @ticket.command(name="transcript", description="الحصول على نسخة HTML من المحادثة")
    async def t_transcript(self, ctx):
        row = self._need_ticket(ctx)
        if not (self.is_staff(ctx.author) or ctx.author.id == row["user_id"]):
            return await reply_err(ctx, "لا تملك صلاحية.")
        data, n = await self.build_transcript(ctx.channel, row)
        await ctx.send(f"📝 {n} رسالة", file=discord.File(data, filename=f"ticket-{row['id']:04d}.html"))

    @ticket.command(name="info", description="معلومات التذكرة الحالية")
    async def t_info(self, ctx):
        row = self._need_ticket(ctx)
        await ctx.send(embed=self.panel_embed(row, ctx.guild))

    @ticket.command(name="list", description="عرض التذاكر المفتوحة (للطاقم)")
    async def t_list(self, ctx):
        if not self.is_staff(ctx.author):
            return await reply_err(ctx, "للطاقم فقط.")
        rows = self.bot.db.all("SELECT * FROM tickets WHERE guild_id=? AND status='open' ORDER BY id DESC", (ctx.guild.id,))
        lines = [f"{PRIORITIES.get(r['priority'], PRIORITIES['normal'])[0]} <#{r['channel_id']}> — <@{r['user_id']}> — "
                 f"{'🙋 <@%d>' % r['claimed_by'] if r['claimed_by'] else 'غير مستلمة'}" for r in rows]
        await paginate(ctx, build_pages(f"🎫 التذاكر المفتوحة ({len(rows)})", lines or ["لا توجد تذاكر مفتوحة 🎉"], 10))

    @ticket.command(name="stats", description="إحصائيات التذاكر")
    async def t_stats(self, ctx):
        if not self.is_staff(ctx.author):
            return await reply_err(ctx, "للطاقم فقط.")
        db, gid = self.bot.db, ctx.guild.id
        total = db.one("SELECT COUNT(*) c FROM tickets WHERE guild_id=?", (gid,))["c"]
        open_ = db.one("SELECT COUNT(*) c FROM tickets WHERE guild_id=? AND status='open'", (gid,))["c"]
        avg = db.one("SELECT AVG(rating) a, COUNT(rating) n FROM tickets WHERE guild_id=? AND rating>0", (gid,))
        top = db.all("SELECT claimed_by, COUNT(*) c FROM tickets WHERE guild_id=? AND claimed_by>0 GROUP BY claimed_by ORDER BY c DESC LIMIT 5", (gid,))
        e = make_embed("📊 إحصائيات التذاكر", color=EMBED_COLOR)
        e.add_field(name="الإجمالي", value=str(total)).add_field(name="المفتوحة", value=str(open_))
        e.add_field(name="متوسط التقييم", value=f"{avg['a']:.2f} ⭐ ({avg['n']})" if avg["n"] else "لا تقييمات")
        e.add_field(name="أنشط الطاقم", value="\n".join(f"<@{r['claimed_by']}> — {r['c']}" for r in top) or "-", inline=False)
        await ctx.send(embed=e)

    # ───────────── الأوامر: ticketset ─────────────
    @hgroup(name="ticketset", aliases=["tkset"], description="إعدادات نظام التذاكر")
    @commands.has_permissions(manage_guild=True)
    async def ticketset(self, ctx):
        """عرض إعدادات التذاكر"""
        await self.ts_status(ctx)

    @ticketset.command(name="status", description="عرض الإعدادات")
    @commands.has_permissions(manage_guild=True)
    async def ts_status(self, ctx):
        g = ctx.guild.id
        ch = lambda k: f"<#{self.cfg(g, k)}>" if self.cfg(g, k) else "❌"  # noqa: E731
        types = self.cfg(g, "types", TICKET_TYPES_DEFAULT)
        e = make_embed("⚙️ إعدادات التذاكر", color=EMBED_COLOR)
        e.add_field(name="الكاتيجوري", value=ch("category")).add_field(name="المغلقة", value=ch("closed_category"))
        e.add_field(name="اللوج", value=ch("tk_log"))
        e.add_field(name="رتب الدعم", value=" ".join(f"<@&{r}>" for r in self.cfg(g, "support", [])) or "❌")
        e.add_field(name="الحد لكل عضو", value=str(self.cfg(g, "max", 1)))
        e.add_field(name="مودال", value="نعم" if self.cfg(g, "modal", True) else "لا")
        e.add_field(name="إغلاق تلقائي", value=f"{self.cfg(g, 'autoclose', 0)} ساعة" if self.cfg(g, "autoclose", 0) else "معطل")
        e.add_field(name="نسخة بالخاص", value="نعم" if self.cfg(g, "dm_transcript", True) else "لا")
        e.add_field(name="تقييم", value="نعم" if self.cfg(g, "rating", True) else "لا")
        e.add_field(name="الأنواع", value="\n".join(f"{t.get('emoji', '')} {t['label']}" for t in types), inline=False)
        await ctx.send(embed=e)

    @ticketset.command(name="category", description="كاتيجوري التذاكر المفتوحة")
    @commands.has_permissions(manage_guild=True)
    async def ts_category(self, ctx, category: discord.CategoryChannel):
        self.bot.db.set(ctx.guild.id, "tk:category", category.id)
        await reply_ok(ctx, f"تم: **{category.name}**")

    @ticketset.command(name="closedcategory", description="كاتيجوري التذاكر المغلقة")
    @commands.has_permissions(manage_guild=True)
    async def ts_closedcat(self, ctx, category: discord.CategoryChannel):
        self.bot.db.set(ctx.guild.id, "tk:closed_category", category.id)
        await reply_ok(ctx, f"تم: **{category.name}**")

    @ticketset.command(name="supportrole", description="تبديل رتبة دعم")
    @commands.has_permissions(manage_guild=True)
    async def ts_support(self, ctx, role: discord.Role):
        lst = self.cfg(ctx.guild.id, "support", [])
        lst.remove(role.id) if role.id in lst else lst.append(role.id)
        self.bot.db.set(ctx.guild.id, "tk:support", lst[:10])
        await reply_ok(ctx, f"{role.mention}: **{'مضافة' if role.id in lst else 'محذوفة'}**")

    @ticketset.command(name="log", description="روم لوج التذاكر والترانسكريبت")
    @commands.has_permissions(manage_guild=True)
    async def ts_log(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "tk:tk_log", channel.id)
        await reply_ok(ctx, f"اللوج: {channel.mention}")

    @ticketset.command(name="max", description="أقصى تذاكر مفتوحة للعضو")
    @commands.has_permissions(manage_guild=True)
    async def ts_max(self, ctx, amount: commands.Range[int, 1, 10]):
        self.bot.db.set(ctx.guild.id, "tk:max", amount)
        await reply_ok(ctx, f"الحد: **{amount}**")

    @ticketset.command(name="welcome", description="رسالة الترحيب داخل التذكرة ({user} {server})")
    @commands.has_permissions(manage_guild=True)
    async def ts_welcome(self, ctx, *, text: str):
        self.bot.db.set(ctx.guild.id, "tk:welcome", clean_text(text, 1000))
        await reply_ok(ctx, "تم الحفظ.")

    @ticketset.command(name="paneltext", description="عنوان ووصف اللوحة: العنوان | الوصف")
    @commands.has_permissions(manage_guild=True)
    async def ts_paneltext(self, ctx, *, text: str):
        title, _, desc = text.partition("|")
        self.bot.db.set(ctx.guild.id, "tk:panel_title", title.strip()[:200])
        if desc.strip():
            self.bot.db.set(ctx.guild.id, "tk:panel_desc", clean_text(desc.strip(), 1800))
        await reply_ok(ctx, "تم الحفظ. أعد إرسال اللوحة بـ `ticket panel`")

    @ticketset.command(name="autoclose", description="إغلاق تلقائي بعد ساعات من الصمت (0 = معطل)")
    @commands.has_permissions(manage_guild=True)
    async def ts_autoclose(self, ctx, hours: commands.Range[int, 0, 720]):
        self.bot.db.set(ctx.guild.id, "tk:autoclose", hours)
        await reply_ok(ctx, f"الإغلاق التلقائي: **{hours}** ساعة" if hours else "تم التعطيل.")

    async def _toggle(self, ctx, key, default, label):
        v = not self.cfg(ctx.guild.id, key, default)
        self.bot.db.set(ctx.guild.id, f"tk:{key}", v)
        await reply_ok(ctx, f"{label}: **{'مفعل' if v else 'معطل'}**")

    @ticketset.command(name="modal", description="تبديل نافذة سؤال الموضوع عند الفتح")
    @commands.has_permissions(manage_guild=True)
    async def ts_modal(self, ctx):
        await self._toggle(ctx, "modal", True, "نافذة الموضوع")

    @ticketset.command(name="dmtranscript", description="تبديل إرسال نسخة المحادثة لصاحب التذكرة")
    @commands.has_permissions(manage_guild=True)
    async def ts_dm(self, ctx):
        await self._toggle(ctx, "dm_transcript", True, "نسخة بالخاص")

    @ticketset.command(name="rating", description="تبديل نظام التقييم بالنجوم")
    @commands.has_permissions(manage_guild=True)
    async def ts_rating(self, ctx):
        await self._toggle(ctx, "rating", True, "التقييم")

    @ticketset.command(name="ping", description="تبديل منشن الدعم عند فتح تذكرة")
    @commands.has_permissions(manage_guild=True)
    async def ts_ping(self, ctx):
        await self._toggle(ctx, "ping", True, "منشن الدعم")

    @ticketset.command(name="addtype", description="إضافة نوع تذكرة: الاسم | إيموجي | وصف")
    @commands.has_permissions(manage_guild=True)
    async def ts_addtype(self, ctx, *, spec: str):
        bits = [b.strip() for b in spec.split("|")]
        types = list(self.cfg(ctx.guild.id, "types", TICKET_TYPES_DEFAULT))
        if len(types) >= 25:
            return await reply_err(ctx, "الحد الأقصى 25 نوع.")
        types.append({"label": bits[0][:80], "emoji": bits[1] if len(bits) > 1 else "🎫", "desc": (bits[2] if len(bits) > 2 else "")[:100]})
        self.bot.db.set(ctx.guild.id, "tk:types", types)
        await reply_ok(ctx, "تمت الإضافة. أعد إرسال اللوحة.")

    @ticketset.command(name="deltype", description="حذف نوع تذكرة بالاسم")
    @commands.has_permissions(manage_guild=True)
    async def ts_deltype(self, ctx, *, label: str):
        types = [t for t in self.cfg(ctx.guild.id, "types", TICKET_TYPES_DEFAULT) if t["label"].lower() != label.lower()]
        if not types:
            return await reply_err(ctx, "يجب أن يبقى نوع واحد على الأقل.")
        self.bot.db.set(ctx.guild.id, "tk:types", types)
        await reply_ok(ctx, "تم الحذف. أعد إرسال اللوحة.")

    @ticketset.command(name="ban", description="منع عضو من فتح تذاكر")
    @commands.has_permissions(manage_guild=True)
    async def ts_ban(self, ctx, member: discord.Member):
        lst = self.cfg(ctx.guild.id, "banned", [])
        if member.id not in lst:
            lst.append(member.id)
        self.bot.db.set(ctx.guild.id, "tk:banned", lst)
        await reply_ok(ctx, f"تم منع {member.mention} من التذاكر.")

    @ticketset.command(name="unban", description="السماح لعضو بفتح التذاكر")
    @commands.has_permissions(manage_guild=True)
    async def ts_unban(self, ctx, member: discord.Member):
        lst = [u for u in self.cfg(ctx.guild.id, "banned", []) if u != member.id]
        self.bot.db.set(ctx.guild.id, "tk:banned", lst)
        await reply_ok(ctx, f"تم السماح لـ {member.mention}.")


# ═══════════════════════════════════════════════════════════════════════
#  الاقتصاد (Economy)
# ═══════════════════════════════════════════════════════════════════════
LOOT = {
    "🐟 سمكة": 30, "🐠 سمكة ملونة": 60, "🐡 سمكة منتفخة": 90, "🦈 قرش": 500, "👞 حذاء قديم": 5, "🐙 أخطبوط": 180,
    "🐇 أرنب": 60, "🦌 غزال": 120, "🐺 ذئب": 200, "🦅 صقر": 260,
    "🪨 حجر": 8, "⛓️ حديد": 60, "⚫ فحم": 25, "🟡 ذهب": 300, "💎 ألماس": 600,
}
BUILTIN_ITEMS = {"🔒 قفل": (1500, "يحميك من أول عملية سرقة تتعرض لها (يُستهلك)")}
JOBS = ["مبرمج", "طباخ", "سائق", "مصور", "مدرّس", "نجار", "حارس أمن", "مصمم", "صحفي", "طبيب أسنان", "ميكانيكي", "بائع"]
SLOT_EMOJIS = ["🍒", "🍋", "🍉", "🍇", "🔔", "💎", "7️⃣"]
MAX_BET = 500_000


def parse_bet(text: str, available: int) -> Optional[int]:
    t = text.lower().replace(",", "").strip()
    if t in ("all", "الكل", "كل"):
        return available
    if t in ("half", "نص", "نصف"):
        return available // 2
    mult = 1
    if t.endswith("k"):
        mult, t = 1000, t[:-1]
    elif t.endswith("m"):
        mult, t = 1_000_000, t[:-1]
    try:
        v = float(t) * mult
    except ValueError:
        return None
    return int(v) if v >= 1 else None


def card_str(c: Tuple[str, str]) -> str:
    return f"`{c[0]}{c[1]}`"


def hand_total(hand: List[Tuple[str, str]]) -> int:
    total, aces = 0, 0
    for r, _ in hand:
        if r == "A":
            total += 11
            aces += 1
        elif r in "JQK" or r == "10":
            total += 10
        else:
            total += int(r)
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total


class BlackjackView(discord.ui.View):
    def __init__(self, cog, ctx, bet: int):
        super().__init__(timeout=90)
        self.cog, self.ctx, self.bet = cog, ctx, bet
        self.deck = [(r, s) for r in ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"] for s in "♠♥♦♣"] * 2
        random.shuffle(self.deck)
        self.player = [self.deck.pop(), self.deck.pop()]
        self.dealer = [self.deck.pop(), self.deck.pop()]
        self.done = False
        self.message: Optional[discord.Message] = None

    def embed(self, reveal=False, footer="") -> discord.Embed:
        e = make_embed("🃏 بلاك جاك", color=EMBED_COLOR)
        e.add_field(name=f"يدك ({hand_total(self.player)})", value=" ".join(card_str(c) for c in self.player))
        if reveal:
            e.add_field(name=f"الموزّع ({hand_total(self.dealer)})", value=" ".join(card_str(c) for c in self.dealer))
        else:
            e.add_field(name="الموزّع", value=f"{card_str(self.dealer[0])} `??`")
        e.set_footer(text=footer or f"الرهان: {fmt_num(self.bet)}")
        return e

    async def interaction_check(self, interaction):
        if interaction.user.id != self.ctx.author.id:
            await interaction.response.send_message("هذه ليست لعبتك.", ephemeral=True)
            return False
        return True

    async def finish(self, interaction, result: str):
        self.done = True
        for c in self.children:
            c.disabled = True
        db, gid, uid = self.cog.bot.db, self.ctx.guild.id, self.ctx.author.id
        if result == "blackjack":
            win, color, text = int(self.bet * 2.5), OK_COLOR, f"🎉 بلاك جاك! ربحت **{fmt_num(int(self.bet * 1.5))}**"
        elif result == "win":
            win, color, text = self.bet * 2, OK_COLOR, f"✅ ربحت **{fmt_num(self.bet)}**"
        elif result == "push":
            win, color, text = self.bet, WARN_COLOR, "🤝 تعادل، رجع لك رهانك"
        else:
            win, color, text = 0, ERR_COLOR, f"❌ خسرت **{fmt_num(self.bet)}**"
        if win:
            eco_add(db, gid, uid, wallet=win)
        e = self.embed(True, text)
        e.color = color
        await interaction.response.edit_message(embed=e, view=self)
        self.stop()

    async def dealer_play(self, interaction):
        while hand_total(self.dealer) < 17:
            self.dealer.append(self.deck.pop())
        p, d = hand_total(self.player), hand_total(self.dealer)
        await self.finish(interaction, "win" if d > 21 or p > d else "push" if p == d else "lose")

    @discord.ui.button(label="سحب", emoji="🃏", style=discord.ButtonStyle.primary)
    async def hit(self, interaction, button):
        self.player.append(self.deck.pop())
        t = hand_total(self.player)
        if t > 21:
            return await self.finish(interaction, "lose")
        if t == 21:
            return await self.dealer_play(interaction)
        await interaction.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(label="وقوف", emoji="✋", style=discord.ButtonStyle.success)
    async def stand(self, interaction, button):
        await self.dealer_play(interaction)

    async def on_timeout(self):
        if not self.done and self.message:
            for c in self.children:
                c.disabled = True
            try:
                await self.message.edit(embed=self.embed(True, "⏱️ انتهى الوقت (خسرت الرهان)"), view=self)
            except discord.HTTPException:
                pass


@register
class Economy(commands.Cog):
    """اقتصاد السيرفر: عملات، وظائف، سرقة، متجر، قمار"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    def row(self, ctx, member=None):
        return eco_get(self.bot.db, ctx.guild.id, (member or ctx.author).id)

    async def cd(self, ctx, name: str, secs: float) -> bool:
        rem = cd_remaining(self.bot.db, ctx.guild.id, ctx.author.id, name)
        if rem > 0:
            await ctx.send(embed=err_embed(f"⏳ انتظر **{fmt_duration(rem)}** قبل استخدام `{name}` مرة أخرى."))
            return False
        cd_set(self.bot.db, ctx.guild.id, ctx.author.id, name, secs)
        return True

    async def bet_of(self, ctx, text: str) -> Optional[int]:
        w = self.row(ctx)["wallet"]
        bet = parse_bet(text, w)
        if bet is None or bet < 10:
            await reply_err(ctx, "رهان غير صالح (الحد الأدنى 10). مثال: `100` أو `all` أو `2k`.")
            return None
        if bet > MAX_BET:
            await reply_err(ctx, f"الحد الأقصى للرهان {fmt_num(MAX_BET)}.")
            return None
        if bet > w:
            await reply_err(ctx, f"رصيدك في المحفظة لا يكفي ({fmt_num(w)} {CURRENCY}).")
            return None
        return bet

    @hybrid(name="balance", aliases=["bal", "رصيد", "فلوس"], description="عرض رصيدك أو رصيد عضو")
    async def balance(self, ctx, member: Optional[discord.Member] = None):
        """عرض الرصيد"""
        member = member or ctx.author
        r = self.row(ctx, member)
        e = make_embed(f"{CURRENCY} رصيد {member.display_name}", color=WARN_COLOR)
        e.add_field(name="👛 المحفظة", value=fmt_num(r["wallet"])).add_field(name="🏦 البنك", value=fmt_num(r["bank"]))
        e.add_field(name="💼 الإجمالي", value=fmt_num(r["wallet"] + r["bank"])).add_field(name="🔥 سلسلة اليومية", value=str(r["streak"]))
        e.set_thumbnail(url=member.display_avatar.url)
        await ctx.send(embed=e)

    @hybrid(name="daily", aliases=["يومي"], description="مكافأتك اليومية")
    async def daily(self, ctx):
        """المكافأة اليومية مع سلسلة متتالية"""
        db, gid, uid = self.bot.db, ctx.guild.id, ctx.author.id
        rem = cd_remaining(db, gid, uid, "daily")
        if rem > 0:
            return await reply_err(ctx, f"⏳ تعال بعد **{fmt_duration(rem)}**")
        old = db.one("SELECT until FROM cooldowns WHERE guild_id=? AND user_id=? AND name='daily'", (gid, uid))
        streak = eco_get(db, gid, uid)["streak"]
        streak = 1 if (old and time.time() > old["until"] + 86400) else streak + 1
        reward = 200 + min(streak, 14) * 25
        eco_add(db, gid, uid, wallet=reward)
        db.execute("UPDATE economy SET streak=? WHERE guild_id=? AND user_id=?", (streak, gid, uid))
        cd_set(db, gid, uid, "daily", 86400)
        await ctx.send(embed=make_embed("🎁 المكافأة اليومية", f"حصلت على **{fmt_num(reward)}** {CURRENCY}\n🔥 السلسلة: **{streak}** يوم", OK_COLOR))

    @commands.command(name="weekly", aliases=["اسبوعي"], help="مكافأة أسبوعية")
    async def weekly(self, ctx):
        if await self.cd(ctx, "weekly", 7 * 86400):
            amt = random.randint(1200, 2000)
            eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=amt)
            await reply_ok(ctx, f"مكافأتك الأسبوعية: **{fmt_num(amt)}** {CURRENCY}")

    @commands.command(name="monthly", aliases=["شهري"], help="مكافأة شهرية")
    async def monthly(self, ctx):
        if await self.cd(ctx, "monthly", 30 * 86400):
            amt = random.randint(6000, 9000)
            eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=amt)
            await reply_ok(ctx, f"مكافأتك الشهرية: **{fmt_num(amt)}** {CURRENCY}")

    @hybrid(name="work", aliases=["عمل"], description="اشتغل واكسب فلوس")
    async def work(self, ctx):
        """العمل كل 30 دقيقة"""
        if not await self.cd(ctx, "work", 1800):
            return
        amt = random.randint(80, 300)
        eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=amt)
        await ctx.send(embed=make_embed("💼 عمل", f"اشتغلت كـ **{random.choice(JOBS)}** وكسبت **{fmt_num(amt)}** {CURRENCY}", OK_COLOR))

    @commands.command(name="crime", aliases=["جريمة"], help="مخاطرة: اربح أو اخسر")
    async def crime(self, ctx):
        if not await self.cd(ctx, "crime", 3600):
            return
        if random.random() < 0.5:
            amt = random.randint(200, 700)
            eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=amt)
            await ctx.send(embed=make_embed("🦹 جريمة ناجحة", f"نجحت وكسبت **{fmt_num(amt)}** {CURRENCY}", OK_COLOR))
        else:
            fine = min(random.randint(150, 400), self.row(ctx)["wallet"])
            eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=-fine)
            await ctx.send(embed=make_embed("🚔 انقبض عليك!", f"دفعت غرامة **{fmt_num(fine)}** {CURRENCY}", ERR_COLOR))

    @commands.command(name="beg", aliases=["تسول"], help="تسوّل بعض العملات")
    async def beg(self, ctx):
        if not await self.cd(ctx, "beg", 120):
            return
        if random.random() < 0.7:
            amt = random.randint(5, 60)
            eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=amt)
            await reply_ok(ctx, f"شخص طيب أعطاك **{amt}** {CURRENCY}")
        else:
            await reply_err(ctx, "تجاهلك الجميع 😔")

    async def _gather(self, ctx, name, cd, table, emoji, verb):
        if not await self.cd(ctx, name, cd):
            return
        item = random.choices(list(table), weights=[1 / (v ** 0.6) for v in table.values()])[0]
        db = self.bot.db
        db.execute("INSERT INTO inventory VALUES(?,?,?,1) ON CONFLICT(guild_id,user_id,item) DO UPDATE SET qty=qty+1",
                   (ctx.guild.id, ctx.author.id, item))
        await ctx.send(embed=make_embed(f"{emoji} {verb}", f"حصلت على {item} (قيمتها {table[item]} {CURRENCY}). بعها بـ `{ctx.clean_prefix}sell`", OK_COLOR))

    @commands.command(name="fish", aliases=["صيد_سمك"], help="اصطد سمك")
    async def fish(self, ctx):
        await self._gather(ctx, "fish", 60, {k: v for k, v in LOOT.items() if k[0] in "🐟🐠🐡🦈👞🐙"}, "🎣", "صيد")

    @commands.command(name="hunt", aliases=["صيد"], help="اذهب للصيد")
    async def hunt(self, ctx):
        await self._gather(ctx, "hunt", 90, {k: v for k, v in LOOT.items() if k[0] in "🐇🦌🐺🦅"}, "🏹", "صيد")

    @commands.command(name="mine", aliases=["تعدين"], help="عدّن المعادن")
    async def mine(self, ctx):
        await self._gather(ctx, "mine", 90, {k: v for k, v in LOOT.items() if k[0] in "🪨⛓⚫🟡💎"}, "⛏️", "تعدين")

    @hybrid(name="inventory", aliases=["inv", "حقيبة"], description="عرض حقيبتك")
    async def inventory(self, ctx, member: Optional[discord.Member] = None):
        """عرض الحقيبة"""
        member = member or ctx.author
        rows = self.bot.db.all("SELECT item, qty FROM inventory WHERE guild_id=? AND user_id=? AND qty>0", (ctx.guild.id, member.id))
        lines = [f"{r['item']} × **{r['qty']}**" for r in rows] or ["الحقيبة فارغة."]
        await ctx.send(embed=make_embed(f"🎒 حقيبة {member.display_name}", "\n".join(lines)))

    @commands.command(name="sell", aliases=["بيع"], help="بيع غرض: sell <اسم الغرض> [كمية|all]")
    async def sell(self, ctx, qty: Optional[str] = "1", *, item: str = ""):
        rows = self.bot.db.all("SELECT item, qty FROM inventory WHERE guild_id=? AND user_id=? AND qty>0", (ctx.guild.id, ctx.author.id))
        if not qty.isdigit() and qty != "all":
            item, qty = f"{qty} {item}".strip(), "1"
        match = next((r for r in rows if item.strip() and item.strip() in r["item"]), None)
        if not match or match["item"] not in LOOT:
            return await reply_err(ctx, "لم أجد هذا الغرض في حقيبتك (أو لا يمكن بيعه).")
        n = match["qty"] if qty == "all" else min(int(qty), match["qty"])
        if n < 1:
            return await reply_err(ctx, "كمية غير صالحة.")
        total = LOOT[match["item"]] * n
        self.bot.db.execute("UPDATE inventory SET qty=qty-? WHERE guild_id=? AND user_id=? AND item=?", (n, ctx.guild.id, ctx.author.id, match["item"]))
        eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=total)
        await reply_ok(ctx, f"بعت {n} × {match['item']} بـ **{fmt_num(total)}** {CURRENCY}")

    @commands.command(name="sellall", aliases=["بيع_الكل"], help="بيع كل الغنائم")
    async def sellall(self, ctx):
        rows = self.bot.db.all("SELECT item, qty FROM inventory WHERE guild_id=? AND user_id=? AND qty>0", (ctx.guild.id, ctx.author.id))
        total = sum(LOOT[r["item"]] * r["qty"] for r in rows if r["item"] in LOOT)
        if not total:
            return await reply_err(ctx, "لا شيء للبيع.")
        for r in rows:
            if r["item"] in LOOT:
                self.bot.db.execute("UPDATE inventory SET qty=0 WHERE guild_id=? AND user_id=? AND item=?", (ctx.guild.id, ctx.author.id, r["item"]))
        eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=total)
        await reply_ok(ctx, f"بعت كل غنائمك بـ **{fmt_num(total)}** {CURRENCY}")

    @hybrid(name="deposit", aliases=["dep", "ايداع"], description="إيداع في البنك (رقم أو all)")
    async def deposit(self, ctx, amount: str):
        """إيداع"""
        r = self.row(ctx)
        n = parse_bet(amount, r["wallet"])
        if not n or n > r["wallet"]:
            return await reply_err(ctx, "مبلغ غير صالح.")
        eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=-n, bank=n)
        await reply_ok(ctx, f"تم إيداع **{fmt_num(n)}** {CURRENCY}")

    @hybrid(name="withdraw", aliases=["with", "سحب"], description="سحب من البنك (رقم أو all)")
    async def withdraw(self, ctx, amount: str):
        """سحب"""
        r = self.row(ctx)
        n = parse_bet(amount, r["bank"])
        if not n or n > r["bank"]:
            return await reply_err(ctx, "مبلغ غير صالح.")
        eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=n, bank=-n)
        await reply_ok(ctx, f"تم سحب **{fmt_num(n)}** {CURRENCY}")

    @hybrid(name="pay", aliases=["give", "حول"], description="تحويل عملات لعضو")
    async def pay(self, ctx, member: discord.Member, amount: str):
        """تحويل"""
        if member.bot or member.id == ctx.author.id:
            return await reply_err(ctx, "لا يمكنك التحويل لهذا الحساب.")
        r = self.row(ctx)
        n = parse_bet(amount, r["wallet"])
        if not n or n > r["wallet"]:
            return await reply_err(ctx, "مبلغ غير صالح أو رصيد غير كافٍ.")
        eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=-n)
        eco_add(self.bot.db, ctx.guild.id, member.id, wallet=n)
        await reply_ok(ctx, f"حوّلت **{fmt_num(n)}** {CURRENCY} إلى {member.mention}")

    @commands.command(name="rob", aliases=["سرقة"], help="حاول سرقة عضو")
    async def rob(self, ctx, member: discord.Member):
        if member.bot or member.id == ctx.author.id:
            return await reply_err(ctx, "لا يمكنك سرقة هذا الحساب.")
        victim = eco_get(self.bot.db, ctx.guild.id, member.id)
        mine = self.row(ctx)
        if victim["wallet"] < 200:
            return await reply_err(ctx, "هذا العضو فقير جداً للسرقة (أقل من 200).")
        if mine["wallet"] < 100:
            return await reply_err(ctx, "تحتاج 100 على الأقل في محفظتك كغرامة محتملة.")
        if not await self.cd(ctx, "rob", 900):
            return
        lock = self.bot.db.one("SELECT qty FROM inventory WHERE guild_id=? AND user_id=? AND item='🔒 قفل'", (ctx.guild.id, member.id))
        if lock and lock["qty"] > 0:
            self.bot.db.execute("UPDATE inventory SET qty=qty-1 WHERE guild_id=? AND user_id=? AND item='🔒 قفل'", (ctx.guild.id, member.id))
            return await reply_err(ctx, f"🔒 {member.mention} كان محمياً بقفل! فشلت السرقة.")
        if random.random() < 0.4:
            amt = min(int(victim["wallet"] * random.uniform(0.1, 0.3)), 3000)
            eco_add(self.bot.db, ctx.guild.id, member.id, wallet=-amt)
            eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=amt)
            await ctx.send(embed=make_embed("🦹 سرقة ناجحة", f"سرقت **{fmt_num(amt)}** {CURRENCY} من {member.mention}", OK_COLOR))
        else:
            fine = random.randint(50, min(300, mine["wallet"]))
            eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=-fine)
            eco_add(self.bot.db, ctx.guild.id, member.id, wallet=fine)
            await ctx.send(embed=make_embed("🚔 فشلت السرقة", f"دفعت **{fmt_num(fine)}** {CURRENCY} لـ {member.mention}", ERR_COLOR))

    @hybrid(name="richest", aliases=["rich", "الاغنياء"], description="أغنى أعضاء السيرفر")
    async def richest(self, ctx):
        """لوحة الأغنياء"""
        rows = self.bot.db.all("SELECT *, wallet+bank AS total FROM economy WHERE guild_id=? AND wallet+bank>0 ORDER BY total DESC LIMIT 100", (ctx.guild.id,))
        medals = {1: "🥇", 2: "🥈", 3: "🥉"}
        lines = [f"{medals.get(i, f'`{i}.`')} <@{r['user_id']}> — **{fmt_num(r['total'])}** {CURRENCY}" for i, r in enumerate(rows, 1)]
        await paginate(ctx, build_pages("💰 الأغنياء", lines or ["لا أحد بعد."], 10, WARN_COLOR))

    # ----- المتجر -----
    @hgroup(name="shop", aliases=["متجر"], description="متجر السيرفر")
    async def shop(self, ctx):
        """عرض المتجر"""
        items = self.bot.db.all("SELECT * FROM shop WHERE guild_id=?", (ctx.guild.id,))
        lines = [f"**{n}** — {fmt_num(p)} {CURRENCY}\n┗ {d}" for n, (p, d) in BUILTIN_ITEMS.items()]
        lines += [f"**{r['name']}** — {fmt_num(r['price'])} {CURRENCY}" + (f" • رتبة <@&{r['role_id']}>" if r["role_id"] else "")
                  + f"\n┗ {r['description'] or '-'}" for r in items]
        await paginate(ctx, build_pages("🛒 المتجر", lines, 6, EMBED_COLOR))

    @shop.command(name="add", description="إضافة غرض للمتجر (للإدارة)")
    @commands.has_permissions(manage_guild=True)
    async def shop_add(self, ctx, price: commands.Range[int, 1, 100000000], name: str, role: Optional[discord.Role] = None, *, description: str = "بدون وصف"):
        if role and (role >= ctx.guild.me.top_role or role.permissions.administrator or role.managed):
            return await reply_err(ctx, "رتبة غير صالحة للبيع.")
        self.bot.db.execute("INSERT OR REPLACE INTO shop VALUES(?,?,?,?,?)", (ctx.guild.id, name[:50], price, description[:150], role.id if role else 0))
        await reply_ok(ctx, f"تمت إضافة **{name}** بسعر {fmt_num(price)}")

    @shop.command(name="remove", description="حذف غرض من المتجر")
    @commands.has_permissions(manage_guild=True)
    async def shop_remove(self, ctx, *, name: str):
        cur = self.bot.db.execute("DELETE FROM shop WHERE guild_id=? AND name=?", (ctx.guild.id, name))
        await (reply_ok(ctx, "تم الحذف.") if cur.rowcount else reply_err(ctx, "غير موجود."))

    @hybrid(name="buy", aliases=["شراء"], description="شراء غرض من المتجر")
    async def buy(self, ctx, *, item: str):
        """شراء"""
        db, gid = self.bot.db, ctx.guild.id
        name = price = role_id = None
        for n, (p, _) in BUILTIN_ITEMS.items():
            if item.strip() in n:
                name, price, role_id = n, p, 0
        if name is None:
            r = db.one("SELECT * FROM shop WHERE guild_id=? AND name=?", (gid, item.strip()))
            if r:
                name, price, role_id = r["name"], r["price"], r["role_id"]
        if name is None:
            return await reply_err(ctx, "لم أجد هذا الغرض.")
        if self.row(ctx)["wallet"] < price:
            return await reply_err(ctx, "رصيدك لا يكفي.")
        role = ctx.guild.get_role(role_id) if role_id else None
        if role:
            if role in ctx.author.roles:
                return await reply_err(ctx, "تملك هذه الرتبة بالفعل.")
            if role >= ctx.guild.me.top_role:
                return await reply_err(ctx, "لا أستطيع إعطاء هذه الرتبة حالياً.")
            await ctx.author.add_roles(role, reason="shop")
        else:
            db.execute("INSERT INTO inventory VALUES(?,?,?,1) ON CONFLICT(guild_id,user_id,item) DO UPDATE SET qty=qty+1", (gid, ctx.author.id, name))
        eco_add(db, gid, ctx.author.id, wallet=-price)
        await reply_ok(ctx, f"اشتريت **{name}** بـ {fmt_num(price)} {CURRENCY}")

    # ----- القمار -----
    @hybrid(name="slots", aliases=["سلوت"], description="ماكينة الحظ")
    async def slots(self, ctx, bet: str):
        """سلوتس"""
        b = await self.bet_of(ctx, bet)
        if b is None:
            return
        reels = [random.choice(SLOT_EMOJIS) for _ in range(3)]
        if reels.count("7️⃣") == 3:
            mult = 10
        elif len(set(reels)) == 1:
            mult = 5
        elif len(set(reels)) == 2:
            mult = 1.5
        else:
            mult = 0
        win = int(b * mult)
        eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=win - b)
        e = make_embed("🎰 السلوتس", f"**[ {' | '.join(reels)} ]**\n\n" + (f"🎉 ربحت **{fmt_num(win)}** {CURRENCY} (x{mult})" if win else f"💸 خسرت **{fmt_num(b)}** {CURRENCY}"),
                       OK_COLOR if win else ERR_COLOR)
        await ctx.send(embed=e)

    @hybrid(name="coinflip", aliases=["cf", "عملة"], description="راهن على وجه العملة")
    async def coinflip(self, ctx, side: Literal["heads", "tails"], bet: str):
        """قلب العملة x2"""
        b = await self.bet_of(ctx, bet)
        if b is None:
            return
        result = random.choice(["heads", "tails"])
        won = result == side
        eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=b if won else -b)
        names = {"heads": "🪙 صورة", "tails": "🔘 كتابة"}
        await ctx.send(embed=make_embed("🪙 قلب العملة", f"النتيجة: **{names[result]}**\n" + (f"🎉 ربحت **{fmt_num(b)}**" if won else f"💸 خسرت **{fmt_num(b)}**"),
                                        OK_COLOR if won else ERR_COLOR))

    @commands.command(name="dice", aliases=["نرد"], help="نرد ضد البوت: dice <رهان>")
    async def dice(self, ctx, bet: str):
        b = await self.bet_of(ctx, bet)
        if b is None:
            return
        me, bot = random.randint(1, 6) + random.randint(1, 6), random.randint(1, 6) + random.randint(1, 6)
        if me > bot:
            eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=b)
            txt, col = f"🎉 ربحت **{fmt_num(b)}**", OK_COLOR
        elif me < bot:
            eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=-b)
            txt, col = f"💸 خسرت **{fmt_num(b)}**", ERR_COLOR
        else:
            txt, col = "🤝 تعادل", WARN_COLOR
        await ctx.send(embed=make_embed("🎲 النرد", f"أنت: **{me}** • البوت: **{bot}**\n{txt}", col))

    @commands.command(name="roulette", aliases=["روليت"], help="roulette <red|black|green|رقم 0-36> <رهان>")
    async def roulette(self, ctx, choice: str, bet: str):
        b = await self.bet_of(ctx, bet)
        if b is None:
            return
        choice = choice.lower()
        if choice not in ("red", "black", "green") and not (choice.isdigit() and 0 <= int(choice) <= 36):
            return await reply_err(ctx, "اختر red / black / green أو رقماً من 0 إلى 36.")
        n = random.randint(0, 36)
        color = "green" if n == 0 else "red" if n in {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36} else "black"
        if choice.isdigit():
            mult = 35 if int(choice) == n else 0
        else:
            mult = (14 if choice == "green" else 2) if choice == color else 0
        eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=b * mult - b)
        emo = {"red": "🔴", "black": "⚫", "green": "🟢"}[color]
        await ctx.send(embed=make_embed("🎡 الروليت", f"الكرة: {emo} **{n}**\n" + (f"🎉 ربحت **{fmt_num(b * mult)}**" if mult else f"💸 خسرت **{fmt_num(b)}**"),
                                        OK_COLOR if mult else ERR_COLOR))

    @hybrid(name="blackjack", aliases=["bj", "بلاك_جاك"], description="لعبة بلاك جاك")
    async def blackjack(self, ctx, bet: str):
        """بلاك جاك"""
        b = await self.bet_of(ctx, bet)
        if b is None:
            return
        eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=-b)
        view = BlackjackView(self, ctx, b)
        if hand_total(view.player) == 21:
            view.done = True
            for c in view.children:
                c.disabled = True
            win = int(b * 2.5)
            eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=win)
            return await ctx.send(embed=view.embed(True, f"🎉 بلاك جاك طبيعي! ربحت {fmt_num(win - b)}"), view=view)
        view.message = await ctx.send(embed=view.embed(), view=view)

    @commands.command(name="highlow", aliases=["اعلى_اقل"], help="خمّن هل الرقم التالي أعلى أم أقل")
    async def highlow(self, ctx, guess: Literal["high", "low"], bet: str):
        b = await self.bet_of(ctx, bet)
        if b is None:
            return
        cur, nxt = random.randint(1, 100), random.randint(1, 100)
        won = (nxt > cur and guess == "high") or (nxt < cur and guess == "low")
        eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=b if won else -b)
        await ctx.send(embed=make_embed("🔢 أعلى أم أقل", f"الرقم: **{cur}** ← **{nxt}**\n" + ("🎉 صح!" if won else "❌ خطأ"), OK_COLOR if won else ERR_COLOR))

    # ----- إدارة الاقتصاد -----
    @commands.command(name="addmoney", help="إضافة عملات لعضو (أدمن)")
    @commands.has_permissions(administrator=True)
    async def addmoney(self, ctx, member: discord.Member, amount: commands.Range[int, 1, 1000000000]):
        eco_add(self.bot.db, ctx.guild.id, member.id, wallet=amount)
        await reply_ok(ctx, f"تمت إضافة **{fmt_num(amount)}** {CURRENCY} لـ {member.mention}")

    @commands.command(name="removemoney", help="خصم عملات من عضو (أدمن)")
    @commands.has_permissions(administrator=True)
    async def removemoney(self, ctx, member: discord.Member, amount: commands.Range[int, 1, 1000000000]):
        eco_add(self.bot.db, ctx.guild.id, member.id, wallet=-amount)
        await reply_ok(ctx, f"تم خصم **{fmt_num(amount)}** {CURRENCY} من {member.mention}")

    @commands.command(name="resetmoney", help="تصفير اقتصاد عضو")
    @commands.has_permissions(administrator=True)
    async def resetmoney(self, ctx, member: discord.Member):
        self.bot.db.execute("DELETE FROM economy WHERE guild_id=? AND user_id=?", (ctx.guild.id, member.id))
        await reply_ok(ctx, "تم التصفير.")

    @commands.command(name="resetall_economy", help="تصفير اقتصاد كل السيرفر")
    @commands.has_permissions(administrator=True)
    async def resetall_economy(self, ctx):
        if await confirm(ctx, "تصفير **كل** اقتصاد السيرفر؟"):
            self.bot.db.execute("DELETE FROM economy WHERE guild_id=?", (ctx.guild.id,))
            await reply_ok(ctx, "تم.")


# ═══════════════════════════════════════════════════════════════════════
#  الألعاب (Games)
# ═══════════════════════════════════════════════════════════════════════
WIN_LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]


class TTTButton(discord.ui.Button):
    def __init__(self, i):
        super().__init__(style=discord.ButtonStyle.secondary, label="\u200b", row=i // 3)
        self.i = i

    async def callback(self, interaction: discord.Interaction):
        await self.view.play(interaction, self.i)


class TicTacToe(discord.ui.View):
    def __init__(self, p1: discord.Member, p2: Optional[discord.Member]):
        super().__init__(timeout=120)
        self.p1, self.p2 = p1, p2          # p2 None = البوت
        self.turn = p1
        self.board = [None] * 9
        for i in range(9):
            self.add_item(TTTButton(i))

    def winner(self):
        for a, b, c in WIN_LINES:
            if self.board[a] and self.board[a] == self.board[b] == self.board[c]:
                return self.board[a]
        return "draw" if all(self.board) else None

    def bot_move(self):
        empty = [i for i, v in enumerate(self.board) if not v]
        for sym in ("O", "X"):
            for a, b, c in WIN_LINES:
                line = [self.board[a], self.board[b], self.board[c]]
                if line.count(sym) == 2 and line.count(None) == 1:
                    return (a, b, c)[line.index(None)]
        return 4 if 4 in empty else random.choice(empty)

    def mark(self, i, sym):
        self.board[i] = sym
        btn = self.children[i]
        btn.label, btn.disabled = sym, True
        btn.style = discord.ButtonStyle.danger if sym == "X" else discord.ButtonStyle.primary

    def status(self):
        w = self.winner()
        if w == "draw":
            return "🤝 تعادل!"
        if w:
            who = self.p1 if w == "X" else (self.p2 or "البوت")
            return f"🏆 الفائز: {getattr(who, 'mention', who)}"
        cur = self.turn
        return f"الدور: {getattr(cur, 'mention', 'البوت')} ({'X' if cur == self.p1 else 'O'})"

    async def play(self, interaction: discord.Interaction, i: int):
        if interaction.user != self.turn:
            return await interaction.response.send_message("ليس دورك!", ephemeral=True)
        self.mark(i, "X" if self.turn == self.p1 else "O")
        if not self.winner():
            if self.p2 is None:
                self.mark(self.bot_move(), "O")
            else:
                self.turn = self.p2 if self.turn == self.p1 else self.p1
        if self.winner():
            for c in self.children:
                c.disabled = True
            self.stop()
        await interaction.response.edit_message(content=self.status(), view=self)


class RPSView(discord.ui.View):
    def __init__(self, author):
        super().__init__(timeout=60)
        self.author = author

    async def pick(self, interaction, choice):
        if interaction.user.id != self.author.id:
            return await interaction.response.send_message("ليست لعبتك.", ephemeral=True)
        bot = random.choice(["✊", "✋", "✌️"])
        beats = {"✊": "✌️", "✋": "✊", "✌️": "✋"}
        res = "🤝 تعادل!" if choice == bot else "🎉 فزت!" if beats[choice] == bot else "😈 فزت عليك!"
        for c in self.children:
            c.disabled = True
        await interaction.response.edit_message(content=f"أنت: {choice} • أنا: {bot}\n**{res}**", view=self)
        self.stop()

    @discord.ui.button(emoji="✊", label="حجر", style=discord.ButtonStyle.secondary)
    async def rock(self, i, b):
        await self.pick(i, "✊")

    @discord.ui.button(emoji="✋", label="ورقة", style=discord.ButtonStyle.secondary)
    async def paper(self, i, b):
        await self.pick(i, "✋")

    @discord.ui.button(emoji="✌️", label="مقص", style=discord.ButtonStyle.secondary)
    async def scissors(self, i, b):
        await self.pick(i, "✌️")


class TriviaView(discord.ui.View):
    def __init__(self, cog, author_id, correct: int, choices: List[str]):
        super().__init__(timeout=25)
        self.cog, self.correct, self.answered = cog, correct, set()
        self.message = None
        self.author_id = author_id
        for i, c in enumerate(choices):
            b = discord.ui.Button(label=c[:80], style=discord.ButtonStyle.primary, row=i // 2)
            b.callback = self._make(i)
            self.add_item(b)

    def _make(self, idx):
        async def cb(interaction: discord.Interaction):
            if interaction.user.id in self.answered:
                return await interaction.response.send_message("أجبت مسبقاً!", ephemeral=True)
            self.answered.add(interaction.user.id)
            if idx == self.correct:
                for i, c in enumerate(self.children):
                    c.disabled = True
                    c.style = discord.ButtonStyle.success if i == self.correct else discord.ButtonStyle.secondary
                if interaction.guild:
                    eco_add(self.cog.bot.db, interaction.guild.id, interaction.user.id, wallet=100)
                await interaction.response.edit_message(content=f"🎉 {interaction.user.mention} أجاب صح وربح **100** {CURRENCY}!", view=self)
                self.stop()
            else:
                await interaction.response.send_message("❌ إجابة خاطئة!", ephemeral=True)
        return cb

    async def on_timeout(self):
        for i, c in enumerate(self.children):
            c.disabled = True
            if i == self.correct:
                c.style = discord.ButtonStyle.success
        if self.message:
            try:
                await self.message.edit(content="⏱️ انتهى الوقت! الإجابة الصحيحة بالأخضر.", view=self)
            except discord.HTTPException:
                pass


TRIVIA = [
    ("ما عاصمة السعودية؟", ["الرياض", "جدة", "مكة", "الدمام"], 0),
    ("كم عدد كواكب المجموعة الشمسية؟", ["7", "8", "9", "10"], 1),
    ("ما أكبر محيط في العالم؟", ["الأطلسي", "الهندي", "الهادئ", "المتجمد"], 2),
    ("ما أسرع حيوان بري؟", ["الأسد", "الفهد", "النمر", "الحصان"], 1),
    ("كم عدد أيام السنة الكبيسة؟", ["365", "366", "364", "360"], 1),
    ("ما أطول نهر في العالم؟", ["النيل", "الأمازون", "الفرات", "الميسيسيبي"], 0),
    ("ما الرمز الكيميائي للذهب؟", ["Ag", "Go", "Au", "Gd"], 2),
    ("من مخترع المصباح الكهربائي؟", ["نيوتن", "إديسون", "تسلا", "أينشتاين"], 1),
    ("ما أكبر كوكب في المجموعة الشمسية؟", ["زحل", "المشتري", "نبتون", "الأرض"], 1),
    ("كم عدد لاعبي فريق كرة القدم داخل الملعب؟", ["9", "10", "11", "12"], 2),
    ("ما عاصمة اليابان؟", ["كيوتو", "أوساكا", "طوكيو", "هيروشيما"], 2),
    ("أي لغة برمجة شعارها ثعبان؟", ["Java", "Python", "C++", "Ruby"], 1),
    ("ما أصغر دولة في العالم؟", ["موناكو", "الفاتيكان", "مالطا", "سان مارينو"], 1),
    ("كم ضلعاً للمسدس؟", ["5", "6", "7", "8"], 1),
    ("ما أكبر قارة في العالم؟", ["أفريقيا", "آسيا", "أوروبا", "أمريكا"], 1),
    ("ما لون الدم المؤكسج؟", ["أحمر فاتح", "أزرق", "أخضر", "أسود"], 0),
    ("ما العملة الرسمية لليابان؟", ["اليوان", "الين", "الوون", "الدولار"], 1),
    ("من رسم الموناليزا؟", ["بيكاسو", "دافنشي", "فان جوخ", "مايكل أنجلو"], 1),
    ("كم عدد حروف اللغة العربية؟", ["26", "28", "30", "32"], 1),
    ("ما أقرب كوكب للشمس؟", ["الزهرة", "عطارد", "المريخ", "الأرض"], 1),
    ("ما الغاز الذي نتنفسه للحياة؟", ["الهيدروجين", "الأكسجين", "النيتروجين", "الهيليوم"], 1),
    ("ما عاصمة مصر؟", ["الإسكندرية", "القاهرة", "الجيزة", "أسوان"], 1),
    ("كم عدد القارات؟", ["5", "6", "7", "8"], 2),
    ("ما اسم أعلى جبل في العالم؟", ["كي 2", "إفرست", "كليمنجارو", "الألب"], 1),
    ("أي حيوان يلقب بملك الغابة؟", ["النمر", "الأسد", "الفيل", "الذئب"], 1),
]
HANGMAN_WORDS = ["مدرسة", "حاسوب", "برمجة", "سيارة", "طائرة", "مكتبة", "شجرة", "قمر", "نجمة", "صحراء", "بحر", "جبل",
                 "python", "discord", "server", "keyboard", "monitor", "galaxy", "rocket", "coffee", "pirate", "castle", "dragon", "planet"]
TYPE_SENTENCES = ["البرمجة هي فن حل المشكلات بالكود", "the quick brown fox jumps over the lazy dog", "العلم نور والجهل ظلام",
                  "discord bots make servers more fun", "من جد وجد ومن زرع حصد", "practice makes perfect every single day",
                  "الصبر مفتاح الفرج دائماً", "never stop learning because life never stops teaching"]
SCRAMBLE_WORDS = ["مستشفى", "كمبيوتر", "جامعة", "مطار", "حديقة", "برنامج", "لوحة", "كتاب", "python", "server", "gaming", "discord", "rocket", "planet", "winter"]


class ReactionView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=20)
        self.winner = None
        self.btn = discord.ui.Button(label="انتظر...", style=discord.ButtonStyle.secondary, disabled=True)
        self.btn.callback = self.click
        self.add_item(self.btn)

    async def click(self, interaction: discord.Interaction):
        if self.winner:
            return
        self.winner = interaction.user
        self.btn.disabled = True
        self.btn.style = discord.ButtonStyle.success
        await interaction.response.edit_message(content=f"⚡ {interaction.user.mention} كان الأسرع!", view=self)
        self.stop()


class DuelView(discord.ui.View):
    def __init__(self, cog, a, b, bet):
        super().__init__(timeout=45)
        self.cog, self.a, self.b, self.bet = cog, a, b, bet

    async def interaction_check(self, interaction):
        if interaction.user.id != self.b.id:
            await interaction.response.send_message("التحدي ليس لك.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="قبول", emoji="⚔️", style=discord.ButtonStyle.success)
    async def accept(self, interaction, button):
        db, gid = self.cog.bot.db, interaction.guild_id
        if eco_get(db, gid, self.a.id)["wallet"] < self.bet or eco_get(db, gid, self.b.id)["wallet"] < self.bet:
            return await interaction.response.edit_message(content="❌ أحدكم لا يملك الرصيد الكافي.", view=None)
        winner, loser = random.sample([self.a, self.b], 2)
        eco_add(db, gid, winner.id, wallet=self.bet)
        eco_add(db, gid, loser.id, wallet=-self.bet)
        await interaction.response.edit_message(content=f"⚔️ **{winner.mention}** هزم {loser.mention} وربح **{fmt_num(self.bet)}** {CURRENCY}!", view=None)
        self.stop()

    @discord.ui.button(label="رفض", emoji="🏳️", style=discord.ButtonStyle.danger)
    async def decline(self, interaction, button):
        await interaction.response.edit_message(content=f"🏳️ {self.b.mention} رفض التحدي.", view=None)
        self.stop()


@register
class Games(commands.Cog):
    """ألعاب جماعية وفردية"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.busy: set = set()    # قنوات فيها لعبة نصية جارية

    @hybrid(name="tictactoe", aliases=["ttt", "اكس_او"], description="إكس أو ضد عضو أو ضد البوت")
    async def tictactoe(self, ctx, opponent: Optional[discord.Member] = None):
        """لعبة إكس أو"""
        if opponent and (opponent.bot or opponent.id == ctx.author.id):
            opponent = None
        view = TicTacToe(ctx.author, opponent)
        await ctx.send(view.status(), view=view)

    @hybrid(name="rps", aliases=["حجرة_ورقة"], description="حجر ورقة مقص ضد البوت")
    async def rps(self, ctx):
        """حجر ورقة مقص"""
        await ctx.send("اختر 👇", view=RPSView(ctx.author))

    @hybrid(name="trivia", aliases=["سؤال", "مسابقة"], description="سؤال ثقافي بأزرار")
    async def trivia(self, ctx):
        """سؤال عام - أول إجابة صحيحة تربح 100 عملة"""
        q, choices, correct = random.choice(TRIVIA)
        order = list(range(4))
        random.shuffle(order)
        shuffled = [choices[i] for i in order]
        view = TriviaView(self, ctx.author.id, order.index(correct), shuffled)
        view.message = await ctx.send(f"❓ **{q}**", view=view)

    @commands.command(name="8ball", aliases=["كورة", "ثمانية"], help="اسأل الكرة السحرية")
    async def eightball(self, ctx, *, question: str):
        ans = random.choice(["نعم بالتأكيد ✅", "أكيد 100%", "على الأغلب نعم", "الأمور تبدو جيدة", "ممكن 🤔", "اسأل لاحقاً", "لا أستطيع التنبؤ الآن",
                             "لا تعتمد على ذلك", "إجابتي لا ❌", "مستحيل!", "الشكوك كبيرة", "بدون شك"])
        await ctx.send(embed=make_embed("🎱 الكرة السحرية", f"**السؤال:** {truncate(clean_text(question), 200)}\n**الجواب:** {ans}"))

    @commands.command(name="guess", aliases=["خمن"], help="خمّن رقماً بين 1 و 100 (7 محاولات)")
    async def guess(self, ctx):
        if ctx.channel.id in self.busy:
            return await reply_err(ctx, "هناك لعبة جارية في هذه القناة.")
        self.busy.add(ctx.channel.id)
        try:
            num, tries = random.randint(1, 100), 7
            await ctx.send(embed=info_embed(f"{ctx.author.mention} فكرت برقم بين **1 و 100**. لديك **{tries}** محاولات! اكتب رقمك.", "🔢 خمّن الرقم"))
            while tries:
                try:
                    m = await self.bot.wait_for("message", timeout=40, check=lambda x: x.author.id == ctx.author.id and x.channel.id == ctx.channel.id and x.content.isdigit())
                except asyncio.TimeoutError:
                    return await ctx.send(f"⏱️ انتهى الوقت! الرقم كان **{num}**")
                g = int(m.content)
                tries -= 1
                if g == num:
                    if ctx.guild:
                        eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=50 + tries * 20)
                    return await ctx.send(f"🎉 صح! الرقم **{num}**. ربحت {CURRENCY}!")
                await ctx.send(f"{'⬆️ أعلى' if g < num else '⬇️ أقل'} — باقي **{tries}**")
            await ctx.send(f"💀 خسرت! الرقم كان **{num}**")
        finally:
            self.busy.discard(ctx.channel.id)

    @commands.command(name="hangman", aliases=["مشنقة"], help="لعبة المشنقة (الكل يشارك بكتابة حرف)")
    async def hangman(self, ctx):
        if ctx.channel.id in self.busy:
            return await reply_err(ctx, "هناك لعبة جارية في هذه القناة.")
        self.busy.add(ctx.channel.id)
        try:
            word, guessed, lives = random.choice(HANGMAN_WORDS), set(), 6
            stages = ["😀", "🙂", "😐", "😟", "😨", "😱", "💀"]

            def show():
                return " ".join(c if c in guessed else "＿" for c in word)

            msg = await ctx.send(embed=make_embed("🪢 المشنقة", f"{stages[6 - lives]}\n\n`{show()}`\nالأرواح: {'❤️' * lives}\nاكتب حرفاً في الشات!"))
            while lives and any(c not in guessed for c in word):
                try:
                    m = await self.bot.wait_for("message", timeout=60, check=lambda x: x.channel.id == ctx.channel.id and not x.author.bot and len(x.content) == 1)
                except asyncio.TimeoutError:
                    return await ctx.send(f"⏱️ انتهى الوقت! الكلمة: **{word}**")
                ch = m.content.lower()
                if ch in guessed:
                    continue
                guessed.add(ch)
                if ch not in word:
                    lives -= 1
                await msg.edit(embed=make_embed("🪢 المشنقة", f"{stages[6 - lives]}\n\n`{show()}`\nالأرواح: {'❤️' * lives}\nالحروف: {' '.join(sorted(guessed))}"))
            if lives:
                await ctx.send(f"🎉 مبروك! الكلمة **{word}**")
            else:
                await ctx.send(f"💀 خسرتم! الكلمة كانت **{word}**")
        finally:
            self.busy.discard(ctx.channel.id)

    async def _first_answer(self, ctx, prompt: str, answer: str, timeout: int, reward: int, title: str):
        if ctx.channel.id in self.busy:
            return await reply_err(ctx, "هناك لعبة جارية في هذه القناة.")
        self.busy.add(ctx.channel.id)
        try:
            await ctx.send(embed=make_embed(title, prompt, EMBED_COLOR))
            start = time.time()
            try:
                m = await self.bot.wait_for("message", timeout=timeout,
                                            check=lambda x: x.channel.id == ctx.channel.id and not x.author.bot and x.content.strip().lower() == answer.lower())
            except asyncio.TimeoutError:
                return await ctx.send(f"⏱️ انتهى الوقت! الإجابة: **{answer}**")
            took = time.time() - start
            extra = ""
            if ctx.guild and reward:
                eco_add(self.bot.db, ctx.guild.id, m.author.id, wallet=reward)
                extra = f" وربح **{reward}** {CURRENCY}"
            await ctx.send(f"🏆 {m.author.mention} أجاب في **{took:.1f}** ثانية{extra}!", allowed_mentions=discord.AllowedMentions(users=True))
        finally:
            self.busy.discard(ctx.channel.id)

    @commands.command(name="typerace", aliases=["كتابة"], help="سباق كتابة: أول من يكتب الجملة بدقة")
    async def typerace(self, ctx):
        s = random.choice(TYPE_SENTENCES)
        await self._first_answer(ctx, f"اكتب الجملة بالضبط:\n```{s}```", s, 40, 80, "⌨️ سباق الكتابة")

    @commands.command(name="scramble", aliases=["رتب"], help="رتّب الحروف المبعثرة")
    async def scramble(self, ctx):
        w = random.choice(SCRAMBLE_WORDS)
        letters = list(w)
        while "".join(letters) == w:
            random.shuffle(letters)
        await self._first_answer(ctx, f"رتب الكلمة: **{' '.join(letters)}**", w, 30, 60, "🔀 رتّب الكلمة")

    @commands.command(name="mathquiz", aliases=["حساب"], help="مسألة حسابية سريعة")
    async def mathquiz(self, ctx):
        a, b, op = random.randint(2, 50), random.randint(2, 20), random.choice(["+", "-", "×"])
        ans = a + b if op == "+" else a - b if op == "-" else a * b
        await self._first_answer(ctx, f"كم ناتج **{a} {op} {b}** ؟", str(ans), 20, 40, "🧮 تحدي الحساب")

    @commands.command(name="reaction", aliases=["سرعة"], help="اختبر سرعة ردة فعلك")
    async def reaction(self, ctx):
        view = ReactionView()
        msg = await ctx.send("🕐 استعدوا...", view=view)
        await asyncio.sleep(random.uniform(2, 6))
        view.btn.disabled, view.btn.label, view.btn.style = False, "اضغط الآن!", discord.ButtonStyle.danger
        await msg.edit(content="⚡ **الآن!**", view=view)
        await view.wait()
        if not view.winner:
            for c in view.children:
                c.disabled = True
            await msg.edit(content="😴 لم يضغط أحد!", view=view)

    @commands.command(name="duel", aliases=["تحدي"], help="تحدي عضو بمراهنة: duel @عضو 100")
    @commands.guild_only()
    async def duel(self, ctx, member: discord.Member, bet: str = "100"):
        if member.bot or member.id == ctx.author.id:
            return await reply_err(ctx, "لا يمكنك تحدي هذا الحساب.")
        n = parse_bet(bet, eco_get(self.bot.db, ctx.guild.id, ctx.author.id)["wallet"])
        if not n or n < 10 or n > MAX_BET or n > eco_get(self.bot.db, ctx.guild.id, ctx.author.id)["wallet"]:
            return await reply_err(ctx, "رهان غير صالح أو رصيد غير كافٍ.")
        await ctx.send(f"⚔️ {member.mention}، {ctx.author.mention} يتحداك على **{fmt_num(n)}** {CURRENCY}!",
                       view=DuelView(self, ctx.author, member, n), allowed_mentions=discord.AllowedMentions(users=True))

    @commands.command(name="russianroulette", aliases=["روليت_روسي"], help="حظك مع الرصاصة (مزحة)")
    async def russianroulette(self, ctx):
        await ctx.send("🔫 *تدور الأسطوانة...*")
        await asyncio.sleep(1.5)
        await ctx.send("💥 **بانغ!** خسرت 💀" if random.randint(1, 6) == 1 else "😮‍💨 *كليك* نجوت!")


# ═══════════════════════════════════════════════════════════════════════
#  أوامر مولّدة من جداول بيانات (تفاعلات / نصوص / قياسات / ترفيه)
#  كل سطر في الجداول التالية = أمر مستقل بالبريفكس
# ═══════════════════════════════════════════════════════════════════════
NO_PING = discord.AllowedMentions.none()


def install_commands(ns: dict, specs: List[Tuple[str, Callable, str, List[str]]]):
    """يحقن أوامر ديناميكية داخل جسم الكلاس (يعمل مع CogMeta)."""
    owner = ns.get("__qualname__", "DynamicCog")
    for name, func, help_text, aliases in specs:
        # يجب أن يبدو الـ qualname كدالة داخل كلاس حتى يتجاوز discord.py معامل self
        func.__qualname__ = f"{owner}.cmd_{name}"
        func.__name__ = f"cmd_{name}"
        ns[f"cmd_{name}"] = commands.command(name=name, help=help_text, aliases=aliases)(func)


async def get_input_text(ctx, text: Optional[str]) -> Optional[str]:
    """النص من المعامل، أو من الرسالة التي تم الرد عليها."""
    if text:
        return text
    ref = getattr(ctx.message, "reference", None)
    if ref and isinstance(ref.resolved, discord.Message) and ref.resolved.content:
        return ref.resolved.content
    return None


# ═════════════ التفاعلات (GIF) ═════════════
# الاسم: (فعل مع شخص، فعل منفرد، أسماء بديلة)
ACTIONS = {
    "hug": ("يعانق", "يحتاج حضناً 🤗", ["حضن"]), "kiss": ("يقبّل", "يرسل قبلة 💋", ["بوسة"]),
    "pat": ("يربّت على", "يريد من يربّت عليه 🥺", ["ربت"]), "slap": ("يصفع", "يصفع الهواء 😤", ["كف"]),
    "cuddle": ("يحتضن", "يريد من يحتضنه 🥰", []), "poke": ("ينكز", "ينكز الفراغ 👉", ["نكز"]),
    "bite": ("يعضّ", "يعضّ شفته 😬", []), "highfive": ("يصفّق مع", "يصفّق لنفسه ✋", []),
    "handshake": ("يصافح", "يصافح الهواء 🤝", ["مصافحة"]), "handhold": ("يمسك يد", "يريد من يمسك يده 🥹", []),
    "wave": ("يلوّح لـ", "يلوّح للجميع 👋", ["لوح"]), "wink": ("يغمز لـ", "يغمز 😉", ["غمزة"]),
    "dance": ("يرقص مع", "يرقص 💃", ["رقص"]), "cry": ("يبكي بسبب", "يبكي 😭", ["بكاء"]),
    "laugh": ("يضحك على", "يضحك 😂", ["ضحك"]), "blush": ("يخجل من", "يخجل 😊", ["خجل"]),
    "smile": ("يبتسم لـ", "يبتسم 😄", ["ابتسم"]), "pout": ("يتكشّر في وجه", "يتكشّر 😤", []),
    "shrug": ("يهز كتفيه أمام", "لا يدري 🤷", []), "sleep": ("ينام بجانب", "ينام 😴", ["نوم"]),
    "think": ("يفكر في", "يفكر 🤔", ["تفكير"]), "bored": ("يشعر بالملل مع", "يشعر بالملل 😑", ["ملل"]),
    "facepalm": ("يضرب جبهته بسبب", "يضرب جبهته 🤦", []), "nom": ("يأكل مع", "يأكل بنهم 😋", []),
    "feed": ("يطعم", "جائع 🍔", ["اطعم"]), "yeet": ("يرمي", "يرمي نفسه 🚀", []),
    "punch": ("يلكم", "يلكم الهواء 👊", ["لكمة"]), "shoot": ("يطلق النار على", "يطلق النار 🔫", []),
    "tickle": ("يدغدغ", "يتدغدغ 🤭", ["دغدغة"]), "stare": ("يحدّق في", "يحدّق في الفراغ 👀", ["حدق"]),
    "thumbsup": ("يرفع إبهامه لـ", "يرفع إبهامه 👍", []), "nod": ("يومئ لـ", "يومئ بالموافقة 😌", []),
    "nope": ("يرفض", "يقول لا 🙅", []), "peck": ("يطبع قبلة صغيرة على", "قبلة صغيرة 😚", []),
    "baka": ("يقول بااكا لـ", "بااكا! 😡", []), "happy": ("سعيد مع", "سعيد جداً 😁", []),
    "run": ("يهرب من", "يركض 🏃", ["ركض"]), "yawn": ("يتثاءب أمام", "يتثاءب 🥱", []),
    "lurk": ("يراقب", "يتلصص 🕵️", []), "smug": ("ينظر بغرور إلى", "ينظر بغرور 😏", []),
}
ACTION_COLORS = [0xFF6B9D, 0xC084FC, 0x60A5FA, 0x34D399, 0xFBBF24, 0xF87171]


def _action_cb(endpoint: str, with_target: str, solo: str):
    async def cb(self, ctx, member: Optional[discord.Member] = None):
        data = await http_json(self.bot, f"https://nekos.best/api/v2/{endpoint}")
        a = discord.utils.escape_markdown(ctx.author.display_name)
        if member and member.id != ctx.author.id:
            text = f"**{a}** {with_target} **{discord.utils.escape_markdown(member.display_name)}**"
        else:
            text = f"**{a}** {solo}"
        e = make_embed(None, text, random.choice(ACTION_COLORS))
        try:
            e.set_image(url=data["results"][0]["url"])
        except (TypeError, KeyError, IndexError):
            e.set_footer(text="(تعذر تحميل الـ GIF الآن)")
        await ctx.send(embed=e)
    return cb


@register
class Actions(commands.Cog):
    """تفاعلات بصور GIF بين الأعضاء"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    install_commands(locals(), [
        (n, _action_cb(n, v[0], v[1]), f"{n} — تفاعل GIF: {n} @عضو", v[2]) for n, v in ACTIONS.items()])


# ═════════════ أدوات النصوص ═════════════
MORSE = {"a": ".-", "b": "-...", "c": "-.-.", "d": "-..", "e": ".", "f": "..-.", "g": "--.", "h": "....", "i": "..", "j": ".---",
         "k": "-.-", "l": ".-..", "m": "--", "n": "-.", "o": "---", "p": ".--.", "q": "--.-", "r": ".-.", "s": "...", "t": "-",
         "u": "..-", "v": "...-", "w": ".--", "x": "-..-", "y": "-.--", "z": "--..", "0": "-----", "1": ".----", "2": "..---",
         "3": "...--", "4": "....-", "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.", ".": ".-.-.-", ",": "--..--",
         "?": "..--..", "!": "-.-.--", "/": "-..-.", " ": "/"}
UNMORSE = {v: k for k, v in MORSE.items()}
SMALLCAPS = dict(zip("abcdefghijklmnopqrstuvwxyz", "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢ"))
FLIPMAP = dict(zip("abcdefghijklmnopqrstuvwxyz", "ɐqɔpǝɟƃɥᴉɾʞlɯuodbɹsʇnʌʍxʎz"))
LEET = str.maketrans("aeiostAEIOST", "431057431057")
EN_KEYS = list("qwertyuiop[]asdfghjkl;'zxcvbnm,./")
AR_KEYS = list("ضصثقفغعهخحجدشسيبلاتنمكطئءؤرىةوزظ")
AR_KEYS.insert(AR_KEYS.index("ى"), "لا")
EN2AR = dict(zip(EN_KEYS, AR_KEYS[:len(EN_KEYS)]))
AR2EN = {v: k for k, v in EN2AR.items()}
AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
EN_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
TASHKEEL_RE = re.compile(r"[\u064B-\u065F\u0670]")
ARABIC_LETTER_RE = re.compile(r"([\u0621-\u064A])(?=[\u0621-\u064A])")
NO_CONNECT = set("اأإآدذرزوؤةىء")


def _mock(s):
    return "".join(c.upper() if i % 2 else c.lower() for i, c in enumerate(s))


def _uwu(s):
    s = re.sub(r"[rl]", "w", s)
    s = re.sub(r"[RL]", "W", s)
    return re.sub(r"n([aeiou])", r"ny\1", s) + " uwu"


def _fullwidth(s):
    return "".join(chr(ord(c) + 0xFEE0) if 33 <= ord(c) <= 126 else ("\u3000" if c == " " else c) for c in s)


def _emojify(s):
    digits = ["0️⃣", "1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣"]
    out = []
    for c in s.lower():
        if "a" <= c <= "z":
            out.append(chr(0x1F1E6 + ord(c) - 97))
        elif c.isdigit():
            out.append(digits[int(c)])
        elif c == " ":
            out.append("   ")
        else:
            out.append(c)
    return " ".join(out)


def _bubble(s):
    return "".join(chr(0x24D0 + ord(c) - 97) if "a" <= c <= "z" else chr(0x24B6 + ord(c) - 65) if "A" <= c <= "Z"
                   else chr(0x2460 + ord(c) - 49) if "1" <= c <= "9" else c for c in s)


def _zalgo(s):
    return "".join(c + "".join(chr(random.randint(0x300, 0x36F)) for _ in range(random.randint(2, 5))) if c.strip() else c for c in s[:120])


def _keyboard(s, mapping):
    out, i = [], 0
    while i < len(s):
        if s[i:i + 2] in mapping:
            out.append(mapping[s[i:i + 2]])
            i += 2
            continue
        out.append(mapping.get(s[i].lower(), s[i]))
        i += 1
    return "".join(out)


def _caesar_shift(s, n):
    out = []
    for c in s:
        if c.isascii() and c.isalpha():
            base = 65 if c.isupper() else 97
            out.append(chr((ord(c) - base + n) % 26 + base))
        else:
            out.append(c)
    return "".join(out)


def _tatweel(s):
    return ARABIC_LETTER_RE.sub(lambda m: m.group(1) if m.group(1) in NO_CONNECT else m.group(1) + "ـ", s)


def _stutter(s):
    return " ".join(f"{w[0]}-{w}" if w and w[0].isalpha() else w for w in s.split())


def _shuffle_words(s):
    out = []
    for w in s.split():
        letters = list(w)
        random.shuffle(letters)
        out.append("".join(letters))
    return " ".join(out)


def _wc(s):
    return f"📝 الكلمات: {len(s.split())} | الأحرف: {len(s)} | بدون مسافات: {len(s.replace(' ', ''))} | الأسطر: {s.count(chr(10)) + 1}"


def _vowels(s):
    return f"🔤 حروف العلة: {sum(c.lower() in 'aeiouاوي' for c in s)}"


def _palin(s):
    t = re.sub(r"\W", "", s.lower())
    return "✅ نعم، النص متناظر (Palindrome)" if t and t == t[::-1] else "❌ ليس متناظراً"


def _unbinary(s):
    return bytes(int(b, 2) for b in s.split()).decode("utf-8")


def _unmorse(s):
    return "".join(UNMORSE.get(w, "?") for w in s.split(" ")).replace("/", " ")


def _snake(s):
    return re.sub(r"[\s\-]+", "_", s.strip()).lower()


def _camel(s):
    w = re.split(r"[\s_\-]+", s.strip())
    return w[0].lower() + "".join(x.capitalize() for x in w[1:])


TEXT_TOOLS: Dict[str, Tuple[Callable[[str], str], str, List[str]]] = {
    "reverse": (lambda s: s[::-1], "عكس النص", ["عكس"]),
    "mock": (_mock, "كتابة ساخرة (SpOnGeBoB)", ["sarcasm"]),
    "uwu": (_uwu, "تحويل النص إلى UwU", ["owo"]),
    "clap": (lambda s: " 👏 ".join(s.split()), "تصفيق بين الكلمات", []),
    "vaporwave": (_fullwidth, "نص عريض Vaporwave", ["wide", "fullwidth"]),
    "leet": (lambda s: s.translate(LEET), "كتابة Leet (h4ck3r)", ["l33t"]),
    "morse": (lambda s: " ".join(MORSE.get(c, c) for c in s.lower()), "تحويل إلى مورس", []),
    "unmorse": (_unmorse, "فك شيفرة مورس", []),
    "tobinary": (lambda s: " ".join(format(b, "08b") for b in s.encode()), "تحويل إلى ثنائي", ["binary"]),
    "frombinary": (_unbinary, "من ثنائي إلى نص", ["unbinary"]),
    "tohex": (lambda s: s.encode().hex(" "), "تحويل إلى Hex", ["hex"]),
    "fromhex": (lambda s: bytes.fromhex(s).decode("utf-8"), "من Hex إلى نص", ["unhex"]),
    "b64encode": (lambda s: base64.b64encode(s.encode()).decode(), "تشفير Base64", ["b64e", "base64"]),
    "b64decode": (lambda s: base64.b64decode(s.encode(), validate=True).decode("utf-8"), "فك Base64", ["b64d"]),
    "rot13": (lambda s: _caesar_shift(s, 13), "تشفير ROT13", []),
    "atbash": (lambda s: "".join(chr(155 - ord(c)) if c.isascii() and c.isupper() else chr(219 - ord(c)) if c.isascii() and c.islower() else c for c in s), "شيفرة Atbash", []),
    "upper": (lambda s: s.upper(), "أحرف كبيرة", []),
    "lower": (lambda s: s.lower(), "أحرف صغيرة", []),
    "title": (lambda s: s.title(), "أول حرف كبير لكل كلمة", ["capitalize"]),
    "swapcase": (lambda s: s.swapcase(), "عكس حالة الأحرف", []),
    "snakecase": (_snake, "snake_case", []),
    "kebabcase": (lambda s: _snake(s).replace("_", "-"), "kebab-case", []),
    "camelcase": (_camel, "camelCase", []),
    "spaced": (lambda s: " ".join(s), "مسافة بين كل حرف", ["spread"]),
    "emojify": (_emojify, "تحويل الحروف لإيموجي", ["regional"]),
    "bubble": (_bubble, "حروف فقاعية ⓑⓤⓑⓑⓛⓔ", []),
    "smallcaps": (lambda s: "".join(SMALLCAPS.get(c, c) for c in s.lower()), "ᴀʜʀᴜꜰ ꜱɢʜɪʀᴀ", []),
    "upsidedown": (lambda s: "".join(FLIPMAP.get(c, c) for c in s.lower())[::-1], "نص مقلوب ɹǝʌǝɹ", ["flipped"]),
    "zalgo": (_zalgo, "نص مشوّه Z̷a̷l̷g̷o̷", ["glitch"]),
    "strike": (lambda s: "".join(c + "\u0336" for c in s), "نص مشطوب", []),
    "underline": (lambda s: "".join(c + "\u0332" for c in s), "نص تحته خط", []),
    "shout": (lambda s: s.upper() + "!!!", "صراخ", []),
    "whisper": (lambda s: "*" + s.lower() + "...*", "همس", []),
    "stutter": (_stutter, "تأتأة", []),
    "shuffleword": (_shuffle_words, "خلط حروف الكلمات", []),
    "sortwords": (lambda s: " ".join(sorted(s.split(), key=str.lower)), "ترتيب الكلمات أبجدياً", []),
    "revwords": (lambda s: " ".join(s.split()[::-1]), "عكس ترتيب الكلمات", []),
    "nospace": (lambda s: "".join(s.split()), "حذف المسافات", []),
    "wordcount": (_wc, "إحصائيات النص", ["wc", "count"]),
    "vowelcount": (_vowels, "عدد حروف العلة", []),
    "palindrome": (_palin, "هل النص متناظر؟", []),
    "ascii": (lambda s: " ".join(str(ord(c)) for c in s), "أكواد ASCII/Unicode", ["ord"]),
    "urlencode": (lambda s: urllib.parse.quote(s), "ترميز URL", []),
    "urldecode": (lambda s: urllib.parse.unquote(s), "فك ترميز URL", []),
    "htmlescape": (lambda s: html.escape(s), "تهريب HTML", []),
    "md5": (lambda s: hashlib.md5(s.encode()).hexdigest(), "تجزئة MD5", []),
    "sha1": (lambda s: hashlib.sha1(s.encode()).hexdigest(), "تجزئة SHA-1", []),
    "sha256": (lambda s: hashlib.sha256(s.encode()).hexdigest(), "تجزئة SHA-256", []),
    "sha512": (lambda s: hashlib.sha512(s.encode()).hexdigest(), "تجزئة SHA-512", []),
    "crc32": (lambda s: format(zlib.crc32(s.encode()) & 0xFFFFFFFF, "08x"), "تجزئة CRC32", []),
    "en2ar": (lambda s: _keyboard(s, EN2AR), "تصحيح كتابة إنجليزي بلوحة عربية", ["ar_fix", "تصحيح"]),
    "ar2en": (lambda s: _keyboard(s, AR2EN), "تصحيح كتابة عربي بلوحة إنجليزية", ["en_fix"]),
    "arnum": (lambda s: s.translate(AR_DIGITS), "أرقام عربية ٠١٢", []),
    "ennum": (lambda s: s.translate(EN_DIGITS), "أرقام إنجليزية 012", []),
    "notashkeel": (lambda s: TASHKEEL_RE.sub("", s), "حذف التشكيل", ["بدون_تشكيل"]),
    "tatweel": (_tatweel, "تطويل الحروف العربية (مـــــــدّ)", ["مد"]),
    "frame": (lambda s: f"꧁༺ {s} ༻꧂", "زخرفة بإطار", ["زخرفة"]),
    "stars": (lambda s: f"✦•·····• {s} •·····•✦", "زخرفة نجوم", []),
    "hearts": (lambda s: f"♡ ˚｡⋆ {s} ⋆｡˚ ♡", "زخرفة قلوب", []),
}


def _text_cb(func, label):
    async def cb(self, ctx, *, text: Optional[str] = None):
        text = await get_input_text(ctx, text)
        if not text:
            return await reply_err(ctx, f"اكتب النص بعد الأمر أو رد على رسالة. مثال: `{ctx.clean_prefix}{ctx.invoked_with} نص`")
        try:
            out = func(text[:1500])
        except Exception:
            return await reply_err(ctx, "تعذر تحويل هذا النص بهذه الأداة (مدخل غير صالح).")
        if not out:
            return await reply_err(ctx, "النتيجة فارغة.")
        await ctx.send(clean_text(out, 1900), allowed_mentions=NO_PING)
    return cb


async def _caesar_cb(self, ctx, shift: commands.Range[int, -25, 25], *, text: str):
    await ctx.send(clean_text(_caesar_shift(text[:1500], shift)), allowed_mentions=NO_PING)


@register
class TextTools(commands.Cog):
    """أدوات تحويل وتشفير وزخرفة النصوص"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    install_commands(locals(), [(n, _text_cb(f, d), d, a) for n, (f, d, a) in TEXT_TOOLS.items()])
    install_commands(locals(), [("caesar", _caesar_cb, "تشفير قيصر: caesar <إزاحة> <نص>", [])])


# ═════════════ القياسات ═════════════
RATINGS = {
    "cool": ("😎", "الروعة"), "smart": ("🧠", "الذكاء"), "lucky": ("🍀", "الحظ"), "funny": ("🤣", "خفة الدم"),
    "handsome": ("😍", "الوسامة"), "pretty": ("💅", "الجمال"), "simp": ("🥺", "السمب"), "gamer": ("🎮", "الجيمر"),
    "sus": ("📮", "الشك (سَس)"), "rich": ("🤑", "الغنى"), "strong": ("💪", "القوة"), "brave": ("🦁", "الشجاعة"),
    "lazy": ("🛌", "الكسل"), "genius": ("🔬", "العبقرية"), "noob": ("🐣", "النوب"), "pro": ("🏆", "الاحتراف"),
    "kind": ("💖", "الطيبة"), "toxic": ("☣️", "السمية"), "nerd": ("🤓", "الدراسة والنيردية"), "chill": ("🧊", "الهدوء"),
    "crazy": ("🤪", "الجنون"), "hacker": ("💻", "الهكر"), "romantic": ("🌹", "الرومانسية"), "shy": ("🙈", "الخجل"),
    "loud": ("📢", "الصوت العالي"), "sleepy": ("😴", "النعاس"), "hungry": ("🍕", "الجوع"), "dramatic": ("🎭", "الدراما"),
    "royal": ("👑", "الملكية"), "ninja": ("🥷", "النينجا"),
}


def _daily_pct(uid: int, kind: str) -> int:
    seed = hashlib.md5(f"{uid}:{kind}:{datetime.date.today()}".encode()).hexdigest()
    return int(seed[:8], 16) % 101


def _rating_cb(kind: str, emoji: str, label: str):
    async def cb(self, ctx, member: Optional[discord.Member] = None):
        member = member or ctx.author
        p = _daily_pct(member.id, kind)
        e = make_embed(f"{emoji} مقياس {label}", f"**{discord.utils.escape_markdown(member.display_name)}**\n{progress_bar(p, 100, 15)} **{p}%**",
                       EMBED_COLOR)
        await ctx.send(embed=e)
    return cb


@register
class Ratings(commands.Cog):
    """مقاييس ممتعة تتغير يومياً"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    install_commands(locals(), [(f"how{k}", _rating_cb(k, e, l), f"مقياس {l} لعضو", []) for k, (e, l) in RATINGS.items()])

    @commands.command(name="ship", aliases=["love", "حب"], help="نسبة التوافق بين شخصين")
    async def ship(self, ctx, a: discord.Member, b: Optional[discord.Member] = None):
        b = b or ctx.author
        ids = sorted([a.id, b.id])
        p = int(hashlib.md5(f"{ids[0]}:{ids[1]}".encode()).hexdigest()[:6], 16) % 101
        msg = "💔 لا أمل" if p < 25 else "🙂 صداقة جميلة" if p < 50 else "💕 علاقة واعدة" if p < 80 else "💞 توأم الروح!"
        name = a.display_name[: len(a.display_name) // 2] + b.display_name[len(b.display_name) // 2:]
        await ctx.send(embed=make_embed("💘 مقياس التوافق", f"**{discord.utils.escape_markdown(a.display_name)}** ❤️ **{discord.utils.escape_markdown(b.display_name)}**\n"
                                        f"{progress_bar(p, 100, 15)} **{p}%**\n{msg}\nاسم الثنائي: **{discord.utils.escape_markdown(name)}**", 0xFF69B4))

    @commands.command(name="rate", aliases=["قيم"], help="قيّم أي شيء من 10")
    async def rate(self, ctx, *, thing: str):
        n = int(hashlib.md5(thing.lower().encode()).hexdigest()[:4], 16) % 11
        await ctx.send(embed=make_embed("⭐ التقييم", f"**{truncate(clean_text(thing), 100)}**\nتقييمي: **{n}/10** {'⭐' * n}"), allowed_mentions=NO_PING)

    @commands.command(name="iq", aliases=["ذكاء"], help="قياس الـ IQ (للمزح)")
    async def iq(self, ctx, member: Optional[discord.Member] = None):
        member = member or ctx.author
        v = 60 + _daily_pct(member.id, "iq") * 1.4
        await ctx.send(embed=make_embed("🧠 IQ", f"**{discord.utils.escape_markdown(member.display_name)}** — **{int(v)}**"))

    @commands.command(name="luck", aliases=["حظي"], help="حظك اليوم")
    async def luck(self, ctx):
        p = _daily_pct(ctx.author.id, "luck")
        txt = "اليوم يومك! 🌟" if p > 75 else "يوم عادي 🙂" if p > 40 else "خذ حذرك اليوم ⚠️"
        await ctx.send(embed=make_embed("🍀 حظك اليوم", f"{progress_bar(p, 100, 15)} **{p}%**\n{txt}"))

    @commands.command(name="compatibility", aliases=["توافق"], help="توافق الأبراج أو الأسماء: compatibility اسم1 اسم2")
    async def compatibility(self, ctx, a: str, b: str):
        p = int(hashlib.md5("".join(sorted([a.lower(), b.lower()])).encode()).hexdigest()[:4], 16) % 101
        await ctx.send(embed=make_embed("🔮 التوافق", f"**{truncate(clean_text(a), 30)}** & **{truncate(clean_text(b), 30)}**\n{progress_bar(p, 100, 15)} **{p}%**"), allowed_mentions=NO_PING)


# ═════════════ الترفيه ═════════════
FUN_LISTS: Dict[str, Tuple[str, str, List[str]]] = {
    "compliment": ("💐", "مجاملة", ["وجودك يضيء السيرفر!", "أنت من أروع الأعضاء هنا.", "ابتسامتك معدية 😄", "ذكاؤك مبهر!", "أنت شخص يُعتمد عليه.",
                                    "خفة دمك لا تُقاوم.", "أنت نجم هذا المكان ⭐", "حضورك يعطي طاقة إيجابية.", "أنت مصدر إلهام للجميع.", "تفكيرك مختلف ومميز."]),
    "roast": ("🔥", "تحميس خفيف", ["واي فاي بيتكم أسرع من ردّك على الرسائل 😂", "أنت تتأخر حتى على أوقات الراحة!", "حتى الـ Loading يمل منك 🐌",
                                    "لو الكسل رياضة كنت بطل العالم 🏆", "ذاكرتك مثل الـ RAM بدون كهرباء.", "تلعب بحماس بس النتيجة دايماً صفر 😅",
                                    "أنت الشخص الوحيد اللي يتأخر عن رسالة بوت!", "نكتتك قديمة أكثر من الدينصورات 🦖"]),
    "pickup": ("🌹", "كلمة غزل", ["لو كنت نجمة لسطعت أكثر من كل السماء ✨", "هل أنت قهوتي؟ لأني لا أبدأ يومي بدونك ☕", "وجودك يجمّل أي سيرفر 💫",
                                   "اسمك أحلى كلمة في قاموسي 📖", "لو الحياة لعبة، فأنت مرحلتي المفضلة 🎮"]),
    "joke": ("😂", "نكتة", ["مرة واحد غبي اشترى سيارة حمراء عشان إذا انخبصت ما يبين الدم 😂", "ليش الكمبيوتر راح للدكتور؟ عشان عنده فيروس 🦠",
                           "واحد قال لصاحبه: أنا أحبك. قال: وأنا أكرهك. قال: طيب اتفقنا نبقى أصحاب!", "مرة طفل سأل أبوه: ليش القمر ما يكبر؟ قال: لأنه بدر!",
                           "مرة واحد نام في الباص؟ قال للسواق: صحيني عند المحطة، قال: وأنت مين؟ 😴", "الأستاذ: ما هو الشيء الذي يمشي بلا أرجل؟ الطالب: المطر!",
                           "ليش الحرامي جلس عند الكاشير؟ لأنه يبي يسرق الأضواء!", "ليش البحر مالح؟ لأن السمك يبكي عشان الصيادين 🐟"]),
    "fact": ("📚", "معلومة", ["الأخطبوط له ثلاثة قلوب 🐙", "العسل لا يفسد أبداً 🍯", "قلب الجمبري في رأسه 🦐", "الموز مشع قليلاً بسبب البوتاسيوم 🍌",
                              "الزرافة لا تملك أحبالاً صوتية 🦒", "يوم الزهرة أطول من سنتها 🪐", "النمل لا ينام أبداً 🐜", "أصغر عظمة في الجسم داخل الأذن 👂",
                              "البرق أسخن من سطح الشمس ⚡", "الدلافين تنادي بعضها بأسماء 🐬", "البطريق يقترح بحصاة على من يحب 🐧", "قلب الحوت الأزرق بحجم سيارة صغيرة 🐋"]),
    "quote": ("💭", "اقتباس", ["\"من جدّ وجد ومن زرع حصد.\"", "\"الوقت كالسيف إن لم تقطعه قطعك.\"", "\"العلم في الصغر كالنقش على الحجر.\"",
                               "\"ما نيل المطالب بالتمني ولكن تؤخذ الدنيا غلابا.\"", "\"لا تؤجل عمل اليوم إلى الغد.\"", "\"الصديق وقت الضيق.\"",
                               "\"اطلبوا العلم من المهد إلى اللحد.\"", "\"رُبّ ضارة نافعة.\"", "\"خير الكلام ما قلّ ودلّ.\""]),
    "truth": ("🫢", "سؤال صراحة", ["ما أكثر موقف محرج مر عليك؟", "من آخر شخص بحثت عنه في السوشال ميديا؟", "ما أكبر كذبة قلتها؟", "ما أغرب عادة عندك؟",
                                   "هل سبق وتجاهلت رسالة صديق عمداً؟", "ما أسوأ هدية استلمتها؟", "ما الشيء الذي تخاف منه سراً؟", "ما أكثر شيء ندمت عليه؟",
                                   "ما آخر شيء بحثت عنه في جوجل؟", "من أكثر شخص تثق فيه هنا؟"]),
    "dare": ("😈", "تحدي جرأة", ["غيّر اسمك في السيرفر لشيء مضحك لمدة ساعة!", "أرسل آخر صورة في معرضك (المناسبة).", "تكلم بلهجة غريبة لمدة 5 دقائق.",
                                 "اكتب رسالة شعرية لأي عضو.", "قلّد صوت حيوان في الروم الصوتي 🐔", "أرسل أغرب إيموجي عندك 10 مرات.",
                                 "غنّي أغنية في الصوتي!", "اكتب بالمقلوب لمدة 3 رسائل.", "اذكر 5 أشياء تحبها في العضو الذي قبلك."]),
    "wyr": ("🤔", "هل تفضل", ["هل تفضل الطيران أم الاختفاء؟", "هل تفضل أن تعيش في الماضي أم المستقبل؟", "هل تفضل لا تنام أبداً أم تنام طوال الوقت؟",
                              "هل تفضل أن تكون غنياً ووحيداً أم فقيراً ومحبوباً؟", "هل تفضل قراءة الأفكار أم إيقاف الزمن؟", "هل تفضل الشتاء الدائم أم الصيف الدائم؟",
                              "هل تفضل تخسر هاتفك أم حاسوبك؟", "هل تفضل بيتاً في الغابة أم على الشاطئ؟"]),
    "nhie": ("🙋", "أنا لم أفعل قط", ["أنا لم أنم في الصف قط.", "أنا لم أتأخر عن موعد قط.", "أنا لم أتصل برقم خطأ قط.", "أنا لم أضحك في موقف لا يُضحك فيه قط.",
                                      "أنا لم أنسَ اسم شخص أمامه قط.", "أنا لم أسهر للفجر على لعبة قط.", "أنا لم أرسل رسالة للشخص الخطأ قط."]),
    "topic": ("💬", "موضوع نقاش", ["ما أفضل لعبة لعبتها هذا العام؟", "لو كان عندك قوة خارقة، ماذا ستكون؟", "ما أفضل مكان زرته؟", "ما أكلتك المفضلة؟",
                                   "لو عندك مليون دولار، ماذا تفعل؟", "ما أفضل فيلم شاهدته؟", "ما هو حلمك الكبير؟", "ما الشيء الذي يضايقك بسرعة؟"]),
    "advice": ("🧭", "نصيحة", ["اشرب ماءً أكثر 💧", "نم مبكراً هذه الليلة 😴", "ابدأ بالمهمة الأصعب أولاً.", "لا تقارن نفسك بالآخرين.",
                               "خذ استراحة من الشاشة 👀", "ابتسم، فهي صدقة 😊", "رتّب مكتبك ورتّب أفكارك.", "تعلّم شيئاً جديداً كل يوم 📚"]),
    "motivation": ("🔥", "تحفيز", ["أنت أقوى مما تظن! 💪", "كل خطوة تقرّبك من هدفك 🚀", "لا تستسلم الآن، النجاح قريب!", "الفشل مجرد تجربة جديدة.",
                                   "اليوم فرصة جديدة لتبدأ.", "ثق بنفسك وكمّل!", "الإصرار يصنع المستحيل 🌟"]),
    "fortune": ("🔮", "حظك", ["ستسمع خبراً سعيداً قريباً 📩", "فرصة جديدة تطرق بابك 🚪", "صديق قديم سيعود لحياتك 🤝", "يوم موفق في العمل 💼",
                              "احذر من القرارات المتسرعة ⚠️", "مفاجأة جميلة في انتظارك 🎁", "ستكسب مبلغاً غير متوقع 💰"]),
    "excuse": ("🙄", "عذر جاهز", ["النت فصل فجأة!", "كان بطاريتي خلصت 🔋", "كنت نايم وما سمعت.", "القطة مشت على الكيبورد 🐱",
                                  "الكهرباء انقطعت!", "كنت أحدّث الويندوز من ساعتين 🪟", "السيرفر كان نازل!"]),
    "proverb": ("📜", "مثل", ["الحاجة أم الاختراع.", "الطيور على أشكالها تقع.", "اللي ما يعرف الصقر يشويه.", "الجار قبل الدار.", "يد واحدة لا تصفق.",
                              "كل إناء بما فيه ينضح.", "القناعة كنز لا يفنى.", "من سار على الدرب وصل."]),
    "riddle": ("🧩", "لغز", ["شيء له أسنان ولا يعض؟ ||المشط||", "شيء يكتب ولا يقرأ؟ ||القلم||", "شيء كلما أخذت منه كبر؟ ||الحفرة||",
                             "له عين ولا يرى؟ ||الإبرة||", "يمشي بلا أرجل ويبكي بلا عين؟ ||السحاب||", "بيت ليس فيه أبواب ولا نوافذ؟ ||بيت الشعر||",
                             "شيء إذا أكلته كله بقيت أنت جائعاً؟ ||الكلام||"]),
    "name": ("🏷️", "اسم عشوائي", ["شادو", "نينجا", "فينيكس", "ذيب", "ليجند", "كابتن", "أسطورة", "بروفيسور", "تايغر", "ستورم", "دارك", "ميغا"]),
}


def _list_cb(emoji: str, label: str, items: List[str]):
    async def cb(self, ctx):
        await ctx.send(embed=make_embed(f"{emoji} {label}", random.choice(items), random.choice(ACTION_COLORS)))
    return cb


EMOTES = {
    "tableflip": "(╯°□°）╯︵ ┻━┻", "unflip": "┬─┬ ノ( ゜-゜ノ)", "shrugface": "¯\\_(ツ)_/¯", "lenny": "( ͡° ͜ʖ ͡°)",
    "disapprove": "ಠ_ಠ", "bear": "ʕ•ᴥ•ʔ", "cute": "(｡◕‿◕｡)", "gimme": "༼ つ ◕_◕ ༽つ", "happyface": "(ﾉ◕ヮ◕)ﾉ*:･ﾟ✧",
    "sadface": "(╥﹏╥)", "angryface": "(╬ Ò﹏Ó)", "sparkles": "✧･ﾟ: *✧･ﾟ:*", "fightface": "(ง'̀-'́)ง", "dance_emote": "┏(・o･)┛♪",
    "hideface": "┬┴┬┴┤(･_├┬┴┬┴", "magic": "(∩｀-´)⊃━☆ﾟ.*･｡ﾟ", "cool_emote": "(⌐■_■)", "love_emote": "(◍•ᴗ•◍)❤", "sleepy_emote": "(－_－) zzZ",
}


def _emote_cb(art: str):
    async def cb(self, ctx):
        await ctx.send(art)
    return cb


FUN_APIS = {
    "cat": ("🐱", "https://api.thecatapi.com/v1/images/search", lambda d: d[0]["url"], ["قطة"]),
    "dog": ("🐶", "https://dog.ceo/api/breeds/image/random", lambda d: d["message"], ["كلب"]),
    "fox": ("🦊", "https://randomfox.ca/floof/", lambda d: d["image"], ["ثعلب"]),
    "duck": ("🦆", "https://random-d.uk/api/v2/random", lambda d: d["url"], ["بطة"]),
    "meme": ("😹", "https://meme-api.com/gimme", lambda d: d["url"], ["ميمز"]),
}


def _api_cb(emoji: str, url: str, getter):
    async def cb(self, ctx):
        data = await http_json(self.bot, url)
        try:
            img = getter(data)
        except (TypeError, KeyError, IndexError):
            return await reply_err(ctx, "الخدمة غير متاحة الآن، حاول لاحقاً.")
        await ctx.send(embed=make_embed(emoji, None, random.choice(ACTION_COLORS)).set_image(url=img))
    return cb


KILLS = ["{a} رمى {b} من فوق برج إيفل 🗼", "{a} أطعم {b} حلويات منتهية الصلاحية 🍰", "{a} أرسل {b} إلى المريخ بدون عودة 🚀",
         "{a} ضرب {b} بسمكة عملاقة 🐟", "{a} جعل {b} يشاهد فيديوهات إعلانات لـ 10 ساعات 📺", "{a} قال نكتة سيئة جداً وسقط {b} من الضحك 💀",
         "{a} دفع {b} داخل حمام سباحة من الجيلي 🟢"]
FIGHTS = ["{a} يضرب {b} بوسادة! 🛏️", "{b} يتفادى ويرد بلكمة كرتونية 🥊", "{a} يستخدم حركة الكاراتيه 🥋", "{b} يلقي ماءً على {a} 💦",
          "{a} يسقط على الأرض من التعب 😵", "{b} يرقص منتصراً 🕺"]


@register
class Fun(commands.Cog):
    """ترفيه: نكت، معلومات، صور حيوانات، وأكثر"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    install_commands(locals(), [(n, _list_cb(e, l, items), f"{l} عشوائي", []) for n, (e, l, items) in FUN_LISTS.items()])
    install_commands(locals(), [(n, _emote_cb(a), f"إيموت نصي {a}", []) for n, a in EMOTES.items()])
    install_commands(locals(), [(n, _api_cb(e, u, g), f"صورة {n} عشوائية", al) for n, (e, u, g, al) in FUN_APIS.items()])

    @commands.command(name="choose", aliases=["اختر"], help="اختر بين خيارات: choose خيار1 | خيار2 | خيار3")
    async def choose(self, ctx, *, options: str):
        opts = [o.strip() for o in re.split(r"[|،,]|\sأو\s|\sor\s", options) if o.strip()]
        if len(opts) < 2:
            return await reply_err(ctx, "اكتب خيارين على الأقل مفصولة بـ `|`")
        await ctx.send(embed=make_embed("🎯 اخترت", f"**{truncate(clean_text(random.choice(opts)), 200)}**"), allowed_mentions=NO_PING)

    @commands.command(name="roll", aliases=["نرد_عادي"], help="رمي نرد: roll 2d6 أو roll 20")
    async def roll(self, ctx, spec: str = "1d6"):
        m = re.fullmatch(r"(?:(\d{1,2})d)?(\d{1,4})", spec.lower())
        if not m:
            return await reply_err(ctx, "الصيغة: `2d6` أو `20`")
        n, sides = int(m.group(1) or 1), int(m.group(2))
        if not (1 <= n <= 20 and 2 <= sides <= 1000):
            return await reply_err(ctx, "حدود: 1-20 نرد و 2-1000 وجه.")
        rolls = [random.randint(1, sides) for _ in range(n)]
        await ctx.send(embed=make_embed("🎲 النرد", f"{' + '.join(map(str, rolls))} = **{sum(rolls)}**"))

    @commands.command(name="flip", aliases=["عملة_سريعة"], help="قلب عملة")
    async def flip(self, ctx):
        await ctx.send(random.choice(["🪙 **صورة**", "🔘 **كتابة**"]))

    @commands.command(name="rng", aliases=["رقم"], help="رقم عشوائي: rng 1 100")
    async def rng(self, ctx, low: int = 1, high: int = 100):
        if low > high:
            low, high = high, low
        await ctx.send(embed=make_embed("🔢 رقم عشوائي", f"**{random.randint(low, high):,}**"))

    @commands.command(name="kill", aliases=["اقتل"], help="قتل كرتوني مضحك")
    async def kill(self, ctx, member: discord.Member):
        await ctx.send(embed=make_embed("☠️", random.choice(KILLS).format(a=f"**{ctx.author.display_name}**", b=f"**{member.display_name}**"), ERR_COLOR))

    @commands.command(name="fight", aliases=["عراك"], help="معركة كرتونية مضحكة")
    async def fight(self, ctx, member: discord.Member):
        a, b = f"**{ctx.author.display_name}**", f"**{member.display_name}**"
        lines = [random.choice(FIGHTS).format(a=a, b=b) for _ in range(3)]
        winner = random.choice([a, b])
        await ctx.send(embed=make_embed("🥊 معركة!", "\n".join(lines) + f"\n\n🏆 الفائز: {winner}", WARN_COLOR))

    @commands.command(name="pickuser", aliases=["عضو_عشوائي"], help="اختيار عضو عشوائي")
    @commands.guild_only()
    async def pickuser(self, ctx):
        m = random.choice([x for x in ctx.guild.members if not x.bot] or [ctx.author])
        await ctx.send(embed=make_embed("🎯 العضو المختار", m.mention))

    @commands.command(name="teams", aliases=["فرق"], help="تقسيم أسماء لفرق: teams 2 أحمد سعد علي خالد")
    async def teams(self, ctx, count: commands.Range[int, 2, 10], *names: str):
        names = list(names)
        if len(names) < count:
            return await reply_err(ctx, "الأسماء أقل من عدد الفرق.")
        random.shuffle(names)
        lines = [f"**الفريق {i + 1}:** " + "، ".join(clean_text(n, 30) for n in names[i::count]) for i in range(count)]
        await ctx.send(embed=make_embed("👥 الفرق", "\n".join(lines)), allowed_mentions=NO_PING)

    @commands.command(name="randomcolor", aliases=["لون_عشوائي"], help="لون عشوائي")
    async def randomcolor(self, ctx):
        c = random.randint(0, 0xFFFFFF)
        await ctx.send(embed=make_embed("🎨 لون عشوائي", f"HEX: `#{c:06X}`\nRGB: `{(c >> 16) & 255}, {(c >> 8) & 255}, {c & 255}`", c))

    @commands.command(name="horoscope", aliases=["برج"], help="حظ برجك: horoscope الحمل")
    async def horoscope(self, ctx, *, sign: str):
        signs = ["الحمل", "الثور", "الجوزاء", "السرطان", "الأسد", "العذراء", "الميزان", "العقرب", "القوس", "الجدي", "الدلو", "الحوت"]
        sign = sign.strip().replace("ال", "", 1) if sign.strip() not in signs else sign.strip()
        found = next((s for s in signs if sign in s), None)
        if not found:
            return await reply_err(ctx, "الأبراج: " + "، ".join(signs))
        seed = random.Random(f"{found}{datetime.date.today()}")
        txt = seed.choice(FUN_LISTS["fortune"][2])
        love, work = seed.randint(40, 100), seed.randint(40, 100)
        await ctx.send(embed=make_embed(f"♈ برج {found}", f"{txt}\n\n❤️ الحب: {progress_bar(love, 100, 10)} {love}%\n💼 العمل: {progress_bar(work, 100, 10)} {work}%", 0x9B59B6))

    @commands.command(name="catfact", aliases=["حقيقة_قطط"], help="معلومة عن القطط")
    async def catfact(self, ctx):
        d = await http_json(self.bot, "https://catfact.ninja/fact")
        await ctx.send(embed=make_embed("🐱 معلومة", (d or {}).get("fact", "الخدمة غير متاحة الآن.")))

    @commands.command(name="adviceslip", aliases=["نصيحة_انجليزية"], help="نصيحة عشوائية بالإنجليزية")
    async def adviceslip(self, ctx):
        d = await http_json(self.bot, "https://api.adviceslip.com/advice")
        await ctx.send(embed=make_embed("🧭 Advice", ((d or {}).get("slip") or {}).get("advice", "الخدمة غير متاحة الآن.")))


# ═══════════════════════════════════════════════════════════════════════
#  قسم المقالب (Pranks) 🤡
#  - انتحال بروفايل عبر Webhook (اسم + صورة العضو) للمزاح
#  - مقالب وهمية (حظر/هاك/نيترو...) كلها موسومة بأنها "مقلب"
#  ضوابط الأمان:
#   1) افتراضياً للطاقم فقط (يمكن فتحها للجميع أو لرتب محددة)
#   2) أي عضو يقدر يمنع نفسه من المقالب: prankoptout
#   3) لا يمكن انتحال المالك/الإدارة/البوتات إلا بواسطة أدمن
#   4) كل رسالة تُسجَّل (من نفّذها + على من + المحتوى) في قاعدة البيانات وروم اللوق
#   5) لا منشن (everyone/here/رتب/أعضاء) داخل رسائل الانتحال + حظر روابط الدعوة والتوكنات
#   6) رسائل الويب هوك يظهر عليها وسم APP من ديسكورد نفسه
# ═══════════════════════════════════════════════════════════════════════
WEBHOOK_NAME = "Legend Prank"
FAKE_FOOTER = "😂 هذا مقلب! لا تقلق — بواسطة {name}"
BAD_NAME_RE = re.compile(r"(clyde|discord)", re.I)
MENTION_ID_RE = re.compile(r"^<@!?(\d{15,21})>\s*:?\s*(.+)$", re.S)


class GiftView(discord.ui.View):
    def __init__(self, prankster: discord.Member, kind: str):
        super().__init__(timeout=900)
        self.prankster, self.kind = prankster, kind

    @discord.ui.button(label="استلام الهدية", emoji="🎁", style=discord.ButtonStyle.success)
    async def claim(self, interaction: discord.Interaction, button: discord.ui.Button):
        button.disabled = True
        button.label = "تم مقلبك 🤡"
        await interaction.response.edit_message(view=self)
        await interaction.followup.send(
            f"🤡 {interaction.user.mention} ضغط على الزر وانمقلب! ما فيه {self.kind} 😂 — مقلب من **{discord.utils.escape_markdown(self.prankster.display_name)}**",
            allowed_mentions=discord.AllowedMentions(users=True))
        self.stop()


@register
class Pranks(commands.Cog):
    """مقالب ممتعة: انتحال عبر ويب هوك + مقالب وهمية (بضوابط أمان)"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.hooks: Dict[int, discord.Webhook] = {}

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    def g(self, gid, key, default=None):
        return self.bot.db.get(gid, f"pr:{key}", default)

    # ───────────── البوابة الأمنية ─────────────
    async def gate(self, ctx, target: Optional[discord.abc.User] = None, impersonate: bool = False) -> bool:
        gid = ctx.guild.id
        if not self.g(gid, "on", True):
            await reply_err(ctx, "قسم المقالب معطل في هذا السيرفر.")
            return False
        chans = self.g(gid, "channels", [])
        if chans and ctx.channel.id not in chans:
            await reply_err(ctx, "المقالب غير مسموحة في هذا الروم. " + " ".join(f"<#{c}>" for c in chans[:5]))
            return False
        mode = self.g(gid, "mode", "staff")
        m = ctx.author
        perms = m.guild_permissions
        if perms.administrator or mode == "everyone":
            allowed = True
        elif mode == "staff":
            allowed = perms.manage_messages or perms.moderate_members
        elif mode == "roles":
            allowed = any(r.id in self.g(gid, "roles", []) for r in m.roles)
        else:
            allowed = False
        if not allowed:
            await reply_err(ctx, f"ليس لديك صلاحية استخدام المقالب (النمط الحالي: `{mode}`).")
            return False
        if target is not None:
            if target.bot:
                await reply_err(ctx, "لا يمكن تنفيذ مقالب على البوتات.")
                return False
            if self.bot.db.one("SELECT 1 FROM prank_optout WHERE guild_id=? AND user_id=?", (gid, target.id)):
                await reply_err(ctx, f"{target.display_name} اختار عدم تلقي المقالب (optout) 🙏")
                return False
            if impersonate and target.id != ctx.author.id and not m.guild_permissions.administrator:
                tm = target if isinstance(target, discord.Member) else ctx.guild.get_member(target.id)
                if target.id == ctx.guild.owner_id or (tm and (tm.guild_permissions.administrator or tm.guild_permissions.manage_guild
                                                               or tm.guild_permissions.manage_messages)):
                    await reply_err(ctx, "🚫 لا يمكن انتحال المالك أو الإدارة (يسمح لأدمن فقط).")
                    return False
        return True

    def sanitize(self, ctx, text: str) -> Optional[str]:
        text = text.strip()
        if not text:
            return None
        text = clean_text(text, 1500)
        if INVITE_RE.search(text):
            return None
        if URL_RE.search(text) and not ctx.author.guild_permissions.administrator:
            return None
        return text

    def safe_name(self, name: str) -> str:
        name = BAD_NAME_RE.sub(lambda m: m.group(0)[0] + "\u200b" + m.group(0)[1:], name).strip()[:80]
        return name or "User"

    async def get_hook(self, channel) -> Tuple[discord.Webhook, Optional[discord.Thread]]:
        thread = channel if isinstance(channel, discord.Thread) else None
        base = channel.parent if thread else channel
        if base.id in self.hooks:
            return self.hooks[base.id], thread
        for h in await base.webhooks():
            if h.user and h.user.id == self.bot.user.id and h.name == WEBHOOK_NAME and h.token:
                self.hooks[base.id] = h
                return h, thread
        h = await base.create_webhook(name=WEBHOOK_NAME, reason="Prank system")
        self.hooks[base.id] = h
        return h, thread

    async def hook_send(self, ctx, name: str, avatar: Optional[str], content: str):
        try:
            hook, thread = await self.get_hook(ctx.channel)
            kw = {"thread": thread} if thread else {}
            await hook.send(content=content, username=self.safe_name(name), avatar_url=avatar,
                            allowed_mentions=discord.AllowedMentions.none(), **kw)
        except discord.NotFound:   # الويب هوك حُذف يدوياً
            self.hooks.pop(ctx.channel.id, None)
            hook, thread = await self.get_hook(ctx.channel)
            await hook.send(content=content, username=self.safe_name(name), avatar_url=avatar,
                            allowed_mentions=discord.AllowedMentions.none(), **({"thread": thread} if thread else {}))

    def record(self, ctx, kind: str, target_id: int, content: str):
        self.bot.db.execute("INSERT INTO prank_log(guild_id,invoker_id,target_id,channel_id,kind,content,created) VALUES(?,?,?,?,?,?,?)",
                            (ctx.guild.id, ctx.author.id, target_id, ctx.channel.id, kind, content[:500], time.time()))

    async def log_prank(self, ctx, kind: str, target, content: str):
        self.record(ctx, kind, getattr(target, "id", 0), content)
        e = make_embed("🤡 سجل مقلب", color=PRANK_COLOR, timestamp=now_utc())
        e.add_field(name="المنفذ الحقيقي", value=f"{ctx.author.mention} (`{ctx.author.id}`)")
        e.add_field(name="النوع", value=kind)
        if target:
            e.add_field(name="الهدف", value=f"{getattr(target, 'mention', target)}")
        e.add_field(name="الروم", value=ctx.channel.mention)
        e.add_field(name="المحتوى", value=truncate(discord.utils.escape_markdown(content), 800) or "-", inline=False)
        await send_log(self.bot, ctx.guild, "prank_log", e)

    async def finish_user_msg(self, ctx):
        if ctx.interaction:
            await ctx.send("✅ تم", ephemeral=True)
        else:
            try:
                await ctx.message.delete()
            except discord.HTTPException:
                pass

    # ═════════ الانتحال عبر الويب هوك ═════════
    @hybrid(name="sayas", aliases=["انتحل", "talkas"], description="اجعل رسالة تظهر باسم وصورة عضو (للمزاح)")
    @commands.bot_has_permissions(manage_webhooks=True)
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def sayas(self, ctx, member: discord.Member, *, message: str):
        """يرسل رسالة عبر Webhook باسم العضو وصورته. مثال: sayas @عضو مرحبا"""
        if not await self.gate(ctx, member, impersonate=True):
            return
        text = self.sanitize(ctx, message)
        if not text:
            return await reply_err(ctx, "رسالة غير صالحة (فارغة، أو فيها رابط دعوة/رابط غير مسموح).")
        if ctx.interaction:
            await ctx.defer(ephemeral=True)
        await self.hook_send(ctx, member.display_name, member.display_avatar.url, text)
        await self.log_prank(ctx, "sayas", member, text)
        await self.finish_user_msg(ctx)

    @commands.command(name="sayasname", aliases=["انتحل_اسم"], help="رسالة باسم وصورة مخصصة: sayasname اسم | [رابط صورة https] | الرسالة")
    @commands.bot_has_permissions(manage_webhooks=True)
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def sayasname(self, ctx, *, spec: str):
        if not await self.gate(ctx):
            return
        bits = [b.strip() for b in spec.split("|")]
        if len(bits) < 2:
            return await reply_err(ctx, "الصيغة: `sayasname الاسم | الرسالة` أو `sayasname الاسم | https://صورة | الرسالة`")
        name, avatar, msg = bits[0], None, " | ".join(bits[1:])
        if len(bits) >= 3 and HTTPS_RE.match(bits[1]):
            avatar, msg = bits[1], " | ".join(bits[2:])
        # منع انتحال أسماء أعضاء الإدارة بالاسم النصي
        low = name.lower()
        if not ctx.author.guild_permissions.administrator:
            for m in ctx.guild.members:
                if (m.guild_permissions.administrator or m.guild_permissions.manage_guild or m.id == ctx.guild.owner_id) and low in (m.display_name.lower(), m.name.lower()):
                    return await reply_err(ctx, "🚫 لا يمكن استخدام اسم أحد من الإدارة.")
        text = self.sanitize(ctx, msg)
        if not text:
            return await reply_err(ctx, "رسالة غير صالحة.")
        await self.hook_send(ctx, name, avatar, text)
        await self.log_prank(ctx, "sayasname", None, f"[{name}] {text}")
        await self.finish_user_msg(ctx)

    @commands.command(name="convo", aliases=["محادثة_وهمية"], help="محادثة وهمية: convo @أحمد: هلا || @سعد: هلا والله")
    @commands.bot_has_permissions(manage_webhooks=True)
    @commands.cooldown(1, 20, commands.BucketType.user)
    async def convo(self, ctx, *, script: str):
        segments = [s.strip() for s in script.split("||") if s.strip()][:6]
        if len(segments) < 2:
            return await reply_err(ctx, "الصيغة: `convo @عضو1: نص || @عضو2: نص || ...` (حتى 6 رسائل).")
        parsed = []
        for seg in segments:
            m = MENTION_ID_RE.match(seg)
            if not m:
                return await reply_err(ctx, f"الجزء غير صالح: `{truncate(seg, 40)}` — ابدأ بمنشن العضو.")
            member = ctx.guild.get_member(int(m.group(1)))
            if not member:
                return await reply_err(ctx, "عضو غير موجود في السيرفر.")
            if not await self.gate(ctx, member, impersonate=True):
                return
            text = self.sanitize(ctx, m.group(2))
            if not text:
                return await reply_err(ctx, "إحدى الرسائل غير صالحة.")
            parsed.append((member, text))
        try:
            await ctx.message.delete()
        except (discord.HTTPException, AttributeError):
            pass
        for member, text in parsed:
            await self.hook_send(ctx, member.display_name, member.display_avatar.url, text)
            await asyncio.sleep(1.2)
        await self.log_prank(ctx, "convo", None, " || ".join(f"{m.id}:{t}" for m, t in parsed))

    # ═════════ إعدادات المقالب ═════════
    @hgroup(name="prankset", aliases=["pranksettings"], description="إعدادات قسم المقالب")
    @commands.has_permissions(manage_guild=True)
    async def prankset(self, ctx):
        """عرض إعدادات المقالب"""
        await self.ps_status(ctx)

    @prankset.command(name="status", description="عرض الإعدادات")
    @commands.has_permissions(manage_guild=True)
    async def ps_status(self, ctx):
        gid = ctx.guild.id
        e = make_embed("🤡 إعدادات المقالب", color=PRANK_COLOR)
        e.add_field(name="الحالة", value="🟢 مفعل" if self.g(gid, "on", True) else "🔴 معطل")
        e.add_field(name="النمط", value=f"`{self.g(gid, 'mode', 'staff')}`")
        e.add_field(name="الرتب المسموحة", value=" ".join(f"<@&{r}>" for r in self.g(gid, "roles", [])) or "-")
        e.add_field(name="الرومات المسموحة", value=" ".join(f"<#{c}>" for c in self.g(gid, "channels", [])) or "كل الرومات")
        lg = self.bot.db.get(gid, "prank_log") or self.bot.db.get(gid, "logs")
        e.add_field(name="روم السجل", value=f"<#{lg}>" if lg else "❌ غير محدد")
        n = self.bot.db.one("SELECT COUNT(*) c FROM prank_optout WHERE guild_id=?", (gid,))["c"]
        e.add_field(name="رافضو المقالب", value=str(n))
        await ctx.send(embed=e)

    @prankset.command(name="enable", description="تفعيل قسم المقالب")
    @commands.has_permissions(manage_guild=True)
    async def ps_enable(self, ctx):
        self.bot.db.set(ctx.guild.id, "pr:on", True)
        await reply_ok(ctx, "تم تفعيل المقالب 🤡")

    @prankset.command(name="disable", description="تعطيل قسم المقالب")
    @commands.has_permissions(manage_guild=True)
    async def ps_disable(self, ctx):
        self.bot.db.set(ctx.guild.id, "pr:on", False)
        await reply_ok(ctx, "تم تعطيل المقالب.")

    @prankset.command(name="mode", description="من يستخدم المقالب: staff / roles / everyone")
    @commands.has_permissions(administrator=True)
    async def ps_mode(self, ctx, mode: Literal["staff", "roles", "everyone"]):
        self.bot.db.set(ctx.guild.id, "pr:mode", mode)
        await reply_ok(ctx, f"النمط: **{mode}**")

    @prankset.command(name="role", description="تبديل رتبة مسموحة (مع نمط roles)")
    @commands.has_permissions(administrator=True)
    async def ps_role(self, ctx, role: discord.Role):
        lst = self.g(ctx.guild.id, "roles", [])
        lst.remove(role.id) if role.id in lst else lst.append(role.id)
        self.bot.db.set(ctx.guild.id, "pr:roles", lst[:10])
        await reply_ok(ctx, f"{role.mention}: **{'مسموحة' if role.id in lst else 'محذوفة'}**")

    @prankset.command(name="channel", description="تبديل روم مسموح للمقالب (فارغ = كل الرومات)")
    @commands.has_permissions(administrator=True)
    async def ps_channel(self, ctx, channel: discord.TextChannel):
        lst = self.g(ctx.guild.id, "channels", [])
        lst.remove(channel.id) if channel.id in lst else lst.append(channel.id)
        self.bot.db.set(ctx.guild.id, "pr:channels", lst[:15])
        await reply_ok(ctx, f"{channel.mention}: **{'مسموح' if channel.id in lst else 'محذوف'}**")

    @prankset.command(name="log", description="تحديد روم سجل المقالب")
    @commands.has_permissions(manage_guild=True)
    async def ps_log(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "prank_log", channel.id)
        await reply_ok(ctx, f"سجل المقالب: {channel.mention}")

    @commands.command(name="prankoptout", aliases=["لا_مقالب"], help="امنع نفسك من أن تكون هدفاً للمقالب")
    async def prankoptout(self, ctx):
        self.bot.db.execute("INSERT OR IGNORE INTO prank_optout VALUES(?,?)", (ctx.guild.id, ctx.author.id))
        await reply_ok(ctx, "تم! لن يستطيع أحد تنفيذ مقالب عليك أو انتحالك 🙏")

    @commands.command(name="prankoptin", aliases=["اسمح_بالمقالب"], help="اسمح للآخرين بمقالبك مجدداً")
    async def prankoptin(self, ctx):
        self.bot.db.execute("DELETE FROM prank_optout WHERE guild_id=? AND user_id=?", (ctx.guild.id, ctx.author.id))
        await reply_ok(ctx, "تم السماح بالمقالب عليك 🤡")

    @commands.command(name="pranklogs", aliases=["سجل_المقالب"], help="آخر المقالب المنفذة (للطاقم)")
    @commands.has_permissions(manage_messages=True)
    async def pranklogs(self, ctx, member: Optional[discord.Member] = None):
        q, p = "SELECT * FROM prank_log WHERE guild_id=?", [ctx.guild.id]
        if member:
            q += " AND (invoker_id=? OR target_id=?)"
            p += [member.id, member.id]
        rows = self.bot.db.all(q + " ORDER BY id DESC LIMIT 60", tuple(p))
        lines = [f"`#{r['id']}` {ts_fmt(r['created'])} <@{r['invoker_id']}> — **{r['kind']}**"
                 + (f" ← <@{r['target_id']}>" if r["target_id"] else "") + f"\n┗ {truncate(discord.utils.escape_markdown(r['content']), 80)}" for r in rows]
        await paginate(ctx, build_pages("🤡 سجل المقالب", lines or ["لا شيء."], 6, PRANK_COLOR))

    # ═════════ مقالب وهمية (موسومة بأنها مقلب) ═════════
    def fake_embed(self, ctx, title: str, desc: str, color: int = ERR_COLOR) -> discord.Embed:
        e = make_embed(title, desc, color, timestamp=now_utc())
        e.set_footer(text=FAKE_FOOTER.format(name=ctx.author.display_name))
        return e

    async def fake_action(self, ctx, member: discord.Member, kind: str, title: str, desc: str, color: int = ERR_COLOR):
        if not await self.gate(ctx, member):
            return
        e = self.fake_embed(ctx, title, desc, color)
        e.set_thumbnail(url=member.display_avatar.url)
        await ctx.send(embed=e)
        await self.log_prank(ctx, kind, member, desc)

    @commands.command(name="fakeban", aliases=["حظر_وهمي"], help="حظر وهمي (مقلب)")
    async def fakeban(self, ctx, member: discord.Member, *, reason: str = "لأنه لطيف أكثر من اللازم"):
        await self.fake_action(ctx, member, "fakeban", "🔨 تم حظر عضو", f"**{discord.utils.escape_markdown(str(member))}** تم حظره!\nالسبب: {truncate(clean_text(reason), 200)}")

    @commands.command(name="fakekick", aliases=["طرد_وهمي"], help="طرد وهمي (مقلب)")
    async def fakekick(self, ctx, member: discord.Member, *, reason: str = "نسي يقول صباح الخير"):
        await self.fake_action(ctx, member, "fakekick", "👢 تم طرد عضو", f"**{discord.utils.escape_markdown(str(member))}** تم طرده!\nالسبب: {truncate(clean_text(reason), 200)}", WARN_COLOR)

    @commands.command(name="fakemute", aliases=["كتم_وهمي"], help="كتم وهمي (مقلب)")
    async def fakemute(self, ctx, member: discord.Member, *, duration: str = "999 سنة"):
        await self.fake_action(ctx, member, "fakemute", "🔇 تم كتم عضو", f"{member.mention} تم كتمه لمدة **{truncate(clean_text(duration), 40)}**!", WARN_COLOR)

    @commands.command(name="fakewarn", aliases=["انذار_وهمي"], help="تحذير وهمي (مقلب)")
    async def fakewarn(self, ctx, member: discord.Member, *, reason: str = "كثرة الضحك"):
        await self.fake_action(ctx, member, "fakewarn", "⚠️ تحذير #99", f"{member.mention} تلقى تحذيراً!\nالسبب: {truncate(clean_text(reason), 200)}\nالتحذير 99 من 100 قبل الحظر 😱", WARN_COLOR)

    @commands.command(name="fakeadmin", aliases=["ادمن_وهمي"], help="منح أدمن وهمي (مقلب)")
    async def fakeadmin(self, ctx, member: discord.Member):
        await self.fake_action(ctx, member, "fakeadmin", "👑 ترقية!", f"تهانينا {member.mention}! تم منحك رتبة **Administrator** 🎉\n(مجرد مقلب، لم يتغير شيء)", OK_COLOR)

    @commands.command(name="fakejail", aliases=["سجن_وهمي"], help="سجن وهمي (مقلب)")
    async def fakejail(self, ctx, member: discord.Member, *, years: str = "50"):
        await self.fake_action(ctx, member, "fakejail", "🚔 تم القبض عليه!", f"{member.mention} حُكم عليه بالسجن **{truncate(clean_text(years), 10)}** سنة بتهمة الضحك بصوت عالٍ 👮", ERR_COLOR)

    @commands.command(name="fakebalance", aliases=["رصيد_وهمي"], help="رصيد خيالي (مقلب)")
    async def fakebalance(self, ctx, member: Optional[discord.Member] = None):
        member = member or ctx.author
        if not await self.gate(ctx, member):
            return
        e = self.fake_embed(ctx, f"{CURRENCY} رصيد {member.display_name}", f"👛 المحفظة: **{random.randint(10, 99)} مليار**\n🏦 البنك: **{random.randint(100, 999)} تريليون**", WARN_COLOR)
        await ctx.send(embed=e)
        await self.log_prank(ctx, "fakebalance", member, "fake balance")

    @commands.command(name="fakelevel", aliases=["لفل_وهمي"], help="لفل خيالي (مقلب)")
    async def fakelevel(self, ctx, member: Optional[discord.Member] = None):
        member = member or ctx.author
        if not await self.gate(ctx, member):
            return
        await ctx.send(embed=self.fake_embed(ctx, f"📊 مستوى {member.display_name}", f"المستوى: **{random.randint(9000, 99999)}** 🤯\n{progress_bar(99, 100, 14)}", OK_COLOR))
        await self.log_prank(ctx, "fakelevel", member, "fake level")

    @commands.command(name="fakeping", aliases=["بنق_وهمي"], help="بنق خيالي (مقلب)")
    async def fakeping(self, ctx):
        if await self.gate(ctx):
            await ctx.send(embed=self.fake_embed(ctx, "🏓 Pong!", f"زمن الاستجابة: **{random.randint(9000, 99999)}ms** 🐌", WARN_COLOR))

    @commands.command(name="fakeip", aliases=["اي_بي_وهمي"], help="IP وهمي (من نطاق التوثيق، مقلب)")
    async def fakeip(self, ctx, member: Optional[discord.Member] = None):
        member = member or ctx.author
        if not await self.gate(ctx, member):
            return
        ip = f"192.0.2.{random.randint(1, 254)}"   # نطاق مخصص للتوثيق، لا يعود لأحد
        await ctx.send(embed=self.fake_embed(ctx, "🌐 عنوان IP", f"**{discord.utils.escape_markdown(member.display_name)}** → `{ip}`\n(عنوان وهمي من نطاق التوثيق، لا يعود لأحد!)", INFO_COLOR))
        await self.log_prank(ctx, "fakeip", member, ip)

    @commands.command(name="fakehack", aliases=["هكر"], help="هاك وهمي بأنيميشن (مقلب)")
    @commands.cooldown(1, 30, commands.BucketType.user)
    async def fakehack(self, ctx, member: discord.Member):
        if not await self.gate(ctx, member):
            return
        name = discord.utils.escape_markdown(member.display_name)
        steps = [f"🔍 جاري البحث عن **{name}**...", "📡 الاتصال بالسيرفرات السرية... 23%", "🔓 تجاوز الحماية... 47%",
                 "📂 استخراج الملفات... 71%", "💾 تنزيل سجل البحث... 93%", "✅ **اكتمل الاختراق!** 100%"]
        msg = await ctx.send(embed=self.fake_embed(ctx, "💻 Hacking...", steps[0], 0x00FF41))
        for s in steps[1:]:
            await asyncio.sleep(1.4)
            await msg.edit(embed=self.fake_embed(ctx, "💻 Hacking...", s, 0x00FF41))
        await asyncio.sleep(1.4)
        data = (f"📧 الإيميل: `{member.name}@fake.invalid`\n🔑 كلمة السر: `hunter2`\n🔎 آخر بحث: *\"كيف أصير أذكى؟\"*\n"
                f"🌐 IP: `192.0.2.{random.randint(1, 254)}`")
        await msg.edit(embed=self.fake_embed(ctx, "😂 مقلب!", f"ما صار أي اختراع حقيقي، كل هذه البيانات **وهمية**!\n\n{data}", PRANK_COLOR))
        await self.log_prank(ctx, "fakehack", member, "fakehack")

    @commands.command(name="fakevirus", aliases=["فيروس_وهمي"], help="فيروس وهمي (مقلب)")
    @commands.cooldown(1, 30, commands.BucketType.user)
    async def fakevirus(self, ctx, member: discord.Member):
        if not await self.gate(ctx, member):
            return
        msg = await ctx.send(embed=self.fake_embed(ctx, "🦠 تحذير!", f"تم اكتشاف فيروس **TROLL.exe** في جهاز {member.mention}...", ERR_COLOR))
        for p in (20, 55, 80, 99):
            await asyncio.sleep(1.5)
            await msg.edit(embed=self.fake_embed(ctx, "🦠 جاري الانتشار", f"{progress_bar(p, 100, 14)} {p}%", ERR_COLOR))
        await asyncio.sleep(1.5)
        await msg.edit(embed=self.fake_embed(ctx, "😂 مقلب!", f"{member.mention} جهازك سليم 100%، الفيروس الوحيد هو **الضحك**!", PRANK_COLOR))
        await self.log_prank(ctx, "fakevirus", member, "fakevirus")

    @commands.command(name="fakedelete", aliases=["حذف_وهمي"], help="حذف وهمي للسيرفر (مقلب)")
    @commands.cooldown(1, 30, commands.BucketType.user)
    async def fakedelete(self, ctx):
        if not await self.gate(ctx):
            return
        msg = await ctx.send(embed=self.fake_embed(ctx, "🗑️ حذف السيرفر", "سيتم حذف السيرفر خلال **5**...", ERR_COLOR))
        for i in (4, 3, 2, 1):
            await asyncio.sleep(1.2)
            await msg.edit(embed=self.fake_embed(ctx, "🗑️ حذف السيرفر", f"سيتم حذف السيرفر خلال **{i}**...", ERR_COLOR))
        await asyncio.sleep(1.2)
        await msg.edit(embed=self.fake_embed(ctx, "😂 مقلب!", "السيرفر بخير، ولا شيء حُذف 😎", PRANK_COLOR))
        await self.log_prank(ctx, "fakedelete", None, "fakedelete")

    @commands.command(name="fakebomb", aliases=["قنبلة"], help="قنبلة وهمية بعدّ تنازلي (مقلب)")
    @commands.cooldown(1, 20, commands.BucketType.user)
    async def fakebomb(self, ctx):
        if not await self.gate(ctx):
            return
        msg = await ctx.send(embed=self.fake_embed(ctx, "💣 قنبلة!", "الانفجار خلال **5**", ERR_COLOR))
        for i in (4, 3, 2, 1):
            await asyncio.sleep(1)
            await msg.edit(embed=self.fake_embed(ctx, "💣 قنبلة!", f"الانفجار خلال **{i}**", ERR_COLOR))
        await asyncio.sleep(1)
        await msg.edit(embed=self.fake_embed(ctx, "💥 بوووم!", "...كانت قنبلة كونفيتي 🎉", PRANK_COLOR))

    @commands.command(name="fakeloading", aliases=["تحميل_وهمي"], help="تحميل عالق عند 99% (مقلب)")
    @commands.cooldown(1, 20, commands.BucketType.user)
    async def fakeloading(self, ctx, *, what: str = "الاختراق الكبير"):
        if not await self.gate(ctx):
            return
        what = truncate(clean_text(what), 60)
        msg = await ctx.send(embed=self.fake_embed(ctx, f"⏳ تحميل {what}", progress_bar(10, 100, 16) + " 10%", INFO_COLOR))
        for p in (35, 70, 99):
            await asyncio.sleep(1.3)
            await msg.edit(embed=self.fake_embed(ctx, f"⏳ تحميل {what}", progress_bar(p, 100, 16) + f" {p}%", INFO_COLOR))
        await asyncio.sleep(2.5)
        await msg.edit(embed=self.fake_embed(ctx, "😂 عالق عند 99%", "كالعادة... 🐌", WARN_COLOR))

    @commands.command(name="fakescan", aliases=["فحص_وهمي"], help="فحص أمني وهمي (مقلب)")
    @commands.cooldown(1, 20, commands.BucketType.user)
    async def fakescan(self, ctx, member: discord.Member):
        if not await self.gate(ctx, member):
            return
        msg = await ctx.send(embed=self.fake_embed(ctx, "🛡️ فحص أمني", f"فحص حساب {member.mention}...", INFO_COLOR))
        await asyncio.sleep(2)
        found = random.choice(["34 ميم قديم", "ملف اسمه (واجب_نهائي_نهائي_حقيقي.docx)", "كمية كسل مفرطة", "صورة قطة مشبوهة 🐱"])
        await msg.edit(embed=self.fake_embed(ctx, "🛡️ نتيجة الفحص", f"⚠️ تم العثور على: **{found}**", WARN_COLOR))
        await self.log_prank(ctx, "fakescan", member, found)

    @commands.command(name="fakenitro", aliases=["نيترو_وهمي"], help="هدية نيترو وهمية بزر (مقلب - تكشف نفسها عند الضغط)")
    @commands.cooldown(1, 30, commands.BucketType.user)
    async def fakenitro(self, ctx):
        if not await self.gate(ctx):
            return
        e = self.fake_embed(ctx, "🎁 هدية نيترو!", f"**{ctx.author.display_name}** أرسل لك هدية **Nitro** لمدة سنة!\nاضغط للاستلام 👇", 0x9B59B6)
        await ctx.send(embed=e, view=GiftView(ctx.author, "نيترو"))
        await self.log_prank(ctx, "fakenitro", None, "fakenitro")

    @commands.command(name="fakewin", aliases=["فوز_وهمي"], help="فوز وهمي بجائزة (مقلب - تكشف نفسها عند الضغط)")
    @commands.cooldown(1, 30, commands.BucketType.user)
    async def fakewin(self, ctx, *, prize: str = "مليون دولار"):
        if not await self.gate(ctx):
            return
        e = self.fake_embed(ctx, "🎉 مبروك!", f"لقد فزت بـ **{truncate(clean_text(prize), 60)}**!\nاضغط لاستلام جائزتك 👇", OK_COLOR)
        await ctx.send(embed=e, view=GiftView(ctx.author, "جائزة"))
        await self.log_prank(ctx, "fakewin", None, prize)

    @commands.command(name="fakebsod", aliases=["شاشة_زرقاء"], help="شاشة زرقاء وهمية (مقلب)")
    async def fakebsod(self, ctx):
        if await self.gate(ctx):
            await ctx.send("```\n:(\nYour PC ran into a problem and needs to restart.\nStop code: TROLL_FAIL_SUCCESS\n\n(مقلب! جهازك بخير 😂)\n```")

    @commands.command(name="fakeupdate", aliases=["تحديث_وهمي"], help="تحديث ويندوز وهمي (مقلب)")
    @commands.cooldown(1, 30, commands.BucketType.user)
    async def fakeupdate(self, ctx):
        if not await self.gate(ctx):
            return
        msg = await ctx.send("🪟 **Working on updates** 0%\nلا تطفئ جهازك")
        for p in (23, 47, 69, 99):
            await asyncio.sleep(1.5)
            await msg.edit(content=f"🪟 **Working on updates** {p}%\nلا تطفئ جهازك")
        await asyncio.sleep(1.5)
        await msg.edit(content="😂 مقلب! ما فيه تحديث.")

    @commands.command(name="prankhelp", aliases=["مساعدة_المقالب"], help="شرح قسم المقالب وضوابطه")
    async def prankhelp(self, ctx):
        p = ctx.clean_prefix
        e = make_embed("🤡 قسم المقالب", color=PRANK_COLOR)
        e.add_field(name="🎭 الانتحال (ويب هوك)", value=(
            f"`{p}sayas @عضو رسالة` — رسالة بإسمه وصورته\n`{p}sayasname اسم | رسالة` — اسم مخصص\n`{p}convo @أ: كلام || @ب: رد` — محادثة وهمية"), inline=False)
        e.add_field(name="😂 مقالب وهمية", value=(
            "fakeban fakekick fakemute fakewarn fakeadmin fakejail fakebalance fakelevel fakeping fakeip fakehack "
            "fakevirus fakedelete fakebomb fakeloading fakescan fakenitro fakewin fakebsod fakeupdate"), inline=False)
        e.add_field(name="🔐 الضوابط", value=(
            "• افتراضياً للطاقم فقط • لا منشن • لا روابط دعوة • يُسجَّل كل شيء\n"
            f"• لمنع نفسك: `{p}prankoptout` • الإعدادات: `{p}prankset`"), inline=False)
        await ctx.send(embed=e)


# ═══════════════════════════════════════════════════════════════════════
#  المعلومات (Info)
# ═══════════════════════════════════════════════════════════════════════
FLAG_NAMES = {
    "staff": "👨‍💼 موظف ديسكورد", "partner": "🤝 شريك", "hypesquad": "🏠 هايب سكواد", "bug_hunter": "🐛 صائد باغات",
    "hypesquad_bravery": "🦁 Bravery", "hypesquad_brilliance": "🧠 Brilliance", "hypesquad_balance": "⚖️ Balance",
    "early_supporter": "💎 داعم مبكر", "verified_bot_developer": "🛠️ مطور بوتات موثق", "active_developer": "👨‍💻 مطور نشط",
    "discord_certified_moderator": "🛡️ مشرف معتمد",
}


@register
class Info(commands.Cog):
    """معلومات عن الأعضاء والسيرفر والرومات والبوت"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    @hybrid(name="ping", aliases=["بنق"], description="سرعة استجابة البوت")
    async def ping(self, ctx):
        """زمن الاستجابة"""
        t = time.perf_counter()
        msg = await ctx.send("🏓 ...")
        rt = (time.perf_counter() - t) * 1000
        await msg.edit(content=None, embed=make_embed("🏓 Pong!", f"📡 Websocket: **{self.bot.latency * 1000:.0f}ms**\n⚡ الرد: **{rt:.0f}ms**", OK_COLOR))

    @hybrid(name="uptime", aliases=["مدة_التشغيل"], description="مدة تشغيل البوت")
    async def uptime(self, ctx):
        """مدة التشغيل"""
        await ctx.send(embed=info_embed(f"⏱️ يعمل منذ **{fmt_duration(time.time() - self.bot.started)}**"))

    @hybrid(name="botinfo", aliases=["stats", "احصائيات"], description="معلومات وإحصائيات البوت")
    async def botinfo(self, ctx):
        """إحصائيات البوت"""
        total = len(set(c.qualified_name for c in self.bot.walk_commands()))
        e = make_embed(f"🤖 {BOT_NAME} v{VERSION}", color=EMBED_COLOR)
        e.set_thumbnail(url=self.bot.user.display_avatar.url)
        e.add_field(name="السيرفرات", value=fmt_num(len(self.bot.guilds))).add_field(name="الأعضاء", value=fmt_num(sum(g.member_count or 0 for g in self.bot.guilds)))
        e.add_field(name="الأوامر", value=str(total)).add_field(name="Python", value=platform.python_version())
        e.add_field(name="discord.py", value=discord.__version__).add_field(name="التشغيل", value=fmt_duration(time.time() - self.bot.started))
        e.add_field(name="البنق", value=f"{self.bot.latency * 1000:.0f}ms")
        await ctx.send(embed=e)

    @commands.command(name="invite", aliases=["دعوة"], help="رابط دعوة البوت")
    async def invite(self, ctx):
        perms = discord.Permissions(administrator=False, manage_guild=True, manage_roles=True, manage_channels=True, kick_members=True, ban_members=True,
                                    moderate_members=True, manage_messages=True, manage_webhooks=True, view_audit_log=True, send_messages=True,
                                    embed_links=True, attach_files=True, read_message_history=True, add_reactions=True, connect=True, speak=True,
                                    manage_nicknames=True, mute_members=True, move_members=True, deafen_members=True, manage_emojis=True)
        url = discord.utils.oauth_url(self.bot.user.id, permissions=perms, scopes=("bot", "applications.commands"))
        await ctx.send(embed=make_embed("🔗 دعوة البوت", f"[اضغط هنا لإضافتي]({url})", EMBED_COLOR))

    @hybrid(name="avatar", aliases=["av", "صورة"], description="عرض صورة عضو")
    async def avatar(self, ctx, user: Optional[discord.User] = None):
        """الصورة الشخصية"""
        user = user or ctx.author
        a = user.display_avatar
        links = " • ".join(f"[{f}]({a.replace(format=f, size=1024).url})" for f in ("png", "jpg", "webp"))
        e = make_embed(f"🖼️ {user.display_name}", links, EMBED_COLOR).set_image(url=a.replace(size=1024).url)
        await ctx.send(embed=e)

    @commands.command(name="banner", aliases=["بانر"], help="بانر عضو")
    async def banner(self, ctx, user: Optional[discord.User] = None):
        user = await self.bot.fetch_user((user or ctx.author).id)
        if not user.banner:
            return await reply_err(ctx, "لا يملك بانر.")
        await ctx.send(embed=make_embed(f"🎨 بانر {user.display_name}", color=user.accent_color or EMBED_COLOR).set_image(url=user.banner.url))

    @commands.command(name="servericon", aliases=["ايقونة_السيرفر"], help="أيقونة السيرفر")
    @commands.guild_only()
    async def servericon(self, ctx):
        if not ctx.guild.icon:
            return await reply_err(ctx, "لا توجد أيقونة.")
        await ctx.send(embed=make_embed(ctx.guild.name).set_image(url=ctx.guild.icon.replace(size=1024).url))

    @commands.command(name="serverbanner", help="بانر السيرفر")
    @commands.guild_only()
    async def serverbanner(self, ctx):
        if not ctx.guild.banner:
            return await reply_err(ctx, "لا يوجد بانر.")
        await ctx.send(embed=make_embed(ctx.guild.name).set_image(url=ctx.guild.banner.url))

    @hybrid(name="userinfo", aliases=["ui", "whois", "معلومات"], description="معلومات عن عضو")
    @commands.guild_only()
    async def userinfo(self, ctx, member: Optional[discord.Member] = None):
        """معلومات العضو"""
        m = member or ctx.author
        e = make_embed(f"👤 {m}", color=m.color if m.color.value else EMBED_COLOR)
        e.set_thumbnail(url=m.display_avatar.url)
        e.add_field(name="الآيدي", value=f"`{m.id}`").add_field(name="اللقب", value=m.nick or "-")
        e.add_field(name="بوت؟", value="نعم" if m.bot else "لا")
        e.add_field(name="إنشاء الحساب", value=f"{dt_fmt(m.created_at, 'D')}\n{dt_fmt(m.created_at)}")
        e.add_field(name="الانضمام", value=f"{dt_fmt(m.joined_at, 'D')}\n{dt_fmt(m.joined_at)}" if m.joined_at else "-")
        e.add_field(name="الترتيب", value=f"#{sorted(ctx.guild.members, key=lambda x: x.joined_at or now_utc()).index(m) + 1}")
        flags = [FLAG_NAMES[f] for f, v in m.public_flags if v and f in FLAG_NAMES]
        if flags:
            e.add_field(name="الشارات", value="\n".join(flags), inline=False)
        roles = [r.mention for r in reversed(m.roles[1:])]
        e.add_field(name=f"الرتب ({len(roles)})", value=truncate(" ".join(roles) or "-", 1000), inline=False)
        keyp = [n.replace("_", " ") for n, v in m.guild_permissions if v and n in ("administrator", "manage_guild", "manage_roles", "ban_members", "kick_members", "manage_messages", "moderate_members")]
        if keyp:
            e.add_field(name="صلاحيات مهمة", value="، ".join(keyp), inline=False)
        if m.is_timed_out():
            e.add_field(name="🔇 مكتوم حتى", value=dt_fmt(m.timed_out_until))
        await ctx.send(embed=e)

    @hybrid(name="serverinfo", aliases=["si", "السيرفر"], description="معلومات السيرفر")
    @commands.guild_only()
    async def serverinfo(self, ctx):
        """معلومات السيرفر"""
        g = ctx.guild
        humans = sum(1 for m in g.members if not m.bot)
        e = make_embed(f"🏰 {g.name}", g.description or None, EMBED_COLOR)
        if g.icon:
            e.set_thumbnail(url=g.icon.url)
        e.add_field(name="المالك", value=f"<@{g.owner_id}>").add_field(name="الآيدي", value=f"`{g.id}`")
        e.add_field(name="الإنشاء", value=dt_fmt(g.created_at, "D"))
        e.add_field(name="الأعضاء", value=f"{g.member_count} ({humans} 👤 / {g.member_count - humans} 🤖)")
        e.add_field(name="الرومات", value=f"💬 {len(g.text_channels)} • 🔊 {len(g.voice_channels)} • 📁 {len(g.categories)}")
        e.add_field(name="الرتب", value=str(len(g.roles))).add_field(name="الإيموجي", value=f"{len(g.emojis)}/{g.emoji_limit}")
        e.add_field(name="البوست", value=f"المستوى {g.premium_tier} • {g.premium_subscription_count} بوست")
        e.add_field(name="التحقق", value=str(g.verification_level).replace("_", " "))
        await ctx.send(embed=e)

    @commands.command(name="roleinfo", aliases=["ri"], help="معلومات رتبة")
    @commands.guild_only()
    async def roleinfo(self, ctx, *, role: discord.Role):
        e = make_embed(f"🎭 {role.name}", color=role.color if role.color.value else EMBED_COLOR)
        e.add_field(name="الآيدي", value=f"`{role.id}`").add_field(name="اللون", value=str(role.color))
        e.add_field(name="الأعضاء", value=str(len(role.members))).add_field(name="الترتيب", value=str(role.position))
        e.add_field(name="منفصلة", value="نعم" if role.hoist else "لا").add_field(name="قابلة للمنشن", value="نعم" if role.mentionable else "لا")
        e.add_field(name="الإنشاء", value=dt_fmt(role.created_at, "D"))
        perms = [n.replace("_", " ") for n, v in role.permissions if v]
        e.add_field(name="الصلاحيات", value=truncate("، ".join(perms) or "-", 1000), inline=False)
        await ctx.send(embed=e)

    @commands.command(name="channelinfo", aliases=["ci"], help="معلومات روم")
    @commands.guild_only()
    async def channelinfo(self, ctx, channel: Optional[discord.abc.GuildChannel] = None):
        c = channel or ctx.channel
        e = make_embed(f"📺 {c.name}", getattr(c, "topic", None), EMBED_COLOR)
        e.add_field(name="الآيدي", value=f"`{c.id}`").add_field(name="النوع", value=str(c.type))
        e.add_field(name="الإنشاء", value=dt_fmt(c.created_at, "D")).add_field(name="الكاتيجوري", value=c.category.name if c.category else "-")
        if isinstance(c, discord.TextChannel):
            e.add_field(name="الوضع البطيء", value=f"{c.slowmode_delay}ث").add_field(name="NSFW", value="نعم" if c.nsfw else "لا")
        await ctx.send(embed=e)

    @commands.command(name="emojiinfo", aliases=["معلومات_ايموجي"], help="معلومات إيموجي مخصص")
    async def emojiinfo(self, ctx, emoji: discord.PartialEmoji):
        if not emoji.is_custom_emoji():
            return await reply_err(ctx, "أرسل إيموجي مخصصاً.")
        e = make_embed(f":{emoji.name}:", f"الآيدي: `{emoji.id}`\nمتحرك: {'نعم' if emoji.animated else 'لا'}\n[الرابط]({emoji.url})", EMBED_COLOR)
        await ctx.send(embed=e.set_image(url=emoji.url))

    @commands.command(name="permissions", aliases=["perms", "صلاحياتي"], help="صلاحيات عضو في هذا الروم")
    @commands.guild_only()
    async def permissions(self, ctx, member: Optional[discord.Member] = None):
        m = member or ctx.author
        perms = ctx.channel.permissions_for(m)
        yes = [n.replace("_", " ") for n, v in perms if v]
        no = [n.replace("_", " ") for n, v in perms if not v]
        e = make_embed(f"🔑 صلاحيات {m.display_name}", color=EMBED_COLOR)
        e.add_field(name="✅ مسموح", value=truncate("، ".join(yes) or "-", 1000), inline=False)
        e.add_field(name="❌ ممنوع", value=truncate("، ".join(no) or "-", 1000), inline=False)
        await ctx.send(embed=e)

    @commands.command(name="membercount", aliases=["mc", "عدد_الاعضاء"], help="عدد الأعضاء")
    @commands.guild_only()
    async def membercount(self, ctx):
        g = ctx.guild
        bots = sum(1 for m in g.members if m.bot)
        await ctx.send(embed=make_embed("👥 الأعضاء", f"الكل: **{g.member_count}**\n👤 بشر: **{g.member_count - bots}**\n🤖 بوتات: **{bots}**"))

    @commands.command(name="snowflake", aliases=["id_date"], help="تاريخ إنشاء آيدي ديسكورد")
    async def snowflake(self, ctx, sid: int):
        dt = discord.utils.snowflake_time(sid)
        await ctx.send(embed=info_embed(f"{dt_fmt(dt, 'F')}\n{dt_fmt(dt)}", f"❄️ {sid}"))

    @commands.command(name="firstmessage", aliases=["اول_رسالة"], help="أول رسالة في الروم")
    @commands.guild_only()
    async def firstmessage(self, ctx):
        async for m in ctx.channel.history(limit=1, oldest_first=True):
            return await ctx.send(embed=make_embed("📜 أول رسالة", f"[اذهب إليها]({m.jump_url})\nبواسطة {m.author.mention}\n{dt_fmt(m.created_at)}"))
        await reply_err(ctx, "الروم فارغ.")

    @commands.command(name="boosts", aliases=["البوستات"], help="معلومات بوست السيرفر")
    @commands.guild_only()
    async def boosts(self, ctx):
        g = ctx.guild
        await ctx.send(embed=make_embed("💎 البوست", f"المستوى: **{g.premium_tier}**\nعدد البوستات: **{g.premium_subscription_count}**\nالداعمون: **{len(g.premium_subscribers)}**", 0xF47FFF))

    @commands.command(name="bans", aliases=["عدد_المحظورين"], help="عدد المحظورين")
    @commands.has_permissions(ban_members=True)
    async def bans_count(self, ctx):
        n = sum([1 async for _ in ctx.guild.bans(limit=None)])
        await reply_ok(ctx, f"عدد المحظورين: **{n}**")


# ═══════════════════════════════════════════════════════════════════════
#  الأدوات (Utility)
# ═══════════════════════════════════════════════════════════════════════
NUM_EMOJIS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
SAFE_ID_RE = re.compile(r"^[\w.\-/]{1,100}$")


@register
class Utility(commands.Cog):
    """أدوات عامة: استطلاع، تذكير، طقس، ترجمة، ويكيبيديا، وغيرها"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    # ----- سنايب -----
    @commands.command(name="snipe", aliases=["سنايب"], help="آخر رسالة محذوفة")
    @commands.guild_only()
    async def snipe(self, ctx):
        s = self.bot.snipes.get(ctx.channel.id)
        if not s or time.time() - s["time"] > 3600:
            return await reply_err(ctx, "لا توجد رسالة محذوفة حديثاً.")
        e = make_embed("🕵️ رسالة محذوفة", truncate(discord.utils.escape_markdown(s["content"]) or "(بدون نص)", 3500), WARN_COLOR)
        e.set_author(name=str(s["author"]), icon_url=s["author"].display_avatar.url)
        if s["attachments"]:
            e.add_field(name="مرفقات", value="\n".join(s["attachments"][:3]))
        await ctx.send(embed=e)

    @commands.command(name="editsnipe", aliases=["esnipe"], help="آخر رسالة معدّلة")
    @commands.guild_only()
    async def editsnipe(self, ctx):
        s = self.bot.edit_snipes.get(ctx.channel.id)
        if not s or time.time() - s["time"] > 3600:
            return await reply_err(ctx, "لا توجد رسالة معدلة حديثاً.")
        e = make_embed("✏️ رسالة معدّلة", color=WARN_COLOR)
        e.add_field(name="قبل", value=truncate(discord.utils.escape_markdown(s["before"]) or "-", 1000), inline=False)
        e.add_field(name="بعد", value=truncate(discord.utils.escape_markdown(s["after"]) or "-", 1000), inline=False)
        e.set_author(name=str(s["author"]), icon_url=s["author"].display_avatar.url)
        await ctx.send(embed=e)

    # ----- إيمبد / استطلاع -----
    @commands.command(name="embed", aliases=["ايمبد"], help="إنشاء إيمبد: embed العنوان | النص | #لون")
    @commands.has_permissions(manage_messages=True)
    async def embed_cmd(self, ctx, *, spec: str):
        bits = [b.strip() for b in spec.split("|")]
        color = EMBED_COLOR
        if len(bits) >= 3:
            try:
                color = int(bits[2].lstrip("#"), 16)
            except ValueError:
                pass
        e = make_embed(bits[0][:256], clean_text(bits[1], 3800) if len(bits) > 1 else None, color)
        await ctx.send(embed=e)
        try:
            await ctx.message.delete()
        except discord.HTTPException:
            pass

    @hybrid(name="poll", aliases=["استطلاع"], description="استطلاع رأي: السؤال | خيار1 | خيار2 ...")
    @commands.guild_only()
    async def poll(self, ctx, *, question_and_options: str):
        """استطلاع بخيارات (حتى 10) أو بدون خيارات (👍/👎)"""
        bits = [b.strip() for b in question_and_options.split("|") if b.strip()]
        q, opts = clean_text(bits[0], 250), bits[1:11]
        if ctx.interaction:
            await ctx.defer()
        if len(opts) < 2:
            e = make_embed("📊 " + q, "👍 موافق • 👎 غير موافق", EMBED_COLOR)
            reactions = ["👍", "👎"]
        else:
            e = make_embed("📊 " + q, "\n".join(f"{NUM_EMOJIS[i]} {clean_text(o, 100)}" for i, o in enumerate(opts)), EMBED_COLOR)
            reactions = NUM_EMOJIS[:len(opts)]
        e.set_footer(text=f"بواسطة {ctx.author.display_name}")
        msg = await ctx.send(embed=e)
        for r in reactions:
            try:
                await msg.add_reaction(r)
            except discord.HTTPException:
                break

    # ----- تذكير -----
    @hybrid(name="remind", aliases=["ذكرني", "remindme"], description="ذكّرني بعد مدة (مثال: 1h30m)")
    async def remind(self, ctx, duration: str, *, message: str):
        """تذكير شخصي"""
        secs = parse_duration(duration)
        if not secs or secs < 10 or secs > 365 * 86400:
            return await reply_err(ctx, "مدة غير صالحة (10 ثوان إلى سنة). مثال: `30m` أو `2h` أو `1d`.")
        n = self.bot.db.one("SELECT COUNT(*) c FROM reminders WHERE user_id=?", (ctx.author.id,))["c"]
        if n >= 25:
            return await reply_err(ctx, "لديك 25 تذكير بالفعل.")
        self.bot.db.execute("INSERT INTO reminders(user_id,channel_id,message,due) VALUES(?,?,?,?)",
                            (ctx.author.id, ctx.channel.id, clean_text(message, 500), time.time() + secs))
        await reply_ok(ctx, f"سأذكّرك بعد **{fmt_duration(secs)}** ({ts_fmt(time.time() + secs)})")

    @commands.command(name="reminders", aliases=["تذكيراتي"], help="عرض تذكيراتك")
    async def reminders(self, ctx):
        rows = self.bot.db.all("SELECT * FROM reminders WHERE user_id=? ORDER BY due", (ctx.author.id,))
        lines = [f"`#{r['id']}` {ts_fmt(r['due'])} — {truncate(r['message'], 60)}" for r in rows]
        await paginate(ctx, build_pages("⏰ تذكيراتك", lines or ["لا توجد تذكيرات."], 10))

    @commands.command(name="delremind", aliases=["الغ_تذكير"], help="حذف تذكير برقمه")
    async def delremind(self, ctx, rid: int):
        cur = self.bot.db.execute("DELETE FROM reminders WHERE id=? AND user_id=?", (rid, ctx.author.id))
        await (reply_ok(ctx, "تم الحذف.") if cur.rowcount else reply_err(ctx, "غير موجود."))

    # ----- AFK -----
    @hybrid(name="afk", aliases=["مشغول"], description="تفعيل وضع AFK")
    @commands.guild_only()
    async def afk(self, ctx, *, reason: str = "AFK"):
        """وضع غير متواجد"""
        self.bot.db.execute("INSERT OR REPLACE INTO afk VALUES(?,?,?,?)", (ctx.guild.id, ctx.author.id, clean_text(reason, 150), time.time()))
        await reply_ok(ctx, f"{ctx.author.mention} أصبحت AFK: {clean_text(reason, 150)}")

    @commands.Cog.listener()
    async def on_message(self, m: discord.Message):
        if m.author.bot or not m.guild:
            return
        db = self.bot.db
        row = db.one("SELECT * FROM afk WHERE guild_id=? AND user_id=?", (m.guild.id, m.author.id))
        if row and not m.content.lower().startswith(("!afk", "afk")):
            db.execute("DELETE FROM afk WHERE guild_id=? AND user_id=?", (m.guild.id, m.author.id))
            try:
                await m.channel.send(embed=ok_embed(f"أهلاً بعودتك {m.author.mention}! كنت AFK لمدة {fmt_duration(time.time() - row['since'])}"), delete_after=8)
            except discord.HTTPException:
                pass
        for u in m.mentions[:5]:
            r = db.one("SELECT * FROM afk WHERE guild_id=? AND user_id=?", (m.guild.id, u.id))
            if r and u.id != m.author.id:
                try:
                    await m.channel.send(embed=info_embed(f"💤 **{discord.utils.escape_markdown(u.display_name)}** غير متواجد: {r['reason']} ({ts_fmt(r['since'])})"), delete_after=10)
                except discord.HTTPException:
                    pass

    # ----- API tools -----
    @commands.command(name="weather", aliases=["طقس"], help="حالة الطقس: weather الرياض")
    async def weather(self, ctx, *, city: str):
        d = await http_json(self.bot, f"https://wttr.in/{urllib.parse.quote(city[:60])}?format=j1")
        try:
            cc, area = d["current_condition"][0], d["nearest_area"][0]["areaName"][0]["value"]
        except (TypeError, KeyError, IndexError):
            return await reply_err(ctx, "لم أجد المدينة أو الخدمة غير متاحة.")
        e = make_embed(f"🌤️ الطقس في {area}", cc["weatherDesc"][0]["value"], INFO_COLOR)
        e.add_field(name="🌡️ الحرارة", value=f"{cc['temp_C']}°C (تُشعر {cc['FeelsLikeC']}°C)").add_field(name="💧 الرطوبة", value=f"{cc['humidity']}%")
        e.add_field(name="💨 الرياح", value=f"{cc['windspeedKmph']} كم/س").add_field(name="👁️ الرؤية", value=f"{cc['visibility']} كم")
        await ctx.send(embed=e)

    @commands.command(name="translate", aliases=["ترجم", "tr"], help="ترجمة: translate ar Hello world")
    async def translate(self, ctx, to: str, *, text: str):
        if not re.fullmatch(r"[a-zA-Z\-]{2,5}", to):
            return await reply_err(ctx, "رمز اللغة مثل: ar, en, fr, es, de, tr")
        d = await http_json(self.bot, "https://api.mymemory.translated.net/get", params={"q": text[:450], "langpair": f"Autodetect|{to}"})
        try:
            out = d["responseData"]["translatedText"]
        except (TypeError, KeyError):
            return await reply_err(ctx, "فشلت الترجمة الآن.")
        await ctx.send(embed=make_embed("🌐 الترجمة", clean_text(html.unescape(out), 3500), INFO_COLOR), allowed_mentions=NO_PING)

    @commands.command(name="wiki", aliases=["ويكي"], help="بحث ويكيبيديا: wiki python [en]")
    async def wiki(self, ctx, *, query: str):
        lang = "ar"
        if query.lower().endswith(" en"):
            lang, query = "en", query[:-3]
        d = await http_json(self.bot, f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(query.strip()[:80].replace(' ', '_'))}")
        if not d or d.get("type") == "https://mediawiki.org/wiki/HyperSwitch/errors/not_found" or "extract" not in d:
            return await reply_err(ctx, "لم أجد نتائج.")
        e = make_embed(d.get("title", query), truncate(d["extract"], 1800), INFO_COLOR)
        e.url = (d.get("content_urls", {}).get("desktop", {}) or {}).get("page")
        if d.get("thumbnail"):
            e.set_thumbnail(url=d["thumbnail"]["source"])
        await ctx.send(embed=e)

    @commands.command(name="github", aliases=["gh"], help="معلومات GitHub: github user أو github user/repo")
    async def github(self, ctx, target: str):
        if not SAFE_ID_RE.match(target) or target.count("/") > 1:
            return await reply_err(ctx, "صيغة غير صالحة.")
        d = await http_json(self.bot, f"https://api.github.com/{'repos' if '/' in target else 'users'}/{target}")
        if not d or "message" in d:
            return await reply_err(ctx, "لم أجد النتيجة.")
        e = make_embed(d.get("full_name") or d.get("login"), d.get("description") or d.get("bio"), 0x24292E)
        e.url = d.get("html_url")
        if "owner" in d:
            e.set_thumbnail(url=d["owner"]["avatar_url"])
            e.add_field(name="⭐ نجوم", value=str(d["stargazers_count"])).add_field(name="🍴 فورك", value=str(d["forks_count"]))
            e.add_field(name="💻 اللغة", value=d.get("language") or "-")
        else:
            e.set_thumbnail(url=d["avatar_url"])
            e.add_field(name="المستودعات", value=str(d["public_repos"])).add_field(name="المتابعون", value=str(d["followers"]))
        await ctx.send(embed=e)

    @commands.command(name="mcserver", aliases=["ماينكرافت"], help="حالة سيرفر ماينكرافت: mcserver hypixel.net")
    async def mcserver(self, ctx, host: str):
        if not re.fullmatch(r"[\w.\-]{3,100}(:\d{1,5})?", host):
            return await reply_err(ctx, "عنوان غير صالح.")
        d = await http_json(self.bot, f"https://api.mcsrvstat.us/3/{host}")
        if not d:
            return await reply_err(ctx, "تعذر الاتصال بالخدمة.")
        online = d.get("online")
        e = make_embed(f"⛏️ {host}", color=OK_COLOR if online else ERR_COLOR)
        e.add_field(name="الحالة", value="🟢 يعمل" if online else "🔴 مغلق")
        if online:
            e.add_field(name="اللاعبون", value=f"{d['players']['online']}/{d['players']['max']}").add_field(name="الإصدار", value=str(d.get("version", "-")))
            e.description = "\n".join((d.get("motd") or {}).get("clean", []))[:300]
        await ctx.send(embed=e)

    @commands.command(name="crypto", aliases=["عملة_رقمية"], help="سعر عملة رقمية: crypto bitcoin")
    async def crypto(self, ctx, coin: str = "bitcoin"):
        if not re.fullmatch(r"[a-z0-9\-]{2,40}", coin.lower()):
            return await reply_err(ctx, "اسم غير صالح.")
        d = await http_json(self.bot, "https://api.coingecko.com/api/v3/simple/price", params={"ids": coin.lower(), "vs_currencies": "usd,sar", "include_24hr_change": "true"})
        if not d or coin.lower() not in d:
            return await reply_err(ctx, "لم أجد العملة. جرّب: bitcoin, ethereum, solana")
        v = d[coin.lower()]
        ch = v.get("usd_24h_change", 0)
        await ctx.send(embed=make_embed(f"🪙 {coin.title()}", f"💵 **${v['usd']:,}**\n🇸🇦 **{v['sar']:,} ر.س**\n{'📈' if ch >= 0 else '📉'} 24س: **{ch:.2f}%**", OK_COLOR if ch >= 0 else ERR_COLOR))

    @commands.command(name="currency", aliases=["صرف"], help="تحويل عملات: currency 100 USD SAR")
    async def currency(self, ctx, amount: float, src: str, dst: str):
        src, dst = src.upper(), dst.upper()
        if not (re.fullmatch(r"[A-Z]{3}", src) and re.fullmatch(r"[A-Z]{3}", dst)) or not 0 < amount < 1e12:
            return await reply_err(ctx, "مثال: `currency 100 USD SAR`")
        d = await http_json(self.bot, "https://api.frankfurter.app/latest", params={"amount": amount, "from": src, "to": dst})
        try:
            r = d["rates"][dst]
        except (TypeError, KeyError):
            return await reply_err(ctx, "عملة غير مدعومة أو الخدمة غير متاحة.")
        await ctx.send(embed=make_embed("💱 تحويل العملات", f"**{amount:,g} {src}** = **{r:,.2f} {dst}**", OK_COLOR))

    @commands.command(name="anime", aliases=["انمي"], help="بحث أنمي: anime naruto")
    async def anime(self, ctx, *, name: str):
        d = await http_json(self.bot, "https://api.jikan.moe/v4/anime", params={"q": name[:60], "limit": 1, "sfw": "true"})
        try:
            a = d["data"][0]
        except (TypeError, KeyError, IndexError):
            return await reply_err(ctx, "لم أجد نتائج.")
        e = make_embed(a["title"], truncate(a.get("synopsis") or "-", 900), 0x2E51A2)
        e.url = a["url"]
        e.set_thumbnail(url=a["images"]["jpg"]["image_url"])
        e.add_field(name="⭐ التقييم", value=str(a.get("score") or "-")).add_field(name="الحلقات", value=str(a.get("episodes") or "-"))
        e.add_field(name="الحالة", value=str(a.get("status")))
        await ctx.send(embed=e)

    @commands.command(name="qr", help="إنشاء QR: qr نص أو رابط")
    async def qr(self, ctx, *, text: str):
        url = "https://api.qrserver.com/v1/create-qr-code/?size=300x300&data=" + urllib.parse.quote(text[:500])
        await ctx.send(embed=make_embed("🔳 QR Code").set_image(url=url))

    @commands.command(name="time", aliases=["وقت"], help="الوقت في منطقة: time Asia/Riyadh")
    async def time_cmd(self, ctx, *, zone: str = "Asia/Riyadh"):
        try:
            import zoneinfo
            tz = zoneinfo.ZoneInfo(zone.strip())
        except Exception:
            return await reply_err(ctx, "منطقة غير معروفة. أمثلة: `Asia/Riyadh` `Europe/London` `America/New_York` `UTC`")
        n = datetime.datetime.now(tz)
        await ctx.send(embed=make_embed(f"🕒 {zone}", f"**{n:%H:%M:%S}**\n{n:%A %Y-%m-%d}", INFO_COLOR))

    @commands.command(name="timestamp", aliases=["ts"], help="توليد وسم وقت ديسكورد: timestamp 2h")
    async def timestamp(self, ctx, duration: str = "0m"):
        secs = parse_duration(duration) or 0
        t = int(time.time() + secs)
        await ctx.send(embed=info_embed("\n".join(f"`<t:{t}:{s}>` → <t:{t}:{s}>" for s in "tTdDfFR"), "🕐 وسم الوقت"))

    @commands.command(name="color", aliases=["لون"], help="معلومات لون: color #ff0000")
    async def color(self, ctx, color: discord.Color):
        v = color.value
        await ctx.send(embed=make_embed("🎨 اللون", f"HEX: `#{v:06X}`\nRGB: `{color.r}, {color.g}, {color.b}`\nINT: `{v}`", v or 1))

    @commands.command(name="password", aliases=["كلمة_سر"], help="توليد كلمة سر قوية (تصلك في الخاص)")
    async def password(self, ctx, length: commands.Range[int, 8, 64] = 16):
        import secrets
        chars = string.ascii_letters + string.digits + "!@#$%^&*-_=+"
        pw = "".join(secrets.choice(chars) for _ in range(length))
        ok = await try_dm(ctx.author, embed=make_embed("🔐 كلمة السر", f"||`{pw}`||", OK_COLOR))
        await (reply_ok(ctx, "أرسلتها لك في الخاص.") if ok else reply_err(ctx, "افتح الخاص أولاً."))

    @commands.command(name="uuid", help="توليد UUID")
    async def uuid_cmd(self, ctx):
        await ctx.send(f"`{uuid.uuid4()}`")

    @commands.command(name="lorem", help="نص تجريبي Lorem Ipsum")
    async def lorem(self, ctx, words: commands.Range[int, 5, 150] = 30):
        base = "lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor incididunt ut labore et dolore magna aliqua".split()
        await ctx.send(" ".join(random.choice(base) for _ in range(words)).capitalize() + ".")

    @commands.command(name="charinfo", help="معلومات حرف/رمز")
    async def charinfo(self, ctx, *, chars: str):
        import unicodedata as ud
        lines = [f"`{c}` U+{ord(c):04X} — {ud.name(c, 'غير معروف')}" for c in chars[:15]]
        await ctx.send("\n".join(lines))

    @commands.command(name="jump", help="رابط الانتقال لرسالة بالرد عليها")
    async def jump(self, ctx):
        if ctx.message.reference:
            await ctx.send(f"https://discord.com/channels/{ctx.guild.id}/{ctx.channel.id}/{ctx.message.reference.message_id}")
        else:
            await reply_err(ctx, "رد على رسالة.")


# ═══════════════════════════════════════════════════════════════════════
#  حاسبات وتحويلات (Converters) — أوامر مولّدة من جداول
# ═══════════════════════════════════════════════════════════════════════
UNITS = {
    "c2f": (lambda x: x * 9 / 5 + 32, "°C", "°F"), "f2c": (lambda x: (x - 32) * 5 / 9, "°F", "°C"),
    "c2k": (lambda x: x + 273.15, "°C", "K"), "k2c": (lambda x: x - 273.15, "K", "°C"),
    "km2mi": (lambda x: x * 0.621371, "km", "mi"), "mi2km": (lambda x: x / 0.621371, "mi", "km"),
    "m2ft": (lambda x: x * 3.28084, "m", "ft"), "ft2m": (lambda x: x / 3.28084, "ft", "m"),
    "cm2in": (lambda x: x / 2.54, "cm", "in"), "in2cm": (lambda x: x * 2.54, "in", "cm"),
    "kg2lb": (lambda x: x * 2.20462, "kg", "lb"), "lb2kg": (lambda x: x / 2.20462, "lb", "kg"),
    "g2oz": (lambda x: x / 28.3495, "g", "oz"), "oz2g": (lambda x: x * 28.3495, "oz", "g"),
    "l2gal": (lambda x: x * 0.264172, "L", "gal"), "gal2l": (lambda x: x / 0.264172, "gal", "L"),
    "kmh2mph": (lambda x: x * 0.621371, "km/h", "mph"), "mph2kmh": (lambda x: x / 0.621371, "mph", "km/h"),
    "ms2kmh": (lambda x: x * 3.6, "m/s", "km/h"), "kmh2ms": (lambda x: x / 3.6, "km/h", "m/s"),
    "m2yd": (lambda x: x * 1.09361, "m", "yd"), "yd2m": (lambda x: x / 1.09361, "yd", "m"),
    "mb2gb": (lambda x: x / 1024, "MB", "GB"), "gb2mb": (lambda x: x * 1024, "GB", "MB"),
    "gb2tb": (lambda x: x / 1024, "GB", "TB"), "tb2gb": (lambda x: x * 1024, "TB", "GB"),
    "kb2mb": (lambda x: x / 1024, "KB", "MB"), "mb2kb": (lambda x: x * 1024, "MB", "KB"),
    "h2min": (lambda x: x * 60, "ساعة", "دقيقة"), "min2h": (lambda x: x / 60, "دقيقة", "ساعة"),
    "d2h": (lambda x: x * 24, "يوم", "ساعة"), "h2d": (lambda x: x / 24, "ساعة", "يوم"),
    "rad2deg": (math.degrees, "rad", "°"), "deg2rad": (math.radians, "°", "rad"),
    "acre2ha": (lambda x: x * 0.404686, "acre", "ha"), "ha2acre": (lambda x: x / 0.404686, "ha", "acre"),
    "bar2psi": (lambda x: x * 14.5038, "bar", "psi"), "psi2bar": (lambda x: x / 14.5038, "psi", "bar"),
}


def _unit_cb(fn, a, b):
    async def cb(self, ctx, value: float):
        try:
            r = fn(value)
        except (ValueError, OverflowError):
            return await reply_err(ctx, "قيمة غير صالحة.")
        await ctx.send(embed=make_embed("📐 تحويل", f"**{value:,g} {a}** = **{r:,.6g} {b}**", INFO_COLOR))
    return cb


def _roman(n: int) -> str:
    vals = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    if not 0 < n < 4000:
        raise ValueError
    out = ""
    for v, s in vals:
        while n >= v:
            out += s
            n -= v
    return out


def _unroman(s: str) -> int:
    m = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    s, total = s.upper(), 0
    for i, c in enumerate(s):
        v = m[c]
        total += -v if i + 1 < len(s) and m[s[i + 1]] > v else v
    return total


def _fib(n: int) -> int:
    if not 0 <= n <= 1000:
        raise ValueError
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _isprime(n: int) -> str:
    if n < 2 or n > 10 ** 12:
        raise ValueError
    i = 2
    while i * i <= n:
        if n % i == 0:
            return f"❌ {n} ليس أولياً (يقبل القسمة على {i})"
        i += 1
    return f"✅ {n} عدد أولي"


def _factors(n: int) -> str:
    if not 1 < n <= 10 ** 12:
        raise ValueError
    out, d = [], 2
    while d * d <= n:
        while n % d == 0:
            out.append(d)
            n //= d
        d += 1
    if n > 1:
        out.append(n)
    return " × ".join(map(str, out))


MATH1 = {
    "sqrt": lambda s: math.sqrt(float(s)), "cbrt": lambda s: round(float(s) ** (1 / 3), 10), "square": lambda s: float(s) ** 2,
    "cube": lambda s: float(s) ** 3, "factorial": lambda s: math.factorial(int(s)) if 0 <= int(s) <= 500 else 1 / 0,
    "fib": lambda s: _fib(int(s)), "isprime": lambda s: _isprime(int(s)), "primefactors": lambda s: _factors(int(s)),
    "ln": lambda s: math.log(float(s)), "log10": lambda s: math.log10(float(s)), "sind": lambda s: math.sin(math.radians(float(s))),
    "cosd": lambda s: math.cos(math.radians(float(s))), "tand": lambda s: math.tan(math.radians(float(s))),
    "dec2bin": lambda s: bin(int(s))[2:], "dec2hex": lambda s: hex(int(s))[2:].upper(), "dec2oct": lambda s: oct(int(s))[2:],
    "bin2dec": lambda s: int(s, 2), "hex2dec": lambda s: int(s, 16), "oct2dec": lambda s: int(s, 8),
    "roman": lambda s: _roman(int(s)), "unroman": lambda s: _unroman(s), "even": lambda s: "زوجي ✅" if int(s) % 2 == 0 else "فردي ✅",
    "digitsum": lambda s: sum(int(c) for c in s if c.isdigit()), "zakat": lambda s: f"{float(s) * 0.025:,.2f} (2.5% من {float(s):,g})",
    "vat": lambda s: f"الضريبة 15%: {float(s) * 0.15:,.2f} | الإجمالي: {float(s) * 1.15:,.2f}",
}
MATHN = {
    "sum": lambda a: sum(a), "average": lambda a: sum(a) / len(a), "median": lambda a: sorted(a)[len(a) // 2] if len(a) % 2 else (sorted(a)[len(a) // 2 - 1] + sorted(a)[len(a) // 2]) / 2,
    "maxnum": lambda a: max(a), "minnum": lambda a: min(a), "product": lambda a: math.prod(a),
    "gcd": lambda a: math.gcd(*[int(x) for x in a]), "lcm": lambda a: math.lcm(*[int(x) for x in a]),
    "percentof": lambda a: a[0] / 100 * a[1], "percentchange": lambda a: (a[1] - a[0]) / a[0] * 100,
    "percentage": lambda a: a[0] / a[1] * 100, "discount": lambda a: a[0] * (1 - a[1] / 100),
    "tip": lambda a: a[0] * a[1] / 100, "bmi": lambda a: a[0] / ((a[1] / 100) ** 2), "power": lambda a: _safe_pow(a[0], a[1]),
    "modulo": lambda a: a[0] % a[1], "hypot": lambda a: math.hypot(a[0], a[1]), "circlearea": lambda a: math.pi * a[0] ** 2,
    "circlecirc": lambda a: 2 * math.pi * a[0], "rectarea": lambda a: a[0] * a[1], "triarea": lambda a: a[0] * a[1] / 2,
    "spherevol": lambda a: 4 / 3 * math.pi * a[0] ** 3, "cylvol": lambda a: math.pi * a[0] ** 2 * a[1],
    "speed": lambda a: a[0] / a[1], "avgstd": lambda a: math.sqrt(sum((x - sum(a) / len(a)) ** 2 for x in a) / len(a)),
}
MATHN_HELP = {
    "percentof": "x% من y: percentof 15 200", "percentchange": "نسبة التغير: percentchange قديم جديد", "percentage": "x كم نسبة من y: percentage 30 120",
    "discount": "السعر بعد الخصم: discount 200 25", "tip": "البقشيش: tip 100 10", "bmi": "كتلة الجسم: bmi الوزن_كغ الطول_سم",
    "power": "الأس: power 2 10", "modulo": "باقي القسمة", "hypot": "الوتر: hypot 3 4", "circlearea": "مساحة دائرة (نصف القطر)",
    "circlecirc": "محيط دائرة", "rectarea": "مساحة مستطيل", "triarea": "مساحة مثلث (قاعدة ارتفاع)", "spherevol": "حجم كرة",
    "cylvol": "حجم أسطوانة (نق ارتفاع)", "speed": "السرعة = مسافة ÷ زمن", "avgstd": "الانحراف المعياري",
}


def _math1_cb(fn):
    async def cb(self, ctx, *, value: str):
        try:
            r = fn(value.strip()[:60])
        except Exception:
            return await reply_err(ctx, "قيمة غير صالحة لهذه العملية.")
        out = f"{r:,.10g}" if isinstance(r, float) else (f"{r:,}" if isinstance(r, int) and abs(r) < 10 ** 15 else str(r))
        await ctx.send(embed=make_embed("🧮 النتيجة", f"`{truncate(out, 1500)}`", OK_COLOR))
    return cb


def _mathn_cb(fn):
    async def cb(self, ctx, *numbers: float):
        if not numbers or len(numbers) > 100:
            return await reply_err(ctx, "أدخل من 1 إلى 100 رقم.")
        try:
            r = fn(list(numbers))
        except Exception:
            return await reply_err(ctx, "مدخلات غير كافية أو غير صالحة (حاول إدخال رقمين مثلاً).")
        await ctx.send(embed=make_embed("🧮 النتيجة", f"**{r:,.8g}**", OK_COLOR))
    return cb


@register
class Converters(commands.Cog):
    """حاسبات وتحويلات ووحدات"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    install_commands(locals(), [(n, _unit_cb(f, a, b), f"تحويل {a} إلى {b}", []) for n, (f, a, b) in UNITS.items()])
    install_commands(locals(), [(n, _math1_cb(f), f"عملية {n}", []) for n, f in MATH1.items()])
    install_commands(locals(), [(n, _mathn_cb(f), MATHN_HELP.get(n, f"عملية {n} على أرقام"), []) for n, f in MATHN.items()])

    @hybrid(name="calc", aliases=["احسب", "calculate"], description="حاسبة آمنة (+ - * / ^ sqrt sin ...)")
    async def calc(self, ctx, *, expression: str):
        """حاسبة"""
        try:
            r = safe_eval(expression)
        except ZeroDivisionError:
            return await reply_err(ctx, "لا يمكن القسمة على صفر.")
        except Exception:
            return await reply_err(ctx, "تعبير غير صالح. مثال: `2*(3+4)^2` أو `sqrt(16)`")
        if isinstance(r, float) and (math.isnan(r) or math.isinf(r)):
            return await reply_err(ctx, "نتيجة غير معرّفة.")
        txt = f"{r:,.10g}" if isinstance(r, float) else f"{r:,}"
        await ctx.send(embed=make_embed("🧮 الحاسبة", f"```{truncate(clean_text(expression), 200)} = {truncate(txt, 200)}```", OK_COLOR), allowed_mentions=NO_PING)

    @commands.command(name="age", aliases=["عمري"], help="حساب العمر: age 2000-05-17")
    async def age(self, ctx, birth: str):
        try:
            b = datetime.date.fromisoformat(birth)
        except ValueError:
            return await reply_err(ctx, "الصيغة: `YYYY-MM-DD`")
        t = datetime.date.today()
        if b > t:
            return await reply_err(ctx, "تاريخ في المستقبل!")
        years = t.year - b.year - ((t.month, t.day) < (b.month, b.day))
        await ctx.send(embed=make_embed("🎂 العمر", f"**{years}** سنة\nأيام العيش: **{(t - b).days:,}** يوم", OK_COLOR))

    @commands.command(name="daysuntil", aliases=["كم_باقي"], help="الأيام المتبقية لتاريخ: daysuntil 2026-12-31")
    async def daysuntil(self, ctx, date: str):
        try:
            d = datetime.date.fromisoformat(date)
        except ValueError:
            return await reply_err(ctx, "الصيغة: `YYYY-MM-DD`")
        n = (d - datetime.date.today()).days
        await ctx.send(embed=info_embed(f"{'باقي' if n >= 0 else 'مضى'} **{abs(n):,}** يوم", "📅 العد"))

    @commands.command(name="epoch", help="تحويل Unix timestamp إلى تاريخ")
    async def epoch(self, ctx, value: int):
        try:
            await ctx.send(embed=info_embed(f"<t:{value}:F>\n<t:{value}:R>", f"⏱️ {value}"))
        except Exception:
            await reply_err(ctx, "قيمة غير صالحة.")

    @commands.command(name="splitbill", aliases=["قسم_الفاتورة"], help="تقسيم فاتورة: splitbill 250 5")
    async def splitbill(self, ctx, total: float, people: commands.Range[int, 1, 1000]):
        await ctx.send(embed=make_embed("🧾 الفاتورة", f"على كل شخص: **{total / people:,.2f}**", OK_COLOR))


# ═══════════════════════════════════════════════════════════════════════
#  التاقات والردود التلقائية (Tags)
# ═══════════════════════════════════════════════════════════════════════
@register
class Tags(commands.Cog):
    """تاقات (ردود محفوظة) وردود تلقائية على كلمات"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.resp_cd: Dict[int, float] = {}

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    @hgroup(name="tag", aliases=["t", "تاق"], fallback="show", description="عرض تاق محفوظ")
    async def tag(self, ctx, *, name: str):
        """عرض تاق بالاسم"""
        row = self.bot.db.one("SELECT * FROM tags WHERE guild_id=? AND name=?", (ctx.guild.id, name.lower().strip()))
        if not row:
            names = [r["name"] for r in self.bot.db.all("SELECT name FROM tags WHERE guild_id=? AND name LIKE ? LIMIT 5", (ctx.guild.id, f"%{name.lower()[:20]}%"))]
            return await reply_err(ctx, "لم أجد هذا التاق." + (f" هل تقصد: {', '.join(names)}؟" if names else ""))
        self.bot.db.execute("UPDATE tags SET uses=uses+1 WHERE guild_id=? AND name=?", (ctx.guild.id, row["name"]))
        await ctx.send(clean_text(row["content"]), allowed_mentions=NO_PING)

    @tag.command(name="create", description="إنشاء تاق جديد")
    @commands.has_permissions(manage_messages=True)
    async def tag_create(self, ctx, name: str, *, content: str):
        n = name.lower().strip()[:50]
        if self.bot.db.one("SELECT 1 FROM tags WHERE guild_id=? AND name=?", (ctx.guild.id, n)):
            return await reply_err(ctx, "الاسم مستخدم.")
        if self.bot.db.one("SELECT COUNT(*) c FROM tags WHERE guild_id=?", (ctx.guild.id,))["c"] >= 200:
            return await reply_err(ctx, "وصلت الحد الأقصى (200 تاق).")
        self.bot.db.execute("INSERT INTO tags(guild_id,name,content,author_id) VALUES(?,?,?,?)", (ctx.guild.id, n, clean_text(content, 1900), ctx.author.id))
        await reply_ok(ctx, f"تم إنشاء التاق **{n}**")

    @tag.command(name="edit", description="تعديل تاق")
    @commands.has_permissions(manage_messages=True)
    async def tag_edit(self, ctx, name: str, *, content: str):
        cur = self.bot.db.execute("UPDATE tags SET content=? WHERE guild_id=? AND name=?", (clean_text(content, 1900), ctx.guild.id, name.lower()))
        await (reply_ok(ctx, "تم التعديل.") if cur.rowcount else reply_err(ctx, "غير موجود."))

    @tag.command(name="delete", description="حذف تاق")
    @commands.has_permissions(manage_messages=True)
    async def tag_delete(self, ctx, *, name: str):
        cur = self.bot.db.execute("DELETE FROM tags WHERE guild_id=? AND name=?", (ctx.guild.id, name.lower()))
        await (reply_ok(ctx, "تم الحذف.") if cur.rowcount else reply_err(ctx, "غير موجود."))

    @tag.command(name="list", description="عرض كل التاقات")
    async def tag_list(self, ctx):
        rows = self.bot.db.all("SELECT name, uses FROM tags WHERE guild_id=? ORDER BY uses DESC", (ctx.guild.id,))
        await paginate(ctx, build_pages(f"🏷️ التاقات ({len(rows)})", [f"`{r['name']}` — {r['uses']} استخدام" for r in rows] or ["لا توجد تاقات."], 15))

    @tag.command(name="info", description="معلومات تاق")
    async def tag_info(self, ctx, *, name: str):
        r = self.bot.db.one("SELECT * FROM tags WHERE guild_id=? AND name=?", (ctx.guild.id, name.lower()))
        if not r:
            return await reply_err(ctx, "غير موجود.")
        await ctx.send(embed=make_embed(f"🏷️ {r['name']}", f"المنشئ: <@{r['author_id']}>\nالاستخدامات: **{r['uses']}**"))

    # ----- ردود تلقائية -----
    @hgroup(name="responder", aliases=["autoresponder", "رد_تلقائي"], description="الردود التلقائية على الكلمات")
    @commands.has_permissions(manage_guild=True)
    async def responder(self, ctx):
        """عرض الردود التلقائية"""
        await self.resp_list(ctx)

    @responder.command(name="add", description="إضافة رد: الكلمة | الرد (ضع * في آخر الكلمة للمطابقة الجزئية)")
    @commands.has_permissions(manage_guild=True)
    async def resp_add(self, ctx, *, spec: str):
        trig, _, resp = spec.partition("|")
        trig, resp = trig.strip().lower()[:80], resp.strip()
        if not trig or not resp:
            return await reply_err(ctx, "الصيغة: `الكلمة | الرد`")
        if self.bot.db.one("SELECT COUNT(*) c FROM autoresponders WHERE guild_id=?", (ctx.guild.id,))["c"] >= 100:
            return await reply_err(ctx, "الحد الأقصى 100 رد.")
        self.bot.db.execute("INSERT OR REPLACE INTO autoresponders VALUES(?,?,?)", (ctx.guild.id, trig, clean_text(resp, 1500)))
        await reply_ok(ctx, f"تم: `{trig}` ← {truncate(clean_text(resp), 60)}")

    @responder.command(name="remove", description="حذف رد تلقائي")
    @commands.has_permissions(manage_guild=True)
    async def resp_remove(self, ctx, *, trigger: str):
        cur = self.bot.db.execute("DELETE FROM autoresponders WHERE guild_id=? AND trigger=?", (ctx.guild.id, trigger.lower().strip()))
        await (reply_ok(ctx, "تم الحذف.") if cur.rowcount else reply_err(ctx, "غير موجود."))

    @responder.command(name="list", description="عرض الردود التلقائية")
    @commands.has_permissions(manage_guild=True)
    async def resp_list(self, ctx):
        rows = self.bot.db.all("SELECT * FROM autoresponders WHERE guild_id=?", (ctx.guild.id,))
        await paginate(ctx, build_pages("💬 الردود التلقائية", [f"`{r['trigger']}` ← {truncate(r['response'], 60)}" for r in rows] or ["لا يوجد."], 10))

    @commands.Cog.listener()
    async def on_message(self, m: discord.Message):
        if m.author.bot or not m.guild or not m.content:
            return
        rows = self.bot.db.all("SELECT * FROM autoresponders WHERE guild_id=?", (m.guild.id,))
        if not rows:
            return
        low = m.content.lower().strip()
        for r in rows:
            t = r["trigger"]
            hit = (t.endswith("*") and t[:-1] in low) or low == t
            if hit and time.time() - self.resp_cd.get(m.channel.id, 0) > 3:
                self.resp_cd[m.channel.id] = time.time()
                try:
                    await m.channel.send(fill_placeholders(r["response"], m.author), allowed_mentions=discord.AllowedMentions(users=[m.author]))
                except discord.HTTPException:
                    pass
                return


# ═══════════════════════════════════════════════════════════════════════
#  السحوبات (Giveaways)
# ═══════════════════════════════════════════════════════════════════════
@register
class Giveaways(commands.Cog):
    """سحوبات بزر مشاركة، ولا تتوقف بعد إعادة التشغيل"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.last_edit: Dict[int, float] = {}
        self.gw_loop.start()

    def cog_unload(self):
        self.gw_loop.cancel()

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    def embed(self, row, entries: int, ended=False, winners_text="") -> discord.Embed:
        e = make_embed(f"🎁 {row['prize']}", color=ERR_COLOR if ended else 0xFF73FA)
        e.description = (f"اضغط 🎉 للمشاركة!\n\n⏰ {'انتهى' if ended else 'ينتهي'}: {ts_fmt(row['end_time'], 'R')}\n"
                         f"👑 المضيف: <@{row['host_id']}>\n🏆 الفائزون: **{row['winners']}**\n👥 المشاركون: **{entries}**")
        if row["req_role"]:
            e.description += f"\n🎭 مطلوب: <@&{row['req_role']}>"
        if winners_text:
            e.description += f"\n\n🥳 **الفائزون:** {winners_text}"
        return e

    def entries(self, gid: int) -> int:
        return self.bot.db.one("SELECT COUNT(*) c FROM giveaway_entries WHERE giveaway_id=?", (gid,))["c"]

    @hgroup(name="giveaway", aliases=["gw", "قيف_اواي"], description="نظام السحوبات")
    @commands.has_permissions(manage_guild=True)
    async def giveaway(self, ctx):
        """أوامر السحوبات"""
        await ctx.send(embed=info_embed(f"`{ctx.clean_prefix}giveaway start 1h 1 الجائزة` — بدء سحب\n`end` `reroll` `cancel` `list`", "🎁 السحوبات"))

    @giveaway.command(name="start", description="بدء سحب: المدة، عدد الفائزين، الجائزة")
    @commands.has_permissions(manage_guild=True)
    @commands.bot_has_permissions(send_messages=True, embed_links=True)
    async def gw_start(self, ctx, duration: str, winners: commands.Range[int, 1, 20], *, prize: str):
        secs = parse_duration(duration)
        if not secs or secs < 10 or secs > 60 * 86400:
            return await reply_err(ctx, "مدة غير صالحة (10 ثواني - 60 يوم).")
        if self.bot.db.one("SELECT COUNT(*) c FROM giveaways WHERE guild_id=? AND ended=0", (ctx.guild.id,))["c"] >= 15:
            return await reply_err(ctx, "لديك 15 سحب نشط بالفعل.")
        req = 0
        m = re.match(r"^<@&(\d+)>\s*(.*)$", prize)
        if m:
            req, prize = int(m.group(1)), m.group(2) or "جائزة"
        cur = self.bot.db.execute("INSERT INTO giveaways(guild_id,channel_id,message_id,prize,winners,end_time,host_id,req_role) VALUES(?,?,?,?,?,?,?,?)",
                                  (ctx.guild.id, ctx.channel.id, 0, clean_text(prize, 200), winners, time.time() + secs, ctx.author.id, req))
        row = self.bot.db.one("SELECT * FROM giveaways WHERE id=?", (cur.lastrowid,))
        view = component_view(ComponentButton(label="شارك", emoji="🎉", style=discord.ButtonStyle.primary, custom_id=f"gw:join:{row['id']}"))
        if ctx.interaction:
            await ctx.send("✅ تم", ephemeral=True)
        msg = await ctx.channel.send(embed=self.embed(row, 0), view=view)
        self.bot.db.execute("UPDATE giveaways SET message_id=? WHERE id=?", (msg.id, row["id"]))
        if not ctx.interaction:
            try:
                await ctx.message.delete()
            except discord.HTTPException:
                pass

    @commands.Cog.listener()
    async def on_interaction(self, it: discord.Interaction):
        if it.type != discord.InteractionType.component:
            return
        cid = (it.data or {}).get("custom_id", "")
        if not cid.startswith("gw:join:") or not it.guild:
            return
        gid = int(cid.split(":")[2])
        row = self.bot.db.one("SELECT * FROM giveaways WHERE id=?", (gid,))
        if not row or row["ended"] or row["end_time"] < time.time():
            return await it.response.send_message(embed=err_embed("هذا السحب انتهى."), ephemeral=True)
        if row["req_role"] and not any(r.id == row["req_role"] for r in it.user.roles):
            return await it.response.send_message(embed=err_embed(f"تحتاج الرتبة <@&{row['req_role']}> للمشاركة."), ephemeral=True)
        exists = self.bot.db.one("SELECT 1 FROM giveaway_entries WHERE giveaway_id=? AND user_id=?", (gid, it.user.id))
        if exists:
            self.bot.db.execute("DELETE FROM giveaway_entries WHERE giveaway_id=? AND user_id=?", (gid, it.user.id))
            txt = "تم سحب مشاركتك."
        else:
            self.bot.db.execute("INSERT OR IGNORE INTO giveaway_entries VALUES(?,?)", (gid, it.user.id))
            txt = "تمت مشاركتك! 🍀"
        await it.response.send_message(embed=ok_embed(txt), ephemeral=True)
        if time.time() - self.last_edit.get(gid, 0) > 4:
            self.last_edit[gid] = time.time()
            try:
                await it.message.edit(embed=self.embed(row, self.entries(gid)))
            except discord.HTTPException:
                pass

    async def finish(self, row, reroll_count: Optional[int] = None):
        guild = self.bot.get_guild(row["guild_id"])
        ch = guild.get_channel(row["channel_id"]) if guild else None
        ids = [r["user_id"] for r in self.bot.db.all("SELECT user_id FROM giveaway_entries WHERE giveaway_id=?", (row["id"],))]
        pool = []
        for uid in ids:
            m = guild.get_member(uid) if guild else None
            if m and not m.bot and (not row["req_role"] or any(r.id == row["req_role"] for r in m.roles)):
                pool.append(m)
        count = reroll_count or row["winners"]
        winners = random.sample(pool, min(count, len(pool))) if pool else []
        wtxt = ", ".join(w.mention for w in winners)
        self.bot.db.execute("UPDATE giveaways SET ended=1 WHERE id=?", (row["id"],))
        if not ch:
            return winners
        try:
            msg = await ch.fetch_message(row["message_id"])
            view = component_view(ComponentButton(label="انتهى", emoji="🏁", style=discord.ButtonStyle.secondary, custom_id="gw:ended", disabled=True))
            await msg.edit(embed=self.embed(row, len(ids), True, wtxt or "لا أحد 😢"), view=view)
        except discord.HTTPException:
            pass
        try:
            if winners:
                await ch.send(f"🎉 مبروك {wtxt}! فزتم بـ **{discord.utils.escape_markdown(row['prize'])}**", allowed_mentions=discord.AllowedMentions(users=True))
            else:
                await ch.send(f"😢 لا يوجد مشاركون في سحب **{discord.utils.escape_markdown(row['prize'])}**")
        except discord.HTTPException:
            pass
        return winners

    @tasks.loop(seconds=15)
    async def gw_loop(self):
        for row in self.bot.db.all("SELECT * FROM giveaways WHERE ended=0 AND end_time<=?", (time.time(),)):
            try:
                await self.finish(row)
            except Exception as exc:
                log.warning("giveaway finish failed: %s", exc)

    @gw_loop.before_loop
    async def _b(self):
        await self.bot.wait_until_ready()

    @giveaway.command(name="end", description="إنهاء سحب فوراً (آيدي الرسالة)")
    @commands.has_permissions(manage_guild=True)
    async def gw_end(self, ctx, message_id: str):
        row = self.bot.db.one("SELECT * FROM giveaways WHERE message_id=? AND guild_id=? AND ended=0", (int(message_id) if message_id.isdigit() else 0, ctx.guild.id))
        if not row:
            return await reply_err(ctx, "لا يوجد سحب نشط بهذا الآيدي.")
        await self.finish(row)
        await reply_ok(ctx, "تم إنهاء السحب.")

    @giveaway.command(name="reroll", description="إعادة السحب لسحب منتهي")
    @commands.has_permissions(manage_guild=True)
    async def gw_reroll(self, ctx, message_id: str, winners: commands.Range[int, 1, 20] = 1):
        row = self.bot.db.one("SELECT * FROM giveaways WHERE message_id=? AND guild_id=? AND ended=1", (int(message_id) if message_id.isdigit() else 0, ctx.guild.id))
        if not row:
            return await reply_err(ctx, "لا يوجد سحب منتهي بهذا الآيدي.")
        w = await self.finish(row, winners)
        if not w:
            await reply_err(ctx, "لا يوجد مشاركون.")

    @giveaway.command(name="cancel", description="إلغاء سحب")
    @commands.has_permissions(manage_guild=True)
    async def gw_cancel(self, ctx, message_id: str):
        cur = self.bot.db.execute("UPDATE giveaways SET ended=1 WHERE message_id=? AND guild_id=? AND ended=0", (int(message_id) if message_id.isdigit() else 0, ctx.guild.id))
        await (reply_ok(ctx, "تم إلغاء السحب.") if cur.rowcount else reply_err(ctx, "غير موجود."))

    @giveaway.command(name="list", description="عرض السحوبات النشطة")
    @commands.has_permissions(manage_guild=True)
    async def gw_list(self, ctx):
        rows = self.bot.db.all("SELECT * FROM giveaways WHERE guild_id=? AND ended=0", (ctx.guild.id,))
        lines = [f"**{r['prize']}** — {ts_fmt(r['end_time'])} — [رابط](https://discord.com/channels/{r['guild_id']}/{r['channel_id']}/{r['message_id']})" for r in rows]
        await paginate(ctx, build_pages("🎁 السحوبات النشطة", lines or ["لا يوجد."], 8))


# ═══════════════════════════════════════════════════════════════════════
#  المجتمع (Community): اقتراحات • ستار بورد • ستيكي • رومات مؤقتة • عد • أعياد ميلاد
# ═══════════════════════════════════════════════════════════════════════
@register
class Community(commands.Cog):
    """أدوات المجتمع: اقتراحات، ستار بورد، رومات مؤقتة، عد، أعياد ميلاد"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.sticky_pending: set = set()
        self.birthday_loop.start()

    def cog_unload(self):
        self.birthday_loop.cancel()

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    def g(self, gid, key, default=None):
        return self.bot.db.get(gid, key, default)

    # ═════ اقتراحات ═════
    @commands.command(name="setsuggest", help="تحديد روم الاقتراحات")
    @commands.has_permissions(manage_guild=True)
    async def setsuggest(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "sug:channel", channel.id)
        await reply_ok(ctx, f"روم الاقتراحات: {channel.mention}")

    @hybrid(name="suggest", aliases=["اقتراح"], description="إرسال اقتراح للإدارة")
    @commands.cooldown(1, 60, commands.BucketType.user)
    async def suggest(self, ctx, *, suggestion: str):
        """إرسال اقتراح"""
        ch = ctx.guild.get_channel(self.g(ctx.guild.id, "sug:channel", 0))
        if not ch:
            return await reply_err(ctx, "لم يتم تحديد روم الاقتراحات (`setsuggest`).")
        n = self.g(ctx.guild.id, "sug:counter", 0) + 1
        self.bot.db.set(ctx.guild.id, "sug:counter", n)
        e = make_embed(f"💡 اقتراح #{n}", clean_text(suggestion, 3800), WARN_COLOR)
        e.set_author(name=str(ctx.author), icon_url=ctx.author.display_avatar.url)
        e.add_field(name="الحالة", value="⏳ قيد المراجعة")
        msg = await ch.send(embed=e)
        for r in ("👍", "👎"):
            await msg.add_reaction(r)
        self.bot.db.set(ctx.guild.id, f"sug:{n}", msg.id)
        await reply_ok(ctx, f"تم إرسال اقتراحك #{n} في {ch.mention}")

    async def _resolve_suggestion(self, ctx, num: int, status: str, color: int, reason: str):
        mid, ch = self.g(ctx.guild.id, f"sug:{num}"), ctx.guild.get_channel(self.g(ctx.guild.id, "sug:channel", 0))
        if not mid or not ch:
            return await reply_err(ctx, "اقتراح غير موجود.")
        try:
            msg = await ch.fetch_message(mid)
        except discord.HTTPException:
            return await reply_err(ctx, "تعذر إيجاد رسالة الاقتراح.")
        e = msg.embeds[0]
        e.color = color
        e.clear_fields()
        e.add_field(name="الحالة", value=f"{status} بواسطة {ctx.author.mention}")
        e.add_field(name="السبب", value=clean_text(reason, 500), inline=False)
        await msg.edit(embed=e)
        await reply_ok(ctx, f"تم تحديث الاقتراح #{num}")

    @commands.command(name="approve", aliases=["قبول"], help="قبول اقتراح: approve <رقم> [سبب]")
    @commands.has_permissions(manage_guild=True)
    async def approve(self, ctx, number: int, *, reason: str = "بدون سبب"):
        await self._resolve_suggestion(ctx, number, "✅ مقبول", OK_COLOR, reason)

    @commands.command(name="deny", aliases=["رفض"], help="رفض اقتراح: deny <رقم> [سبب]")
    @commands.has_permissions(manage_guild=True)
    async def deny(self, ctx, number: int, *, reason: str = "بدون سبب"):
        await self._resolve_suggestion(ctx, number, "❌ مرفوض", ERR_COLOR, reason)

    # ═════ ستار بورد ═════
    @hgroup(name="starboard", aliases=["نجوم"], description="إعدادات ستار بورد")
    @commands.has_permissions(manage_guild=True)
    async def starboard(self, ctx):
        """عرض إعدادات الستار بورد"""
        ch, th = self.g(ctx.guild.id, "sb:channel"), self.g(ctx.guild.id, "sb:threshold", 3)
        await ctx.send(embed=info_embed(f"الروم: {f'<#{ch}>' if ch else '❌'}\nالعدد المطلوب: **{th}** ⭐", "⭐ ستار بورد"))

    @starboard.command(name="set", description="تحديد الروم والعدد المطلوب من النجوم")
    @commands.has_permissions(manage_guild=True)
    async def sb_set(self, ctx, channel: discord.TextChannel, threshold: commands.Range[int, 1, 50] = 3):
        self.bot.db.set(ctx.guild.id, "sb:channel", channel.id)
        self.bot.db.set(ctx.guild.id, "sb:threshold", threshold)
        await reply_ok(ctx, f"الستار بورد: {channel.mention} بعدد **{threshold}** ⭐")

    @starboard.command(name="off", description="إيقاف الستار بورد")
    @commands.has_permissions(manage_guild=True)
    async def sb_off(self, ctx):
        self.bot.db.delete(ctx.guild.id, "sb:channel")
        await reply_ok(ctx, "تم الإيقاف.")

    async def _star_update(self, p: discord.RawReactionActionEvent):
        if not p.guild_id or str(p.emoji) != "⭐":
            return
        sb_id = self.g(p.guild_id, "sb:channel")
        guild = self.bot.get_guild(p.guild_id)
        if not sb_id or not guild or p.channel_id == sb_id:
            return
        sb, src = guild.get_channel(sb_id), guild.get_channel(p.channel_id)
        if not sb or not src:
            return
        try:
            msg = await src.fetch_message(p.message_id)
        except discord.HTTPException:
            return
        react = discord.utils.get(msg.reactions, emoji="⭐")
        users = [u async for u in react.users() if u.id != msg.author.id and not u.bot] if react else []
        n = len(users)
        row = self.bot.db.one("SELECT * FROM starboard WHERE guild_id=? AND message_id=?", (p.guild_id, p.message_id))
        if row:
            try:
                sm = await sb.fetch_message(row["star_message_id"])
                await sm.edit(content=f"⭐ **{n}** | {src.mention}")
            except discord.HTTPException:
                pass
            return
        if n < self.g(p.guild_id, "sb:threshold", 3):
            return
        e = make_embed(None, msg.content[:3500] or None, 0xFFAC33, timestamp=msg.created_at)
        e.set_author(name=msg.author.display_name, icon_url=msg.author.display_avatar.url)
        e.add_field(name="المصدر", value=f"[اذهب للرسالة]({msg.jump_url})")
        if msg.attachments:
            e.set_image(url=msg.attachments[0].url)
        sm = await sb.send(f"⭐ **{n}** | {src.mention}", embed=e)
        self.bot.db.execute("INSERT OR REPLACE INTO starboard VALUES(?,?,?)", (p.guild_id, p.message_id, sm.id))

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, p):
        await self._star_update(p)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, p):
        await self._star_update(p)

    # ═════ رسالة ثابتة (Sticky) ═════
    @hgroup(name="sticky", aliases=["ثابتة"], description="رسالة ثابتة أسفل الروم")
    @commands.has_permissions(manage_messages=True)
    async def sticky(self, ctx):
        """رسالة تبقى دائماً في أسفل الروم"""
        await ctx.send(embed=info_embed("`sticky set <نص>` لتعيين رسالة ثابتة • `sticky remove` للإزالة"))

    @sticky.command(name="set", description="تعيين رسالة ثابتة في هذا الروم")
    @commands.has_permissions(manage_messages=True)
    async def sticky_set(self, ctx, *, text: str):
        self.bot.db.execute("INSERT OR REPLACE INTO sticky(guild_id,channel_id,content,last_id) VALUES(?,?,?,0)", (ctx.guild.id, ctx.channel.id, clean_text(text, 1800)))
        await reply_ok(ctx, "تم تعيين الرسالة الثابتة.")

    @sticky.command(name="remove", description="إزالة الرسالة الثابتة من هذا الروم")
    @commands.has_permissions(manage_messages=True)
    async def sticky_remove(self, ctx):
        row = self.bot.db.one("SELECT * FROM sticky WHERE guild_id=? AND channel_id=?", (ctx.guild.id, ctx.channel.id))
        if row and row["last_id"]:
            try:
                await (await ctx.channel.fetch_message(row["last_id"])).delete()
            except discord.HTTPException:
                pass
        self.bot.db.execute("DELETE FROM sticky WHERE guild_id=? AND channel_id=?", (ctx.guild.id, ctx.channel.id))
        await reply_ok(ctx, "تمت الإزالة.")

    async def _sticky_task(self, m: discord.Message, row):
        try:
            await asyncio.sleep(3)
            if row["last_id"]:
                try:
                    await (await m.channel.fetch_message(row["last_id"])).delete()
                except discord.HTTPException:
                    pass
            new = await m.channel.send(embed=make_embed("📌 رسالة ثابتة", row["content"], 0x95A5A6))
            self.bot.db.execute("UPDATE sticky SET last_id=? WHERE guild_id=? AND channel_id=?", (new.id, m.guild.id, m.channel.id))
        except discord.HTTPException:
            pass
        finally:
            self.sticky_pending.discard(m.channel.id)

    # ═════ عدّ ═════
    @hgroup(name="counting", aliases=["عد"], description="لعبة العد الجماعي")
    @commands.has_permissions(manage_guild=True)
    async def counting(self, ctx):
        """حالة لعبة العد"""
        ch = self.g(ctx.guild.id, "ct:channel")
        await ctx.send(embed=info_embed(f"الروم: {f'<#{ch}>' if ch else '❌'}\nالعدد الحالي: **{self.g(ctx.guild.id, 'ct:count', 0)}**\nأعلى رقم: **{self.g(ctx.guild.id, 'ct:best', 0)}**", "🔢 العد"))

    @counting.command(name="set", description="تحديد روم العد")
    @commands.has_permissions(manage_guild=True)
    async def ct_set(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "ct:channel", channel.id)
        self.bot.db.set(ctx.guild.id, "ct:count", 0)
        self.bot.db.set(ctx.guild.id, "ct:last", 0)
        await reply_ok(ctx, f"روم العد: {channel.mention} — ابدؤوا من **1**!")

    @counting.command(name="off", description="إيقاف لعبة العد")
    @commands.has_permissions(manage_guild=True)
    async def ct_off(self, ctx):
        self.bot.db.delete(ctx.guild.id, "ct:channel")
        await reply_ok(ctx, "تم الإيقاف.")

    async def _counting(self, m: discord.Message) -> bool:
        gid = m.guild.id
        if m.channel.id != self.g(gid, "ct:channel", 0):
            return False
        text = m.content.strip()
        count, last = self.g(gid, "ct:count", 0), self.g(gid, "ct:last", 0)
        if not text.isdigit():
            try:
                await m.delete()
            except discord.HTTPException:
                pass
            return True
        if int(text) == count + 1 and m.author.id != last:
            self.bot.db.set(gid, "ct:count", count + 1)
            self.bot.db.set(gid, "ct:last", m.author.id)
            if count + 1 > self.g(gid, "ct:best", 0):
                self.bot.db.set(gid, "ct:best", count + 1)
            try:
                await m.add_reaction("✅")
            except discord.HTTPException:
                pass
        else:
            why = "لا يمكنك العد مرتين متتاليتين" if int(text) == count + 1 else f"الرقم الصحيح كان {count + 1}"
            self.bot.db.set(gid, "ct:count", 0)
            self.bot.db.set(gid, "ct:last", 0)
            try:
                await m.add_reaction("❌")
                await m.channel.send(embed=err_embed(f"{m.author.mention} أفسد العد عند **{count}**! {why}. نبدأ من **1**."))
            except discord.HTTPException:
                pass
        return True

    @commands.Cog.listener()
    async def on_message(self, m: discord.Message):
        if m.author.bot or not m.guild:
            return
        if await self._counting(m):
            return
        row = self.bot.db.one("SELECT * FROM sticky WHERE guild_id=? AND channel_id=?", (m.guild.id, m.channel.id))
        if row and m.channel.id not in self.sticky_pending:
            self.sticky_pending.add(m.channel.id)
            asyncio.create_task(self._sticky_task(m, row))

    # ═════ رومات صوتية مؤقتة ═════
    @hgroup(name="tempvoice", aliases=["tv", "صوت_مؤقت"], description="رومات صوتية مؤقتة")
    @commands.has_permissions(manage_channels=True)
    async def tempvoice(self, ctx):
        """حالة الرومات المؤقتة"""
        c = self.g(ctx.guild.id, "tv:creator")
        await ctx.send(embed=info_embed(f"روم الإنشاء: {f'<#{c}>' if c else '❌'}\n`tempvoice set #روم_صوتي` لتفعيلها", "🔊 الرومات المؤقتة"))

    @tempvoice.command(name="set", description="تحديد روم الإنشاء (من يدخله يحصل على روم خاص)")
    @commands.has_permissions(manage_channels=True)
    async def tv_set(self, ctx, channel: discord.VoiceChannel):
        self.bot.db.set(ctx.guild.id, "tv:creator", channel.id)
        await reply_ok(ctx, f"من يدخل **{channel.name}** سيحصل على روم صوتي خاص.")

    @tempvoice.command(name="off", description="إيقاف الرومات المؤقتة")
    @commands.has_permissions(manage_channels=True)
    async def tv_off(self, ctx):
        self.bot.db.delete(ctx.guild.id, "tv:creator")
        await reply_ok(ctx, "تم الإيقاف.")

    @commands.Cog.listener()
    async def on_voice_state_update(self, m: discord.Member, b: discord.VoiceState, a: discord.VoiceState):
        gid = m.guild.id
        temps = self.g(gid, "tv:temps", [])
        if b.channel and b.channel.id in temps and not b.channel.members:
            try:
                await b.channel.delete(reason="temp voice empty")
            except discord.HTTPException:
                pass
            temps.remove(b.channel.id)
            self.bot.db.set(gid, "tv:temps", temps)
        if a.channel and a.channel.id == self.g(gid, "tv:creator", 0) and not m.bot:
            try:
                ow = {m: discord.PermissionOverwrite(manage_channels=True, move_members=True, connect=True)}
                ch = await m.guild.create_voice_channel(f"🔊 {m.display_name}"[:100], category=a.channel.category, overwrites=ow, reason="temp voice")
                temps.append(ch.id)
                self.bot.db.set(gid, "tv:temps", temps)
                await m.move_to(ch)
            except discord.HTTPException:
                pass

    # ═════ أعياد الميلاد ═════
    @hgroup(name="birthday", aliases=["bd", "ميلاد"], description="أعياد الميلاد", fallback="show")
    async def birthday(self, ctx, member: Optional[discord.Member] = None):
        """عرض عيد ميلاد عضو"""
        member = member or ctx.author
        r = self.bot.db.one("SELECT * FROM birthdays WHERE guild_id=? AND user_id=?", (ctx.guild.id, member.id))
        await (ctx.send(embed=info_embed(f"🎂 {member.mention}: **{r['day']}/{r['month']}**")) if r else reply_err(ctx, "لم يسجّل عيد ميلاده."))

    @birthday.command(name="set", description="تسجيل عيد ميلادك بصيغة يوم/شهر")
    async def bd_set(self, ctx, day: commands.Range[int, 1, 31], month: commands.Range[int, 1, 12]):
        try:
            datetime.date(2024, month, day)
        except ValueError:
            return await reply_err(ctx, "تاريخ غير صالح.")
        self.bot.db.execute("INSERT OR REPLACE INTO birthdays VALUES(?,?,?,?)", (ctx.guild.id, ctx.author.id, day, month))
        await reply_ok(ctx, f"تم تسجيل عيد ميلادك: **{day}/{month}** 🎂")

    @birthday.command(name="remove", description="حذف عيد ميلادك")
    async def bd_remove(self, ctx):
        self.bot.db.execute("DELETE FROM birthdays WHERE guild_id=? AND user_id=?", (ctx.guild.id, ctx.author.id))
        await reply_ok(ctx, "تم الحذف.")

    @birthday.command(name="list", description="الأعياد القادمة")
    async def bd_list(self, ctx):
        rows = self.bot.db.all("SELECT * FROM birthdays WHERE guild_id=?", (ctx.guild.id,))
        today = datetime.date.today()

        def nxt(r):
            try:
                d = datetime.date(today.year, r["month"], r["day"])
            except ValueError:
                d = datetime.date(today.year, 3, 1)
            return d if d >= today else d.replace(year=today.year + 1)
        rows = sorted(rows, key=nxt)
        await paginate(ctx, build_pages("🎂 أعياد الميلاد القادمة", [f"<@{r['user_id']}> — **{r['day']}/{r['month']}**" for r in rows] or ["لا يوجد."], 10, 0xFF69B4))

    @birthday.command(name="channel", description="تحديد روم التهنئة")
    @commands.has_permissions(manage_guild=True)
    async def bd_channel(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "bd:channel", channel.id)
        await reply_ok(ctx, f"روم التهنئة: {channel.mention}")

    @birthday.command(name="role", description="رتبة تعطى ليوم الميلاد")
    @commands.has_permissions(manage_guild=True)
    async def bd_role(self, ctx, role: discord.Role):
        if role >= ctx.guild.me.top_role or role.permissions.administrator:
            return await reply_err(ctx, "رتبة غير صالحة.")
        self.bot.db.set(ctx.guild.id, "bd:role", role.id)
        await reply_ok(ctx, f"رتبة الميلاد: {role.mention}")

    @tasks.loop(minutes=30)
    async def birthday_loop(self):
        today = datetime.datetime.now(datetime.timezone.utc).date()
        for guild in self.bot.guilds:
            if self.g(guild.id, "bd:last") == today.isoformat():
                continue
            ch = guild.get_channel(self.g(guild.id, "bd:channel", 0))
            role = guild.get_role(self.g(guild.id, "bd:role", 0))
            if role:   # تنظيف رتبة الأمس
                for m in list(role.members):
                    try:
                        await m.remove_roles(role, reason="birthday ended")
                    except discord.HTTPException:
                        pass
            for r in self.bot.db.all("SELECT * FROM birthdays WHERE guild_id=? AND day=? AND month=?", (guild.id, today.day, today.month)):
                m = guild.get_member(r["user_id"])
                if not m:
                    continue
                try:
                    if role:
                        await m.add_roles(role, reason="birthday")
                    if ch:
                        await ch.send(embed=make_embed("🎂 عيد ميلاد سعيد!", f"كل عام وأنت بخير {m.mention} 🎉🎈", 0xFF69B4), allowed_mentions=discord.AllowedMentions(users=True))
                except discord.HTTPException:
                    pass
            self.bot.db.set(guild.id, "bd:last", today.isoformat())

    @birthday_loop.before_loop
    async def _bb(self):
        await self.bot.wait_until_ready()


# ═══════════════════════════════════════════════════════════════════════
#  المجدول (تذكيرات + حظر مؤقت + رتب مؤقتة)
# ═══════════════════════════════════════════════════════════════════════
@register
class Scheduler(commands.Cog):
    """مهام خلفية (بدون أوامر)"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.tick.start()

    def cog_unload(self):
        self.tick.cancel()

    @tasks.loop(seconds=20)
    async def tick(self):
        db, now = self.bot.db, time.time()
        for r in db.all("SELECT * FROM reminders WHERE due<=?", (now,)):
            db.execute("DELETE FROM reminders WHERE id=?", (r["id"],))
            e = make_embed("⏰ تذكير", r["message"], WARN_COLOR)
            ch = self.bot.get_channel(r["channel_id"])
            try:
                if ch:
                    await ch.send(content=f"<@{r['user_id']}>", embed=e, allowed_mentions=discord.AllowedMentions(users=[discord.Object(id=r["user_id"])]))
                else:
                    user = await self.bot.fetch_user(r["user_id"])
                    await user.send(embed=e)
            except discord.HTTPException:
                pass
        for r in db.all("SELECT * FROM tempbans WHERE until<=?", (now,)):
            db.execute("DELETE FROM tempbans WHERE guild_id=? AND user_id=?", (r["guild_id"], r["user_id"]))
            g = self.bot.get_guild(r["guild_id"])
            if g:
                try:
                    await g.unban(discord.Object(id=r["user_id"]), reason="انتهاء الحظر المؤقت")
                except discord.HTTPException:
                    pass
        for r in db.all("SELECT * FROM temproles WHERE until<=?", (now,)):
            db.execute("DELETE FROM temproles WHERE guild_id=? AND user_id=? AND role_id=?", (r["guild_id"], r["user_id"], r["role_id"]))
            g = self.bot.get_guild(r["guild_id"])
            m = g.get_member(r["user_id"]) if g else None
            role = g.get_role(r["role_id"]) if g else None
            if m and role:
                try:
                    await m.remove_roles(role, reason="انتهاء الرتبة المؤقتة")
                except discord.HTTPException:
                    pass

    @tick.before_loop
    async def _b(self):
        await self.bot.wait_until_ready()

    @tick.error
    async def _err(self, exc):
        log.error("scheduler error: %s", exc)


# ═══════════════════════════════════════════════════════════════════════
#  الموسيقى (يحتاج yt-dlp + FFmpeg + PyNaCl)
# ═══════════════════════════════════════════════════════════════════════
YTDL_OPTS = {
    "format": "bestaudio/best", "noplaylist": True, "quiet": True, "no_warnings": True,
    "default_search": "ytsearch", "source_address": "0.0.0.0", "socket_timeout": 10,
}
FFMPEG_OPTS = {"before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5", "options": "-vn"}
ALLOWED_HOSTS = ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be", "soundcloud.com", "www.soundcloud.com")


def validate_music_query(q: str) -> Optional[str]:
    """حماية: لا نسمح بروابط محلية/ملفات (file:// أو شبكات داخلية)، فقط يوتيوب/ساوندكلاود أو بحث نصي."""
    q = q.strip()[:200]
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://", q) or q.lower().startswith(("www.", "file:", "data:")):
        url = q if "://" in q else "https://" + q
        p = urllib.parse.urlparse(url)
        if p.scheme not in ("http", "https") or (p.hostname or "").lower() not in ALLOWED_HOSTS:
            return None
        return url
    return q if q else None


class Track:
    def __init__(self, data: dict, requester):
        self.title = data.get("title", "Unknown")
        self.stream_url = data.get("url")
        self.webpage = data.get("webpage_url", "")
        self.duration = int(data.get("duration") or 0)
        self.thumbnail = data.get("thumbnail")
        self.requester = requester

    @property
    def length(self) -> str:
        if not self.duration:
            return "بث مباشر"
        m, s = divmod(self.duration, 60)
        h, m = divmod(m, 60)
        return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class GuildPlayer:
    def __init__(self):
        self.queue: collections.deque = collections.deque()
        self.current: Optional[Track] = None
        self.loop = False
        self.volume = 0.5
        self.text_channel = None


@register
class Music(commands.Cog):
    """تشغيل الموسيقى في الرومات الصوتية"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.players: Dict[int, GuildPlayer] = {}

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        if yt_dlp is None:
            await ctx.send(embed=err_embed("الموسيقى تحتاج مكتبة yt-dlp:\n`pip install yt-dlp` ثم أعد تشغيل البوت. وتأكد من تثبيت FFmpeg."))
            return False
        return True

    def player(self, gid: int) -> GuildPlayer:
        return self.players.setdefault(gid, GuildPlayer())

    async def _ensure_voice(self, ctx) -> Optional[discord.VoiceClient]:
        if not ctx.author.voice or not ctx.author.voice.channel:
            await reply_err(ctx, "ادخل روماً صوتياً أولاً.")
            return None
        vc = ctx.guild.voice_client
        if vc is None:
            vc = await ctx.author.voice.channel.connect(self_deaf=True)
        elif vc.channel != ctx.author.voice.channel:
            await vc.move_to(ctx.author.voice.channel)
        return vc

    async def _extract(self, query: str) -> Optional[dict]:
        loop = asyncio.get_running_loop()

        def run():
            with yt_dlp.YoutubeDL(YTDL_OPTS) as ydl:
                info = ydl.extract_info(query, download=False)
                if info and "entries" in info:
                    info = info["entries"][0] if info["entries"] else None
                return info
        try:
            return await asyncio.wait_for(loop.run_in_executor(None, run), timeout=30)
        except Exception as exc:
            log.warning("yt-dlp error: %s", exc)
            return None

    async def _advance(self, guild: discord.Guild):
        pl = self.player(guild.id)
        vc = guild.voice_client
        if vc is None:
            return
        if pl.loop and pl.current:
            track = pl.current
        elif pl.queue:
            track = pl.queue.popleft()
        else:
            pl.current = None
            return
        pl.current = track
        try:
            src = discord.PCMVolumeTransformer(discord.FFmpegPCMAudio(track.stream_url, **FFMPEG_OPTS), volume=pl.volume)
        except Exception:
            if pl.text_channel:
                await pl.text_channel.send(embed=err_embed("تعذر تشغيل الأغنية. تأكد من تثبيت FFmpeg."))
            return
        vc.play(src, after=lambda err: asyncio.run_coroutine_threadsafe(self._advance(guild), self.bot.loop))
        if pl.text_channel and not pl.loop:
            e = make_embed("🎶 يتم التشغيل الآن", f"[{track.title}]({track.webpage})", EMBED_COLOR)
            e.add_field(name="المدة", value=track.length).add_field(name="بطلب", value=track.requester.mention)
            if track.thumbnail:
                e.set_thumbnail(url=track.thumbnail)
            await pl.text_channel.send(embed=e)

    @hybrid(name="play", aliases=["p", "شغل"], description="تشغيل أغنية (اسم أو رابط يوتيوب)")
    async def play(self, ctx, *, query: str):
        """تشغيل أغنية"""
        q = validate_music_query(query)
        if not q:
            return await reply_err(ctx, "مسموح فقط بالبحث النصي أو روابط يوتيوب/ساوندكلاود.")
        await ctx.defer()
        vc = await self._ensure_voice(ctx)
        if vc is None:
            return
        data = await self._extract(q)
        if not data:
            return await reply_err(ctx, "لم أجد نتائج أو تعذر جلب الأغنية.")
        pl = self.player(ctx.guild.id)
        pl.text_channel = ctx.channel
        if len(pl.queue) >= 100:
            return await reply_err(ctx, "القائمة ممتلئة (100).")
        track = Track(data, ctx.author)
        pl.queue.append(track)
        if vc.is_playing() or vc.is_paused():
            await ctx.send(embed=ok_embed(f"تمت الإضافة للقائمة: **{discord.utils.escape_markdown(track.title)}** (#{len(pl.queue)})"))
        else:
            await ctx.send(embed=ok_embed(f"جاري التحضير: **{discord.utils.escape_markdown(track.title)}**"))
            await self._advance(ctx.guild)

    @commands.command(name="pause", aliases=["ايقاف_مؤقت"], help="إيقاف مؤقت")
    async def pause(self, ctx):
        vc = ctx.guild.voice_client
        if vc and vc.is_playing():
            vc.pause()
            await reply_ok(ctx, "⏸️ تم الإيقاف المؤقت.")
        else:
            await reply_err(ctx, "لا يوجد شيء يعمل.")

    @commands.command(name="resume", aliases=["استمرار"], help="استكمال التشغيل")
    async def resume(self, ctx):
        vc = ctx.guild.voice_client
        if vc and vc.is_paused():
            vc.resume()
            await reply_ok(ctx, "▶️ تم الاستكمال.")
        else:
            await reply_err(ctx, "التشغيل ليس متوقفاً مؤقتاً.")

    @commands.command(name="skip", aliases=["تخطي", "s"], help="تخطي الأغنية الحالية")
    async def skip(self, ctx):
        vc = ctx.guild.voice_client
        if vc and (vc.is_playing() or vc.is_paused()):
            pl = self.player(ctx.guild.id)
            was_loop, pl.loop = pl.loop, False
            vc.stop()
            pl.loop = was_loop
            await reply_ok(ctx, "⏭️ تم التخطي.")
        else:
            await reply_err(ctx, "لا يوجد شيء يعمل.")

    @commands.command(name="stop", aliases=["ايقاف"], help="إيقاف الموسيقى ومسح القائمة")
    async def stop(self, ctx):
        vc = ctx.guild.voice_client
        pl = self.player(ctx.guild.id)
        pl.queue.clear()
        pl.loop = False
        pl.current = None
        if vc:
            vc.stop()
        await reply_ok(ctx, "⏹️ تم الإيقاف ومسح القائمة.")

    @commands.command(name="leave", aliases=["disconnect", "اخرج"], help="خروج البوت من الروم الصوتي")
    async def leave(self, ctx):
        vc = ctx.guild.voice_client
        if not vc:
            return await reply_err(ctx, "أنا لست في روم صوتي.")
        self.players.pop(ctx.guild.id, None)
        await vc.disconnect()
        await reply_ok(ctx, "👋 تم الخروج.")

    @commands.command(name="queue", aliases=["q", "قائمة"], help="عرض قائمة التشغيل")
    async def queue(self, ctx):
        pl = self.player(ctx.guild.id)
        lines = []
        if pl.current:
            lines.append(f"▶️ **الآن:** {discord.utils.escape_markdown(pl.current.title)} `{pl.current.length}`")
        lines += [f"`{i}.` {discord.utils.escape_markdown(t.title)} `{t.length}`" for i, t in enumerate(pl.queue, 1)]
        await paginate(ctx, build_pages("🎼 قائمة التشغيل", lines or ["القائمة فارغة."], 10))

    @commands.command(name="nowplaying", aliases=["np", "الان"], help="الأغنية الحالية")
    async def nowplaying(self, ctx):
        pl = self.player(ctx.guild.id)
        if not pl.current:
            return await reply_err(ctx, "لا يوجد شيء يعمل.")
        t = pl.current
        e = make_embed("🎶 الآن", f"[{t.title}]({t.webpage})\nالمدة: `{t.length}`\nبطلب: {t.requester.mention}")
        if t.thumbnail:
            e.set_thumbnail(url=t.thumbnail)
        await ctx.send(embed=e)

    @commands.command(name="volume", aliases=["vol", "صوت"], help="ضبط مستوى الصوت 1-100")
    async def volume(self, ctx, level: commands.Range[int, 1, 100]):
        pl = self.player(ctx.guild.id)
        pl.volume = level / 100
        vc = ctx.guild.voice_client
        if vc and vc.source and isinstance(vc.source, discord.PCMVolumeTransformer):
            vc.source.volume = pl.volume
        await reply_ok(ctx, f"🔊 مستوى الصوت: **{level}%**")

    @commands.command(name="loop", aliases=["تكرار"], help="تكرار الأغنية الحالية")
    async def loop_cmd(self, ctx):
        pl = self.player(ctx.guild.id)
        pl.loop = not pl.loop
        await reply_ok(ctx, f"🔁 التكرار: **{'مفعل' if pl.loop else 'معطل'}**")

    @commands.command(name="shuffle", aliases=["خلط"], help="خلط قائمة التشغيل")
    async def shuffle(self, ctx):
        pl = self.player(ctx.guild.id)
        items = list(pl.queue)
        random.shuffle(items)
        pl.queue = collections.deque(items)
        await reply_ok(ctx, "🔀 تم خلط القائمة.")

    @commands.command(name="remove", aliases=["حذف_اغنية"], help="حذف أغنية من القائمة برقمها")
    async def remove_track(self, ctx, index: commands.Range[int, 1, 100]):
        pl = self.player(ctx.guild.id)
        if index > len(pl.queue):
            return await reply_err(ctx, "رقم غير موجود.")
        items = list(pl.queue)
        t = items.pop(index - 1)
        pl.queue = collections.deque(items)
        await reply_ok(ctx, f"تم حذف **{discord.utils.escape_markdown(t.title)}**")

    @commands.command(name="clearqueue", aliases=["مسح_القائمة"], help="مسح قائمة الانتظار")
    async def clearqueue(self, ctx):
        self.player(ctx.guild.id).queue.clear()
        await reply_ok(ctx, "تم مسح القائمة.")

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        vc = member.guild.voice_client
        if vc and vc.channel and before.channel == vc.channel and not [m for m in vc.channel.members if not m.bot]:
            await asyncio.sleep(60)
            if vc.is_connected() and not [m for m in vc.channel.members if not m.bot]:
                self.players.pop(member.guild.id, None)
                await vc.disconnect()


# ═══════════════════════════════════════════════════════════════════════
#  نقطة التشغيل
# ═══════════════════════════════════════════════════════════════════════
def get_token() -> Optional[str]:
    token = (os.getenv("DISCORD_TOKEN") or "").strip()
    if token and not token.upper().startswith("YOUR_"):
        return token
    if sys.stdin and sys.stdin.isatty():
        print("لم يتم العثور على DISCORD_TOKEN في البيئة أو ملف .env")
        try:
            token = getpass.getpass("الصق توكن البوت هنا (لن يظهر أثناء الكتابة): ").strip()
        except (EOFError, KeyboardInterrupt):
            return None
        return token or None
    return None


def main():
    token = get_token()
    if not token:
        print("❌ لم تضع توكن البوت!")
        print("   ضعه في متغير البيئة DISCORD_TOKEN أو في ملف .env بجانب app.py:")
        print("   DISCORD_TOKEN=xxxxxxxx")
        sys.exit(1)
    if not TOKEN_RE.fullmatch(token):
        log.warning("شكل التوكن غير معتاد، تأكد من نسخه كاملاً من Developer Portal.")
    bot = LegendBot()
    try:
        bot.run(token, log_handler=None)
    except discord.LoginFailure:
        print("❌ التوكن غير صحيح. أعد توليده من Developer Portal > Bot > Reset Token.")
    except discord.PrivilegedIntentsRequired:
        print("❌ فعّل Server Members Intent و Message Content Intent من Developer Portal > Bot.")


if __name__ == "__main__":
    main()
