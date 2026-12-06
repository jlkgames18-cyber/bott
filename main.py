#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════╗
║                    LEGEND BOT  -  البوت الأسطوري                      ║
║          بوت ديسكورد متكامل في ملف واحد (app.py) - discord.py 2.x     ║
╠══════════════════════════════════════════════════════════════════════╣
║  الأقسام: إدارة • حماية • لوق • ترحيب • لفلات • اقتصاد • ألعاب •       ║
║  ترفيه • أدوات • تذاكر • جيف اواي • ستار بورد • اقتراحات • ردود •      ║
║  رومات مؤقتة • عد • أعياد ميلاد • موسيقى • أوامر مالك                  ║
╠══════════════════════════════════════════════════════════════════════╣
║  التشغيل:                                                            ║
║     pip install -U "discord.py[voice]" aiohttp yt-dlp                ║
║     python app.py                                                    ║
║  مهم: فعّل Privileged Intents الثلاثة من Developer Portal            ║
║       (Presence / Server Members / Message Content)                  ║
╚══════════════════════════════════════════════════════════════════════╝
"""

import asyncio
import ast
import base64
import collections
import datetime
import hashlib
import io
import itertools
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
import textwrap
import threading
import time
import traceback
from typing import Any, Dict, List, Literal, Optional, Union

try:
    import aiohttp
    import discord
    from discord import app_commands
    from discord.ext import commands, tasks
except ImportError:  # pragma: no cover
    print("المكتبات غير مثبتة. شغّل الأمر التالي أولاً:")
    print('    pip install -U "discord.py[voice]" aiohttp yt-dlp')
    sys.exit(1)

try:
    import yt_dlp  # اختياري - للموسيقى
except ImportError:  # pragma: no cover
    yt_dlp = None

# ═══════════════════════════════════════════════════════════════════════
#                              الإعدادات
# ═══════════════════════════════════════════════════════════════════════
TOKEN = "MTU3MzY5NDM1NTE5NjIxNTM2Ng.GQdn_G.30g5wMoZKxvYu8bPCHAfoLS6wkH_xu2KTR-O-c"
DEFAULT_PREFIX = "!"
OWNER_IDS: list[int] = [1534520494378717356]
DB_PATH = "legend_bot.db"
BOT_NAME = "Legend Bot"
EMBED_COLOR = 0x5865F2
OK_COLOR = 0x2ECC71
ERR_COLOR = 0xE74C3C
WARN_COLOR = 0xF1C40F
INFO_COLOR = 0x3498DB
CURRENCY = "🪙"
VERSION = "3.0.0"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("legend")

COG_CLASSES: list = []


def register(cls):
    """ديكوريتر لتسجيل الكوجات تلقائياً."""
    COG_CLASSES.append(cls)
    return cls


# ----- إدارة حد أوامر السلاش (100 كحد أقصى في ديسكورد) -----
# الأوامر التالية تعمل بالبريفكس فقط لتوفير مساحة لأهم أوامر السلاش
NO_SLASH = {"softban", "massban", "banlist", "note", "notes", "cleanbots", "nuke", "lockdown", "unlockdown", "hide", "unhide", "createrole", "deleterole", "vcmute", "vcunmute", "vcmoveall", "roleall", "setmodlog", "setleave", "leavemsg", "welcomedm", "testwelcome", "setboost", "setxp", "addxp", "resetlevels", "levelroles", "levelchannel", "levelmsg", "levels", "xpboost", "beg", "fish", "mine", "addmoney", "resetmoney", "shopremove", "stats", "invite", "servericon", "channelinfo", "roles", "inrole", "emojis", "stealemoji", "color", "base64", "snowflake", "delremind", "ticketadd", "ticketremove", "ticketrename", "greroll", "glist", "responders", "setstarboard", "setsuggest", "settempvoice", "setcounting", "sticky", "approve", "deny", "shuffle", "loop", "nowplaying", "qr"}
_slash_used = 0


def hybrid_command(name=None, **attrs):
    """نسخة من commands.hybrid_command تحترم حد 100 أمر سلاش."""
    global _slash_used
    if name in NO_SLASH or _slash_used >= 94:
        attrs["with_app_command"] = False
    else:
        _slash_used += 1
    return commands.hybrid_command(name=name, **attrs)


# ═══════════════════════════════════════════════════════════════════════
#                            قاعدة البيانات
# ═══════════════════════════════════════════════════════════════════════
class Database:
    """غلاف بسيط حول sqlite3 مع قفل لحماية الخيوط."""

    SCHEMA = """
    CREATE TABLE IF NOT EXISTS settings(guild_id INTEGER, key TEXT, value TEXT, PRIMARY KEY(guild_id, key));
    CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER, user_id INTEGER, mod_id INTEGER, action TEXT, reason TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS warnings(id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER, user_id INTEGER, mod_id INTEGER, reason TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER, user_id INTEGER, mod_id INTEGER, note TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS economy(guild_id INTEGER, user_id INTEGER, wallet INTEGER DEFAULT 0, bank INTEGER DEFAULT 0, streak INTEGER DEFAULT 0, PRIMARY KEY(guild_id, user_id));
    CREATE TABLE IF NOT EXISTS cooldowns(guild_id INTEGER, user_id INTEGER, name TEXT, until REAL, PRIMARY KEY(guild_id, user_id, name));
    CREATE TABLE IF NOT EXISTS levels(guild_id INTEGER, user_id INTEGER, xp INTEGER DEFAULT 0, level INTEGER DEFAULT 0, messages INTEGER DEFAULT 0, PRIMARY KEY(guild_id, user_id));
    CREATE TABLE IF NOT EXISTS inventory(guild_id INTEGER, user_id INTEGER, item TEXT, qty INTEGER DEFAULT 0, PRIMARY KEY(guild_id, user_id, item));
    CREATE TABLE IF NOT EXISTS shop(guild_id INTEGER, name TEXT, price INTEGER, description TEXT, role_id INTEGER, PRIMARY KEY(guild_id, name));
    CREATE TABLE IF NOT EXISTS tags(guild_id INTEGER, name TEXT, content TEXT, author_id INTEGER, uses INTEGER DEFAULT 0, PRIMARY KEY(guild_id, name));
    CREATE TABLE IF NOT EXISTS reminders(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, channel_id INTEGER, message TEXT, due REAL);
    CREATE TABLE IF NOT EXISTS giveaways(id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER, channel_id INTEGER, message_id INTEGER, prize TEXT, winners INTEGER, end_time REAL, ended INTEGER DEFAULT 0, host_id INTEGER);
    CREATE TABLE IF NOT EXISTS giveaway_entries(giveaway_id INTEGER, user_id INTEGER, PRIMARY KEY(giveaway_id, user_id));
    CREATE TABLE IF NOT EXISTS tempbans(guild_id INTEGER, user_id INTEGER, until REAL, PRIMARY KEY(guild_id, user_id));
    CREATE TABLE IF NOT EXISTS afk(guild_id INTEGER, user_id INTEGER, reason TEXT, since REAL, PRIMARY KEY(guild_id, user_id));
    CREATE TABLE IF NOT EXISTS blacklist(user_id INTEGER PRIMARY KEY, reason TEXT);
    CREATE TABLE IF NOT EXISTS birthdays(guild_id INTEGER, user_id INTEGER, day INTEGER, month INTEGER, PRIMARY KEY(guild_id, user_id));
    CREATE TABLE IF NOT EXISTS starboard(guild_id INTEGER, message_id INTEGER, star_message_id INTEGER, PRIMARY KEY(guild_id, message_id));
    CREATE TABLE IF NOT EXISTS autoresponders(guild_id INTEGER, trigger TEXT, response TEXT, PRIMARY KEY(guild_id, trigger));
    CREATE TABLE IF NOT EXISTS command_stats(name TEXT PRIMARY KEY, uses INTEGER DEFAULT 0);
    """

    def __init__(self, path: str):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        with self.lock:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.executescript(self.SCHEMA)
            self.conn.commit()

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

    # ----- إعدادات السيرفر (key/value بصيغة JSON) -----
    def get(self, guild_id: int, key: str, default=None):
        row = self.one("SELECT value FROM settings WHERE guild_id=? AND key=?", (guild_id, key))
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except Exception:
            return default

    def set(self, guild_id: int, key: str, value):
        self.execute(
            "INSERT INTO settings(guild_id,key,value) VALUES(?,?,?) "
            "ON CONFLICT(guild_id,key) DO UPDATE SET value=excluded.value",
            (guild_id, key, json.dumps(value, ensure_ascii=False)),
        )

    def delete(self, guild_id: int, key: str):
        self.execute("DELETE FROM settings WHERE guild_id=? AND key=?", (guild_id, key))


# ----- دوال الاقتصاد المشتركة -----
def eco_get(db: Database, gid: int, uid: int):
    row = db.one("SELECT * FROM economy WHERE guild_id=? AND user_id=?", (gid, uid))
    if row is None:
        db.execute("INSERT INTO economy(guild_id,user_id) VALUES(?,?)", (gid, uid))
        row = db.one("SELECT * FROM economy WHERE guild_id=? AND user_id=?", (gid, uid))
    return row


def eco_add(db: Database, gid: int, uid: int, wallet: int = 0, bank: int = 0):
    eco_get(db, gid, uid)
    db.execute(
        "UPDATE economy SET wallet=wallet+?, bank=bank+? WHERE guild_id=? AND user_id=?",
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
        (gid, uid, mod_id, action, reason, time.time()),
    )
    return cur.lastrowid


# ═══════════════════════════════════════════════════════════════════════
#                           أدوات مساعدة عامة
# ═══════════════════════════════════════════════════════════════════════
def now_utc() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def make_embed(title: Optional[str] = None, description: Optional[str] = None, color: int = EMBED_COLOR, **kw) -> discord.Embed:
    e = discord.Embed(title=title, description=description, color=color, **kw)
    return e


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


def truncate(text: str, limit: int = 1000) -> str:
    text = str(text)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def chunk_list(seq, size: int):
    for i in range(0, len(seq), size):
        yield seq[i : i + size]


_DUR_RE = re.compile(r"(\d+)\s*([smhdwثدسيع])", re.I)
_DUR_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800, "ث": 1, "د": 60, "س": 3600, "ي": 86400, "ع": 604800}


def parse_duration(text: str) -> Optional[int]:
    """يحوّل نص مثل 1h30m أو 2d أو 10د إلى ثواني."""
    if text is None:
        return None
    text = text.strip().lower()
    if text.isdigit():
        return int(text) * 60
    matches = _DUR_RE.findall(text)
    if not matches:
        return None
    return sum(int(n) * _DUR_UNITS[u.lower()] for n, u in matches)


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


async def send_log(bot, guild: discord.Guild, key: str, emb: discord.Embed):
    """يرسل إيمبد إلى روم اللوق المحدد في الإعدادات (logs / modlog ...)."""
    if guild is None:
        return
    cid = bot.db.get(guild.id, key)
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
    )


# ═══════════════════════════════════════════════════════════════════════
#                         واجهات مشتركة (Views)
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
    pages = []
    for group in chunk_list(lines, per_page):
        pages.append(make_embed(title, "\n".join(group), color))
    return pages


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
    """زر بدون منطق داخلي — المعالجة تتم في on_interaction عبر custom_id
    وبهذا تبقى الأزرار تعمل بعد إعادة تشغيل البوت (Persistent)."""

    async def callback(self, interaction: discord.Interaction):
        return


def component_view(*buttons: ComponentButton) -> discord.ui.View:
    v = discord.ui.View(timeout=None)
    for b in buttons:
        v.add_item(b)
    return v


# ═══════════════════════════════════════════════════════════════════════
#                              كلاس البوت
# ═══════════════════════════════════════════════════════════════════════
def _get_prefix(bot: "LegendBot", message: discord.Message):
    prefix = DEFAULT_PREFIX
    if message.guild is not None:
        prefix = bot.db.get(message.guild.id, "prefix", DEFAULT_PREFIX)
    return commands.when_mentioned_or(prefix)(bot, message)


class LegendBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.all()
        super().__init__(
            command_prefix=_get_prefix,
            intents=intents,
            help_command=None,
            case_insensitive=True,
            owner_ids=set(OWNER_IDS),
            allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=True, replied_user=False),
            activity=discord.Activity(type=discord.ActivityType.watching, name=f"{DEFAULT_PREFIX}help | {BOT_NAME}"),
            chunk_guilds_at_startup=False,
        )
        self.db = Database(DB_PATH)
        self.start_time = time.time()
        self.session: Optional[aiohttp.ClientSession] = None
        self.add_check(self._blacklist_check)

    async def _blacklist_check(self, ctx) -> bool:
        if await self.is_owner(ctx.author):
            return True
        return self.db.one("SELECT 1 FROM blacklist WHERE user_id=?", (ctx.author.id,)) is None

    async def setup_hook(self):
        self.session = aiohttp.ClientSession()
        for cls in COG_CLASSES:
            try:
                await self.add_cog(cls(self))
                log.info("تم تحميل الكوج: %s", cls.__name__)
            except Exception:
                log.error("فشل تحميل الكوج %s\n%s", cls.__name__, traceback.format_exc())
        # ديسكورد يسمح بـ 100 أمر سلاش كحد أقصى
        slash = self.tree.get_commands()
        if len(slash) > 100:
            for cmd in slash[100:]:
                self.tree.remove_command(cmd.name)
            log.warning("تم تقليص أوامر السلاش إلى 100 (الباقي يعمل بالبريفكس).")
        try:
            synced = await self.tree.sync()
            log.info("تمت مزامنة %d أمر سلاش", len(synced))
        except Exception as exc:
            log.error("فشلت مزامنة أوامر السلاش: %s", exc)

    async def on_ready(self):
        log.info("البوت جاهز: %s (%s) | السيرفرات: %d", self.user, self.user.id, len(self.guilds))

    async def close(self):
        if self.session:
            await self.session.close()
        await super().close()

    async def on_command_completion(self, ctx):
        try:
            self.db.execute(
                "INSERT INTO command_stats(name,uses) VALUES(?,1) ON CONFLICT(name) DO UPDATE SET uses=uses+1",
                (ctx.command.qualified_name,),
            )
        except Exception:
            pass

    async def on_command_error(self, ctx, error):
        if hasattr(ctx.command, "on_error") and ctx.command.on_error:
            return
        error = getattr(error, "original", error)
        if isinstance(error, commands.CommandNotFound):
            return
        if isinstance(error, commands.MissingPermissions):
            perms = ", ".join(error.missing_permissions)
            msg = f"ليس لديك الصلاحيات المطلوبة: `{perms}`"
        elif isinstance(error, commands.BotMissingPermissions):
            perms = ", ".join(error.missing_permissions)
            msg = f"أحتاج هذه الصلاحيات لأنفذ الأمر: `{perms}`"
        elif isinstance(error, commands.MissingRequiredArgument):
            msg = f"ينقصك معطى: `{error.param.name}`\nاكتب `{ctx.clean_prefix}help {ctx.command.qualified_name}` للمساعدة."
        elif isinstance(error, (commands.BadArgument, commands.BadUnionArgument, commands.BadLiteralArgument)):
            msg = f"معطى غير صحيح: {error}"
        elif isinstance(error, commands.MemberNotFound):
            msg = "لم أجد هذا العضو."
        elif isinstance(error, commands.CommandOnCooldown):
            msg = f"تمهّل! جرّب بعد **{fmt_duration(error.retry_after)}**."
        elif isinstance(error, commands.NotOwner):
            msg = "هذا الأمر لمالك البوت فقط."
        elif isinstance(error, commands.NoPrivateMessage):
            msg = "هذا الأمر يعمل داخل السيرفرات فقط."
        elif isinstance(error, commands.CheckFailure):
            msg = "لا يمكنك استخدام هذا الأمر هنا."
        elif isinstance(error, discord.Forbidden):
            msg = "ليست لدي صلاحية لتنفيذ هذا الإجراء (تحقق من رتبتي وصلاحياتي)."
        else:
            log.error("خطأ في الأمر %s\n%s", ctx.command, "".join(traceback.format_exception(type(error), error, error.__traceback__)))
            msg = f"حدث خطأ غير متوقع: `{type(error).__name__}`"
        try:
            await ctx.send(embed=err_embed(msg), ephemeral=True)
        except discord.HTTPException:
            pass


# ═══════════════════════════════════════════════════════════════════════
#                          قسم الإدارة (Moderation)
# ═══════════════════════════════════════════════════════════════════════
@register
class Moderation(commands.Cog):
    """أوامر الإدارة والعقوبات"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.tempban_loop.start()

    def cog_unload(self):
        self.tempban_loop.cancel()

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    # ---------- مساعدات ----------
    def _mod_embed(self, action: str, target, mod, reason: str, case_id: int, color=ERR_COLOR, extra: str = ""):
        e = make_embed(f"{action} | قضية #{case_id}", color=color)
        e.add_field(name="العضو", value=f"{target.mention}\n`{target.id}`")
        e.add_field(name="المشرف", value=f"{mod.mention}")
        e.add_field(name="السبب", value=truncate(reason, 500), inline=False)
        if extra:
            e.add_field(name="تفاصيل", value=extra, inline=False)
        e.timestamp = now_utc()
        return e

    async def _finish(self, ctx, action, target, reason, color=ERR_COLOR, extra=""):
        case_id = add_case(self.bot.db, ctx.guild.id, target.id, ctx.author.id, action, reason)
        emb = self._mod_embed(action, target, ctx.author, reason, case_id, color, extra)
        await ctx.send(embed=emb)
        await send_log(self.bot, ctx.guild, "modlog", emb)
        return case_id

    # ---------- حظر وطرد ----------
    @hybrid_command(name="ban", aliases=["حظر", "بان"], description="حظر عضو من السيرفر")
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def ban(self, ctx, user: discord.User, *, reason: str = "لم يتم تحديد سبب"):
        member = ctx.guild.get_member(user.id)
        if member:
            problem = hierarchy_error(ctx, member)
            if problem:
                return await reply_err(ctx, problem)
        await try_dm(user, embed=err_embed(f"تم حظرك من **{ctx.guild.name}**\nالسبب: {reason}"))
        await ctx.guild.ban(user, reason=f"{ctx.author}: {reason}", delete_message_days=0)
        await self._finish(ctx, "🔨 حظر", user, reason)

    @hybrid_command(name="unban", aliases=["فك_حظر"], description="فك الحظر عن مستخدم عبر الآيدي")
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def unban(self, ctx, user_id: str, *, reason: str = "لم يتم تحديد سبب"):
        if not user_id.isdigit():
            return await reply_err(ctx, "أرسل آيدي المستخدم (أرقام فقط).")
        try:
            user = await self.bot.fetch_user(int(user_id))
            await ctx.guild.unban(user, reason=f"{ctx.author}: {reason}")
        except discord.NotFound:
            return await reply_err(ctx, "هذا المستخدم غير محظور.")
        self.bot.db.execute("DELETE FROM tempbans WHERE guild_id=? AND user_id=?", (ctx.guild.id, user.id))
        await self._finish(ctx, "♻️ فك حظر", user, reason, OK_COLOR)

    @hybrid_command(name="kick", aliases=["طرد", "كيك"], description="طرد عضو من السيرفر")
    @commands.has_permissions(kick_members=True)
    @commands.bot_has_permissions(kick_members=True)
    async def kick(self, ctx, member: discord.Member, *, reason: str = "لم يتم تحديد سبب"):
        problem = hierarchy_error(ctx, member)
        if problem:
            return await reply_err(ctx, problem)
        await try_dm(member, embed=err_embed(f"تم طردك من **{ctx.guild.name}**\nالسبب: {reason}"))
        await member.kick(reason=f"{ctx.author}: {reason}")
        await self._finish(ctx, "👢 طرد", member, reason, WARN_COLOR)

    @hybrid_command(name="softban", description="حظر ثم فك الحظر لمسح رسائل العضو")
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def softban(self, ctx, member: discord.Member, *, reason: str = "سوفت بان"):
        problem = hierarchy_error(ctx, member)
        if problem:
            return await reply_err(ctx, problem)
        await ctx.guild.ban(member, reason=f"softban by {ctx.author}: {reason}", delete_message_days=7)
        await ctx.guild.unban(member, reason="softban")
        await self._finish(ctx, "🧹 سوفت بان", member, reason, WARN_COLOR)

    @hybrid_command(name="tempban", aliases=["حظر_مؤقت"], description="حظر مؤقت لمدة (مثال: 1d أو 2h)")
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def tempban(self, ctx, member: discord.Member, duration: str, *, reason: str = "لم يتم تحديد سبب"):
        secs = parse_duration(duration)
        if not secs:
            return await reply_err(ctx, "مدة غير صحيحة. أمثلة: `30m` `2h` `7d`")
        problem = hierarchy_error(ctx, member)
        if problem:
            return await reply_err(ctx, problem)
        await try_dm(member, embed=err_embed(f"تم حظرك مؤقتاً من **{ctx.guild.name}** لمدة {fmt_duration(secs)}\nالسبب: {reason}"))
        await ctx.guild.ban(member, reason=f"tempban by {ctx.author}: {reason}")
        self.bot.db.execute(
            "INSERT INTO tempbans(guild_id,user_id,until) VALUES(?,?,?) ON CONFLICT(guild_id,user_id) DO UPDATE SET until=excluded.until",
            (ctx.guild.id, member.id, time.time() + secs),
        )
        await self._finish(ctx, "⏳ حظر مؤقت", member, reason, extra=f"المدة: {fmt_duration(secs)}")

    @hybrid_command(name="massban", description="حظر عدة آيديات دفعة واحدة (مفصولة بمسافة)")
    @commands.has_permissions(administrator=True)
    @commands.bot_has_permissions(ban_members=True)
    async def massban(self, ctx, *, ids: str):
        targets = [int(x) for x in re.findall(r"\d{15,21}", ids)][:50]
        if not targets:
            return await reply_err(ctx, "لم أجد أي آيدي صالح.")
        await ctx.defer()
        done = 0
        for uid in targets:
            try:
                await ctx.guild.ban(discord.Object(id=uid), reason=f"massban by {ctx.author}")
                done += 1
            except discord.HTTPException:
                continue
        await reply_ok(ctx, f"تم حظر **{done}/{len(targets)}** مستخدم.")

    @hybrid_command(name="banlist", description="عرض قائمة المحظورين")
    @commands.has_permissions(ban_members=True)
    async def banlist(self, ctx):
        bans = [b async for b in ctx.guild.bans(limit=200)]
        lines = [f"`{i}.` **{b.user}** (`{b.user.id}`) — {truncate(b.reason or 'بدون سبب', 40)}" for i, b in enumerate(bans, 1)]
        await paginate(ctx, build_pages(f"🔨 المحظورون ({len(bans)})", lines))

    # ---------- الكتم ----------
    @hybrid_command(name="mute", aliases=["timeout", "كتم", "ميوت"], description="كتم عضو (Timeout) لمدة معينة")
    @commands.has_permissions(moderate_members=True)
    @commands.bot_has_permissions(moderate_members=True)
    async def mute(self, ctx, member: discord.Member, duration: str = "10m", *, reason: str = "لم يتم تحديد سبب"):
        secs = parse_duration(duration)
        if not secs:
            return await reply_err(ctx, "مدة غير صحيحة. أمثلة: `10m` `2h` `1d`")
        secs = min(secs, 28 * 86400)
        problem = hierarchy_error(ctx, member)
        if problem:
            return await reply_err(ctx, problem)
        await member.timeout(datetime.timedelta(seconds=secs), reason=f"{ctx.author}: {reason}")
        await try_dm(member, embed=warn_embed(f"تم كتمك في **{ctx.guild.name}** لمدة {fmt_duration(secs)}\nالسبب: {reason}"))
        await self._finish(ctx, "🔇 كتم", member, reason, WARN_COLOR, f"المدة: {fmt_duration(secs)}")

    @hybrid_command(name="unmute", aliases=["untimeout", "فك_كتم"], description="فك الكتم عن عضو")
    @commands.has_permissions(moderate_members=True)
    @commands.bot_has_permissions(moderate_members=True)
    async def unmute(self, ctx, member: discord.Member, *, reason: str = "لم يتم تحديد سبب"):
        if not member.is_timed_out():
            return await reply_err(ctx, "هذا العضو غير مكتوم.")
        await member.timeout(None, reason=f"{ctx.author}: {reason}")
        await self._finish(ctx, "🔊 فك كتم", member, reason, OK_COLOR)

    # ---------- التحذيرات ----------
    @hybrid_command(name="warn", aliases=["تحذير", "انذار"], description="تحذير عضو")
    @commands.has_permissions(manage_messages=True)
    async def warn(self, ctx, member: discord.Member, *, reason: str = "لم يتم تحديد سبب"):
        problem = hierarchy_error(ctx, member)
        if problem:
            return await reply_err(ctx, problem)
        self.bot.db.execute(
            "INSERT INTO warnings(guild_id,user_id,mod_id,reason,created) VALUES(?,?,?,?,?)",
            (ctx.guild.id, member.id, ctx.author.id, reason, time.time()),
        )
        count = self.bot.db.one("SELECT COUNT(*) c FROM warnings WHERE guild_id=? AND user_id=?", (ctx.guild.id, member.id))["c"]
        await try_dm(member, embed=warn_embed(f"تم تحذيرك في **{ctx.guild.name}**\nالسبب: {reason}\nإجمالي تحذيراتك: {count}"))
        await self._finish(ctx, "⚠️ تحذير", member, reason, WARN_COLOR, f"إجمالي التحذيرات: **{count}**")
        # عقوبات تلقائية
        try:
            if count == 3 and ctx.guild.me.guild_permissions.moderate_members:
                await member.timeout(datetime.timedelta(hours=1), reason="3 تحذيرات")
                await ctx.send(embed=warn_embed(f"{member.mention} وصل 3 تحذيرات → كتم ساعة."))
            elif count == 5 and ctx.guild.me.guild_permissions.kick_members:
                await member.kick(reason="5 تحذيرات")
                await ctx.send(embed=warn_embed(f"{member} وصل 5 تحذيرات → تم طرده."))
            elif count >= 7 and ctx.guild.me.guild_permissions.ban_members:
                await member.ban(reason="7 تحذيرات")
                await ctx.send(embed=warn_embed(f"{member} وصل 7 تحذيرات → تم حظره."))
        except discord.HTTPException:
            pass

    @hybrid_command(name="warnings", aliases=["تحذيرات", "warns"], description="عرض تحذيرات عضو")
    @commands.has_permissions(manage_messages=True)
    async def warnings(self, ctx, member: Optional[discord.Member] = None):
        member = member or ctx.author
        rows = self.bot.db.all("SELECT * FROM warnings WHERE guild_id=? AND user_id=? ORDER BY id DESC", (ctx.guild.id, member.id))
        lines = [f"**#{r['id']}** • {ts_fmt(r['created'], 'd')} • <@{r['mod_id']}>\n└ {truncate(r['reason'], 100)}" for r in rows]
        if not lines:
            return await ctx.send(embed=ok_embed(f"{member.display_name} ليس لديه أي تحذيرات."))
        await paginate(ctx, build_pages(f"⚠️ تحذيرات {member.display_name} ({len(rows)})", lines, 6, WARN_COLOR))

    @hybrid_command(name="delwarn", aliases=["حذف_تحذير"], description="حذف تحذير برقمه")
    @commands.has_permissions(manage_messages=True)
    async def delwarn(self, ctx, warn_id: int):
        cur = self.bot.db.execute("DELETE FROM warnings WHERE id=? AND guild_id=?", (warn_id, ctx.guild.id))
        if cur.rowcount:
            await reply_ok(ctx, f"تم حذف التحذير #{warn_id}.")
        else:
            await reply_err(ctx, "لم أجد تحذيراً بهذا الرقم.")

    @hybrid_command(name="clearwarns", aliases=["مسح_تحذيرات"], description="مسح كل تحذيرات عضو")
    @commands.has_permissions(administrator=True)
    async def clearwarns(self, ctx, member: discord.Member):
        cur = self.bot.db.execute("DELETE FROM warnings WHERE guild_id=? AND user_id=?", (ctx.guild.id, member.id))
        await reply_ok(ctx, f"تم مسح **{cur.rowcount}** تحذير من {member.mention}.")

    # ---------- الملاحظات والقضايا ----------
    @hybrid_command(name="note", description="إضافة ملاحظة خاصة عن عضو")
    @commands.has_permissions(manage_messages=True)
    async def note(self, ctx, member: discord.Member, *, text: str):
        self.bot.db.execute(
            "INSERT INTO notes(guild_id,user_id,mod_id,note,created) VALUES(?,?,?,?,?)",
            (ctx.guild.id, member.id, ctx.author.id, text, time.time()),
        )
        await reply_ok(ctx, f"تمت إضافة الملاحظة عن {member.mention}.", ephemeral=True)

    @hybrid_command(name="notes", description="عرض ملاحظات عضو")
    @commands.has_permissions(manage_messages=True)
    async def notes(self, ctx, member: discord.Member):
        rows = self.bot.db.all("SELECT * FROM notes WHERE guild_id=? AND user_id=? ORDER BY id DESC", (ctx.guild.id, member.id))
        lines = [f"**#{r['id']}** • {ts_fmt(r['created'], 'd')} • <@{r['mod_id']}>\n└ {truncate(r['note'], 120)}" for r in rows]
        if not lines:
            return await ctx.send(embed=info_embed("لا توجد ملاحظات."))
        await paginate(ctx, build_pages(f"📝 ملاحظات {member.display_name}", lines, 6))

    @hybrid_command(name="cases", aliases=["سجل", "history"], description="سجل العقوبات لعضو")
    @commands.has_permissions(manage_messages=True)
    async def cases(self, ctx, user: discord.User):
        rows = self.bot.db.all("SELECT * FROM cases WHERE guild_id=? AND user_id=? ORDER BY id DESC", (ctx.guild.id, user.id))
        lines = [f"**#{r['id']}** {r['action']} • {ts_fmt(r['created'], 'd')}\n└ {truncate(r['reason'], 90)}" for r in rows]
        if not lines:
            return await ctx.send(embed=ok_embed("سجل نظيف 👌"))
        await paginate(ctx, build_pages(f"📚 سجل {user}", lines, 6))

    # ---------- تنظيف الرسائل ----------
    @hybrid_command(name="purge", aliases=["clear", "مسح", "حذف"], description="حذف عدد من الرسائل (اختياري: من عضو معين)")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True)
    async def purge(self, ctx, amount: commands.Range[int, 1, 500], member: Optional[discord.Member] = None):
        await ctx.defer(ephemeral=True)
        check = (lambda m: m.author.id == member.id) if member else (lambda m: True)
        if ctx.interaction is None:
            try:
                await ctx.message.delete()
            except discord.HTTPException:
                pass
        deleted = await ctx.channel.purge(limit=amount, check=check, bulk=True)
        msg = await ctx.send(embed=ok_embed(f"تم حذف **{len(deleted)}** رسالة."), delete_after=5)
        await send_log(self.bot, ctx.guild, "modlog", info_embed(f"{ctx.author.mention} حذف **{len(deleted)}** رسالة في {ctx.channel.mention}", "🧹 تنظيف"))

    @hybrid_command(name="cleanbots", description="حذف رسائل البوتات من آخر 100 رسالة")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True)
    async def cleanbots(self, ctx):
        await ctx.defer(ephemeral=True)
        deleted = await ctx.channel.purge(limit=100, check=lambda m: m.author.bot)
        await ctx.send(embed=ok_embed(f"تم حذف **{len(deleted)}** رسالة بوت."), delete_after=5)

    @hybrid_command(name="nuke", aliases=["تنظيف_كامل"], description="إعادة إنشاء الروم (مسح كل الرسائل)")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def nuke(self, ctx):
        if not await confirm(ctx, "سيتم حذف الروم وإعادة إنشائه بنفس الإعدادات. متأكد؟"):
            return
        ch = ctx.channel
        new = await ch.clone(reason=f"nuke by {ctx.author}")
        await new.edit(position=ch.position)
        await ch.delete(reason="nuke")
        await new.send(embed=ok_embed(f"تمت إعادة إنشاء الروم بواسطة {ctx.author.mention} 💣"))

    # ---------- تحكم بالرومات ----------
    @hybrid_command(name="slowmode", aliases=["سلو", "بطيء"], description="ضبط الوضع البطيء بالثواني (0 للإلغاء)")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def slowmode(self, ctx, seconds: commands.Range[int, 0, 21600] = 0, channel: Optional[discord.TextChannel] = None):
        channel = channel or ctx.channel
        await channel.edit(slowmode_delay=seconds)
        await reply_ok(ctx, f"الوضع البطيء في {channel.mention}: **{seconds}** ثانية." if seconds else f"تم إلغاء الوضع البطيء في {channel.mention}.")

    @hybrid_command(name="lock", aliases=["قفل"], description="قفل الروم عن الأعضاء")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def lock(self, ctx, channel: Optional[discord.TextChannel] = None):
        channel = channel or ctx.channel
        ow = channel.overwrites_for(ctx.guild.default_role)
        ow.send_messages = False
        await channel.set_permissions(ctx.guild.default_role, overwrite=ow, reason=f"lock by {ctx.author}")
        await reply_ok(ctx, f"🔒 تم قفل {channel.mention}.")

    @hybrid_command(name="unlock", aliases=["فتح"], description="فتح الروم للأعضاء")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def unlock(self, ctx, channel: Optional[discord.TextChannel] = None):
        channel = channel or ctx.channel
        ow = channel.overwrites_for(ctx.guild.default_role)
        ow.send_messages = None
        await channel.set_permissions(ctx.guild.default_role, overwrite=ow, reason=f"unlock by {ctx.author}")
        await reply_ok(ctx, f"🔓 تم فتح {channel.mention}.")

    @hybrid_command(name="lockdown", description="قفل جميع رومات السيرفر الكتابية")
    @commands.has_permissions(administrator=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def lockdown(self, ctx):
        if not await confirm(ctx, "سيتم قفل جميع الرومات الكتابية. متأكد؟"):
            return
        await ctx.defer()
        n = 0
        for ch in ctx.guild.text_channels:
            try:
                ow = ch.overwrites_for(ctx.guild.default_role)
                ow.send_messages = False
                await ch.set_permissions(ctx.guild.default_role, overwrite=ow, reason="lockdown")
                n += 1
            except discord.HTTPException:
                pass
        await reply_ok(ctx, f"🔒 تم قفل **{n}** روم. استخدم `unlockdown` للفتح.")

    @hybrid_command(name="unlockdown", description="فتح جميع رومات السيرفر")
    @commands.has_permissions(administrator=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def unlockdown(self, ctx):
        await ctx.defer()
        n = 0
        for ch in ctx.guild.text_channels:
            try:
                ow = ch.overwrites_for(ctx.guild.default_role)
                if ow.send_messages is False:
                    ow.send_messages = None
                    await ch.set_permissions(ctx.guild.default_role, overwrite=ow, reason="unlockdown")
                    n += 1
            except discord.HTTPException:
                pass
        await reply_ok(ctx, f"🔓 تم فتح **{n}** روم.")

    @hybrid_command(name="hide", aliases=["اخفاء"], description="إخفاء الروم عن الأعضاء")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def hide(self, ctx, channel: Optional[discord.TextChannel] = None):
        channel = channel or ctx.channel
        ow = channel.overwrites_for(ctx.guild.default_role)
        ow.view_channel = False
        await channel.set_permissions(ctx.guild.default_role, overwrite=ow)
        await reply_ok(ctx, f"🙈 تم إخفاء {channel.mention}.")

    @hybrid_command(name="unhide", aliases=["اظهار"], description="إظهار الروم للأعضاء")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def unhide(self, ctx, channel: Optional[discord.TextChannel] = None):
        channel = channel or ctx.channel
        ow = channel.overwrites_for(ctx.guild.default_role)
        ow.view_channel = None
        await channel.set_permissions(ctx.guild.default_role, overwrite=ow)
        await reply_ok(ctx, f"👀 تم إظهار {channel.mention}.")

    # ---------- الأسماء والرتب ----------
    @hybrid_command(name="nick", aliases=["لقب"], description="تغيير لقب عضو (اتركه فارغاً للإزالة)")
    @commands.has_permissions(manage_nicknames=True)
    @commands.bot_has_permissions(manage_nicknames=True)
    async def nick(self, ctx, member: discord.Member, *, nickname: Optional[str] = None):
        problem = hierarchy_error(ctx, member)
        if problem and member.id != ctx.author.id:
            return await reply_err(ctx, problem)
        await member.edit(nick=nickname[:32] if nickname else None)
        await reply_ok(ctx, f"تم تغيير لقب {member.mention}.")

    @hybrid_command(name="addrole", aliases=["اعطاء_رتبة"], description="إعطاء رتبة لعضو")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def addrole(self, ctx, member: discord.Member, role: discord.Role):
        if role >= ctx.guild.me.top_role or (ctx.author.id != ctx.guild.owner_id and role >= ctx.author.top_role):
            return await reply_err(ctx, "لا يمكنني/يمكنك التحكم بهذه الرتبة (أعلى أو تساوي رتبتك).")
        await member.add_roles(role, reason=f"by {ctx.author}")
        await reply_ok(ctx, f"تمت إضافة {role.mention} إلى {member.mention}.")

    @hybrid_command(name="removerole", aliases=["سحب_رتبة"], description="سحب رتبة من عضو")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def removerole(self, ctx, member: discord.Member, role: discord.Role):
        if role >= ctx.guild.me.top_role or (ctx.author.id != ctx.guild.owner_id and role >= ctx.author.top_role):
            return await reply_err(ctx, "لا يمكنني/يمكنك التحكم بهذه الرتبة (أعلى أو تساوي رتبتك).")
        await member.remove_roles(role, reason=f"by {ctx.author}")
        await reply_ok(ctx, f"تمت إزالة {role.mention} من {member.mention}.")

    @hybrid_command(name="roleall", description="إعطاء رتبة لجميع الأعضاء")
    @commands.has_permissions(administrator=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def roleall(self, ctx, role: discord.Role):
        if role >= ctx.guild.me.top_role:
            return await reply_err(ctx, "هذه الرتبة أعلى من رتبتي.")
        if not await confirm(ctx, f"سيتم إعطاء {role.mention} لكل الأعضاء. متأكد؟"):
            return
        await ctx.defer()
        n = 0
        for m in ctx.guild.members:
            if role not in m.roles and not m.bot:
                try:
                    await m.add_roles(role)
                    n += 1
                    await asyncio.sleep(0.4)
                except discord.HTTPException:
                    pass
        await reply_ok(ctx, f"تم إعطاء الرتبة لـ **{n}** عضو.")

    @hybrid_command(name="createrole", description="إنشاء رتبة جديدة")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def createrole(self, ctx, name: str, color: Optional[str] = None):
        col = discord.Color.default()
        if color:
            try:
                col = discord.Color(int(color.lstrip("#"), 16))
            except ValueError:
                pass
        role = await ctx.guild.create_role(name=name, color=col, reason=f"by {ctx.author}")
        await reply_ok(ctx, f"تم إنشاء الرتبة {role.mention}")

    @hybrid_command(name="deleterole", description="حذف رتبة")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def deleterole(self, ctx, role: discord.Role):
        if role >= ctx.guild.me.top_role:
            return await reply_err(ctx, "هذه الرتبة أعلى من رتبتي.")
        name = role.name
        await role.delete(reason=f"by {ctx.author}")
        await reply_ok(ctx, f"تم حذف الرتبة **{name}**.")

    # ---------- الصوت ----------
    @hybrid_command(name="vckick", aliases=["طرد_صوت"], description="طرد عضو من الروم الصوتي")
    @commands.has_permissions(move_members=True)
    @commands.bot_has_permissions(move_members=True)
    async def vckick(self, ctx, member: discord.Member):
        if not member.voice:
            return await reply_err(ctx, "العضو ليس في روم صوتي.")
        await member.move_to(None)
        await reply_ok(ctx, f"تم طرد {member.mention} من الصوت.")

    @hybrid_command(name="vcmute", description="كتم عضو في الصوت")
    @commands.has_permissions(mute_members=True)
    @commands.bot_has_permissions(mute_members=True)
    async def vcmute(self, ctx, member: discord.Member):
        await member.edit(mute=True)
        await reply_ok(ctx, f"تم كتم {member.mention} صوتياً.")

    @hybrid_command(name="vcunmute", description="فك كتم عضو في الصوت")
    @commands.has_permissions(mute_members=True)
    @commands.bot_has_permissions(mute_members=True)
    async def vcunmute(self, ctx, member: discord.Member):
        await member.edit(mute=False)
        await reply_ok(ctx, f"تم فك كتم {member.mention} صوتياً.")

    @hybrid_command(name="vcmove", description="نقل عضو إلى روم صوتي آخر")
    @commands.has_permissions(move_members=True)
    @commands.bot_has_permissions(move_members=True)
    async def vcmove(self, ctx, member: discord.Member, channel: discord.VoiceChannel):
        if not member.voice:
            return await reply_err(ctx, "العضو ليس في روم صوتي.")
        await member.move_to(channel)
        await reply_ok(ctx, f"تم نقل {member.mention} إلى {channel.mention}.")

    @hybrid_command(name="vcmoveall", description="نقل كل من في روم صوتي إلى روم آخر")
    @commands.has_permissions(move_members=True)
    @commands.bot_has_permissions(move_members=True)
    async def vcmoveall(self, ctx, source: discord.VoiceChannel, target: discord.VoiceChannel):
        n = 0
        for m in list(source.members):
            try:
                await m.move_to(target)
                n += 1
            except discord.HTTPException:
                pass
        await reply_ok(ctx, f"تم نقل **{n}** عضو إلى {target.mention}.")

    # ---------- إعدادات ----------
    @hybrid_command(name="setmodlog", description="تحديد روم سجل الإدارة")
    @commands.has_permissions(manage_guild=True)
    async def setmodlog(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "modlog", channel.id)
        await reply_ok(ctx, f"تم تعيين سجل الإدارة: {channel.mention}")

    # ---------- حلقة فك الحظر المؤقت ----------
    @tasks.loop(seconds=30)
    async def tempban_loop(self):
        rows = self.bot.db.all("SELECT * FROM tempbans WHERE until<=?", (time.time(),))
        for r in rows:
            guild = self.bot.get_guild(r["guild_id"])
            if guild:
                try:
                    await guild.unban(discord.Object(id=r["user_id"]), reason="انتهاء الحظر المؤقت")
                    add_case(self.bot.db, guild.id, r["user_id"], self.bot.user.id, "♻️ انتهاء حظر مؤقت", "تلقائي")
                except discord.HTTPException:
                    pass
            self.bot.db.execute("DELETE FROM tempbans WHERE guild_id=? AND user_id=?", (r["guild_id"], r["user_id"]))

    @tempban_loop.before_loop
    async def _before_tb(self):
        await self.bot.wait_until_ready()


# ═══════════════════════════════════════════════════════════════════════
#                  قسم الحماية (AutoMod / AntiRaid / AntiNuke)
# ═══════════════════════════════════════════════════════════════════════
AUTOMOD_FEATURES = {
    "spam": "منع السبام (رسائل متتالية)",
    "links": "منع الروابط",
    "invites": "منع روابط الدعوات",
    "badwords": "منع الكلمات المسيئة",
    "caps": "منع الكابتل الزائد",
    "mentions": "منع المنشن الجماعي",
    "emojis": "منع إيموجي السبام",
    "duplicates": "منع تكرار نفس الرسالة",
    "zalgo": "منع الزخرفة المشوهة",
}
AutomodFeature = Literal["spam", "links", "invites", "badwords", "caps", "mentions", "emojis", "duplicates", "zalgo"]

URL_RE = re.compile(r"(https?://|www\.)\S+", re.I)
INVITE_RE = re.compile(r"(discord\.gg|discord(?:app)?\.com/invite|dsc\.gg)/[\w-]+", re.I)
EMOJI_RE = re.compile(r"<a?:\w+:\d+>|[\U0001F300-\U0001FAFF\u2600-\u27BF]")
ZALGO_RE = re.compile(r"[\u0300-\u036f\u0483-\u0489\u0610-\u061a\u064b-\u065f]{4,}")


@register
class AutoMod(commands.Cog):
    """الحماية التلقائية من السبام والروابط والكلمات المسيئة"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.msg_times: Dict[tuple, collections.deque] = collections.defaultdict(lambda: collections.deque(maxlen=12))
        self.last_msg: Dict[tuple, tuple] = {}

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    def cfg(self, gid: int) -> dict:
        return self.bot.db.get(gid, "automod", {}) or {}

    # ---------- الأوامر ----------
    @commands.hybrid_group(name="automod", aliases=["حماية"], description="إعدادات الحماية التلقائية", invoke_without_command=True)
    @commands.has_permissions(manage_guild=True)
    async def automod(self, ctx):
        await self.status(ctx)

    @automod.command(name="status", description="عرض حالة ميزات الحماية")
    @commands.has_permissions(manage_guild=True)
    async def status(self, ctx):
        cfg = self.cfg(ctx.guild.id)
        lines = [f"{'🟢' if cfg.get(k) else '🔴'} **{k}** — {v}" for k, v in AUTOMOD_FEATURES.items()]
        e = make_embed("🛡️ حالة الحماية التلقائية", "\n".join(lines))
        e.set_footer(text=f"تفعيل: {ctx.clean_prefix}automod enable <الميزة> | تعطيل: disable")
        await ctx.send(embed=e)

    @automod.command(name="enable", description="تفعيل ميزة حماية")
    @commands.has_permissions(manage_guild=True)
    async def enable(self, ctx, feature: AutomodFeature):
        cfg = self.cfg(ctx.guild.id)
        cfg[feature] = True
        self.bot.db.set(ctx.guild.id, "automod", cfg)
        await reply_ok(ctx, f"تم تفعيل **{feature}**: {AUTOMOD_FEATURES[feature]}")

    @automod.command(name="disable", description="تعطيل ميزة حماية")
    @commands.has_permissions(manage_guild=True)
    async def disable(self, ctx, feature: AutomodFeature):
        cfg = self.cfg(ctx.guild.id)
        cfg[feature] = False
        self.bot.db.set(ctx.guild.id, "automod", cfg)
        await reply_ok(ctx, f"تم تعطيل **{feature}**.")

    @automod.command(name="all", description="تفعيل أو تعطيل كل الميزات")
    @commands.has_permissions(manage_guild=True)
    async def all_(self, ctx, state: Literal["on", "off"]):
        self.bot.db.set(ctx.guild.id, "automod", {k: state == "on" for k in AUTOMOD_FEATURES})
        await reply_ok(ctx, "تم تفعيل كل ميزات الحماية." if state == "on" else "تم تعطيل كل ميزات الحماية.")

    @automod.command(name="ignore", description="تجاهل/إلغاء تجاهل روم من الحماية")
    @commands.has_permissions(manage_guild=True)
    async def ignore(self, ctx, channel: discord.TextChannel):
        ign = self.bot.db.get(ctx.guild.id, "automod_ignore", [])
        if channel.id in ign:
            ign.remove(channel.id)
            txt = f"تمت إعادة الحماية في {channel.mention}."
        else:
            ign.append(channel.id)
            txt = f"تم تجاهل {channel.mention} من الحماية."
        self.bot.db.set(ctx.guild.id, "automod_ignore", ign)
        await reply_ok(ctx, txt)

    @automod.command(name="badword", description="إدارة الكلمات الممنوعة: add / remove / list")
    @commands.has_permissions(manage_guild=True)
    async def badword(self, ctx, action: Literal["add", "remove", "list"], *, word: Optional[str] = None):
        words = self.bot.db.get(ctx.guild.id, "badwords", [])
        if action == "list":
            return await ctx.send(embed=info_embed("\n".join(f"• ||{w}||" for w in words) or "لا توجد كلمات.", "🚫 الكلمات الممنوعة"), ephemeral=True)
        if not word:
            return await reply_err(ctx, "حدد الكلمة.")
        word = word.lower().strip()
        if action == "add" and word not in words:
            words.append(word)
        elif action == "remove" and word in words:
            words.remove(word)
        self.bot.db.set(ctx.guild.id, "badwords", words)
        await reply_ok(ctx, "تم التحديث.", ephemeral=True)

    @automod.command(name="punish", description="تحديد عقوبة المخالفين: delete / warn / mute")
    @commands.has_permissions(manage_guild=True)
    async def punish(self, ctx, mode: Literal["delete", "warn", "mute"]):
        self.bot.db.set(ctx.guild.id, "automod_punish", mode)
        await reply_ok(ctx, f"عقوبة المخالفة الآن: **{mode}**")

    # ---------- المعالجة ----------
    def _exempt(self, m: discord.Message) -> bool:
        if not isinstance(m.author, discord.Member):
            return True
        p = m.author.guild_permissions
        return p.administrator or p.manage_messages or p.manage_guild

    @commands.Cog.listener()
    async def on_message(self, m: discord.Message):
        if m.author.bot or m.guild is None or self._exempt(m):
            return
        cfg = self.cfg(m.guild.id)
        if not any(cfg.values()):
            return
        if m.channel.id in self.bot.db.get(m.guild.id, "automod_ignore", []):
            return
        content = m.content or ""
        reason = None
        key = (m.guild.id, m.author.id)

        if cfg.get("invites") and INVITE_RE.search(content):
            reason = "إرسال روابط دعوات"
        elif cfg.get("links") and URL_RE.search(content):
            reason = "إرسال روابط"
        elif cfg.get("badwords"):
            low = content.lower()
            for w in self.bot.db.get(m.guild.id, "badwords", []):
                if w and w in low:
                    reason = "استخدام كلمات ممنوعة"
                    break
        if not reason and cfg.get("caps") and len(content) >= 12:
            letters = [c for c in content if c.isalpha()]
            if letters and sum(c.isupper() for c in letters) / len(letters) > 0.7:
                reason = "كتابة بحروف كبيرة بكثرة"
        if not reason and cfg.get("mentions") and (len(m.mentions) + len(m.role_mentions) >= 5 or m.mention_everyone):
            reason = "منشن جماعي"
        if not reason and cfg.get("emojis") and len(EMOJI_RE.findall(content)) >= 10:
            reason = "إيموجي سبام"
        if not reason and cfg.get("zalgo") and ZALGO_RE.search(content):
            reason = "زخرفة مشوهة"
        if not reason and cfg.get("duplicates") and content:
            last = self.last_msg.get(key)
            self.last_msg[key] = (content, time.time(), (last[2] + 1) if last and last[0] == content and time.time() - last[1] < 30 else 1)
            if self.last_msg[key][2] >= 3:
                reason = "تكرار نفس الرسالة"
        if not reason and cfg.get("spam"):
            dq = self.msg_times[key]
            dq.append(time.time())
            if len(dq) >= 6 and dq[-1] - dq[-6] < 5:
                reason = "سبام (رسائل سريعة)"
                dq.clear()
        if reason:
            await self._punish(m, reason)

    async def _punish(self, m: discord.Message, reason: str):
        mode = self.bot.db.get(m.guild.id, "automod_punish", "delete")
        try:
            await m.delete()
        except discord.HTTPException:
            pass
        text = f"{m.author.mention} ⚠️ مخالفة: **{reason}**"
        if mode == "warn":
            self.bot.db.execute(
                "INSERT INTO warnings(guild_id,user_id,mod_id,reason,created) VALUES(?,?,?,?,?)",
                (m.guild.id, m.author.id, self.bot.user.id, f"[AutoMod] {reason}", time.time()),
            )
            text += " (تم تسجيل تحذير)"
        elif mode == "mute":
            try:
                await m.author.timeout(datetime.timedelta(minutes=5), reason=f"AutoMod: {reason}")
                text += " (كتم 5 دقائق)"
            except discord.HTTPException:
                pass
        try:
            await m.channel.send(embed=warn_embed(text), delete_after=6)
        except discord.HTTPException:
            pass
        add_case(self.bot.db, m.guild.id, m.author.id, self.bot.user.id, "🤖 AutoMod", reason)
        e = make_embed("🤖 AutoMod", color=WARN_COLOR)
        e.add_field(name="العضو", value=f"{m.author.mention} (`{m.author.id}`)")
        e.add_field(name="الروم", value=m.channel.mention)
        e.add_field(name="السبب", value=reason, inline=False)
        if m.content:
            e.add_field(name="الرسالة", value=truncate(m.content, 500), inline=False)
        await send_log(self.bot, m.guild, "modlog", e)


@register
class AntiRaid(commands.Cog):
    """حماية من الرايدات والحسابات الجديدة"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.joins: Dict[int, collections.deque] = collections.defaultdict(lambda: collections.deque(maxlen=50))

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    @commands.hybrid_group(name="antiraid", aliases=["رايد"], description="إعدادات مكافحة الرايد", invoke_without_command=True)
    @commands.has_permissions(administrator=True)
    async def antiraid(self, ctx):
        cfg = self.bot.db.get(ctx.guild.id, "antiraid", {})
        e = make_embed("🚨 مكافحة الرايد")
        e.add_field(name="الحالة", value="🟢 مفعل" if cfg.get("enabled") else "🔴 معطل")
        e.add_field(name="الحد", value=f"{cfg.get('limit', 6)} عضو / {cfg.get('window', 10)} ثانية")
        e.add_field(name="الإجراء", value=cfg.get("action", "kick"))
        e.add_field(name="أقل عمر حساب", value=f"{cfg.get('min_age', 0)} يوم")
        await ctx.send(embed=e)

    @antiraid.command(name="toggle", description="تفعيل/تعطيل مكافحة الرايد")
    @commands.has_permissions(administrator=True)
    async def toggle(self, ctx, state: Literal["on", "off"]):
        cfg = self.bot.db.get(ctx.guild.id, "antiraid", {})
        cfg["enabled"] = state == "on"
        self.bot.db.set(ctx.guild.id, "antiraid", cfg)
        await reply_ok(ctx, f"مكافحة الرايد: **{'مفعلة' if state == 'on' else 'معطلة'}**")

    @antiraid.command(name="config", description="ضبط الحد والمدة والإجراء")
    @commands.has_permissions(administrator=True)
    async def config(self, ctx, limit: commands.Range[int, 2, 50] = 6, window: commands.Range[int, 3, 120] = 10, action: Literal["kick", "ban"] = "kick"):
        cfg = self.bot.db.get(ctx.guild.id, "antiraid", {})
        cfg.update({"limit": limit, "window": window, "action": action})
        self.bot.db.set(ctx.guild.id, "antiraid", cfg)
        await reply_ok(ctx, f"الحد: {limit} عضو خلال {window} ثانية → {action}")

    @antiraid.command(name="minage", description="أقل عمر للحساب بالأيام (0 للإلغاء)")
    @commands.has_permissions(administrator=True)
    async def minage(self, ctx, days: commands.Range[int, 0, 365]):
        cfg = self.bot.db.get(ctx.guild.id, "antiraid", {})
        cfg["min_age"] = days
        self.bot.db.set(ctx.guild.id, "antiraid", cfg)
        await reply_ok(ctx, f"أي حساب أصغر من **{days}** يوم سيتم طرده عند الدخول." if days else "تم إلغاء شرط عمر الحساب.")

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        cfg = self.bot.db.get(member.guild.id, "antiraid", {})
        if not cfg.get("enabled") and not cfg.get("min_age"):
            return
        age_days = (now_utc() - member.created_at).days
        if cfg.get("min_age") and age_days < cfg["min_age"] and not member.bot:
            await try_dm(member, embed=err_embed(f"حسابك جديد جداً للانضمام إلى **{member.guild.name}**."))
            try:
                await member.kick(reason=f"AntiRaid: حساب عمره {age_days} يوم")
            except discord.HTTPException:
                pass
            return
        if not cfg.get("enabled"):
            return
        dq = self.joins[member.guild.id]
        dq.append((time.time(), member.id))
        window = cfg.get("window", 10)
        recent = [uid for t, uid in dq if time.time() - t <= window]
        if len(recent) >= cfg.get("limit", 6):
            action = cfg.get("action", "kick")
            for uid in set(recent):
                target = member.guild.get_member(uid)
                if target is None:
                    continue
                try:
                    if action == "ban":
                        await target.ban(reason="AntiRaid", delete_message_days=0)
                    else:
                        await target.kick(reason="AntiRaid")
                except discord.HTTPException:
                    pass
            dq.clear()
            e = make_embed("🚨 تم اكتشاف رايد!", f"تم تنفيذ **{action}** على {len(set(recent))} عضو دخلوا بسرعة.", ERR_COLOR)
            await send_log(self.bot, member.guild, "modlog", e)


@register
class AntiNuke(commands.Cog):
    """حماية السيرفر من حذف الرومات والرتب الجماعي"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.actions: Dict[tuple, collections.deque] = collections.defaultdict(lambda: collections.deque(maxlen=20))

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    @commands.hybrid_group(name="antinuke", description="إعدادات مكافحة التخريب", invoke_without_command=True)
    @commands.has_permissions(administrator=True)
    async def antinuke(self, ctx):
        cfg = self.bot.db.get(ctx.guild.id, "antinuke", {})
        wl = cfg.get("whitelist", [])
        e = make_embed("☢️ مكافحة التخريب (Anti-Nuke)")
        e.add_field(name="الحالة", value="🟢 مفعل" if cfg.get("enabled") else "🔴 معطل")
        e.add_field(name="الحد", value=f"{cfg.get('limit', 3)} عملية / 30 ثانية")
        e.add_field(name="القائمة البيضاء", value=", ".join(f"<@{i}>" for i in wl) or "فارغة", inline=False)
        await ctx.send(embed=e)

    @antinuke.command(name="toggle", description="تفعيل/تعطيل")
    @commands.has_permissions(administrator=True)
    async def toggle(self, ctx, state: Literal["on", "off"]):
        if ctx.author.id != ctx.guild.owner_id:
            return await reply_err(ctx, "هذا الأمر لمالك السيرفر فقط.")
        cfg = self.bot.db.get(ctx.guild.id, "antinuke", {})
        cfg["enabled"] = state == "on"
        self.bot.db.set(ctx.guild.id, "antinuke", cfg)
        await reply_ok(ctx, f"مكافحة التخريب: **{'مفعلة' if state == 'on' else 'معطلة'}**")

    @antinuke.command(name="whitelist", description="إضافة/إزالة عضو من القائمة البيضاء")
    @commands.has_permissions(administrator=True)
    async def whitelist(self, ctx, member: discord.Member):
        if ctx.author.id != ctx.guild.owner_id:
            return await reply_err(ctx, "هذا الأمر لمالك السيرفر فقط.")
        cfg = self.bot.db.get(ctx.guild.id, "antinuke", {})
        wl = cfg.setdefault("whitelist", [])
        if member.id in wl:
            wl.remove(member.id)
            txt = f"تمت إزالة {member.mention} من القائمة البيضاء."
        else:
            wl.append(member.id)
            txt = f"تمت إضافة {member.mention} إلى القائمة البيضاء."
        self.bot.db.set(ctx.guild.id, "antinuke", cfg)
        await reply_ok(ctx, txt)

    @antinuke.command(name="limit", description="عدد العمليات المسموحة خلال 30 ثانية")
    @commands.has_permissions(administrator=True)
    async def limit(self, ctx, amount: commands.Range[int, 1, 20]):
        cfg = self.bot.db.get(ctx.guild.id, "antinuke", {})
        cfg["limit"] = amount
        self.bot.db.set(ctx.guild.id, "antinuke", cfg)
        await reply_ok(ctx, f"الحد الآن: **{amount}**")

    async def _handle(self, guild: discord.Guild, action: discord.AuditLogAction, label: str):
        cfg = self.bot.db.get(guild.id, "antinuke", {})
        if not cfg.get("enabled") or not guild.me.guild_permissions.view_audit_log:
            return
        await asyncio.sleep(0.8)
        try:
            async for entry in guild.audit_logs(limit=3, action=action):
                if (now_utc() - entry.created_at).total_seconds() > 10:
                    continue
                user = entry.user
                if user is None or user.id in (guild.owner_id, self.bot.user.id) or user.id in cfg.get("whitelist", []):
                    return
                dq = self.actions[(guild.id, user.id)]
                dq.append(time.time())
                recent = [t for t in dq if time.time() - t < 30]
                if len(recent) >= cfg.get("limit", 3):
                    member = guild.get_member(user.id)
                    try:
                        if member and member.top_role < guild.me.top_role:
                            await member.ban(reason=f"AntiNuke: {label} جماعي")
                        e = make_embed("☢️ AntiNuke", f"تم حظر {user.mention} بسبب **{label}** المتكرر.", ERR_COLOR)
                        await send_log(self.bot, guild, "modlog", e)
                    except discord.HTTPException:
                        pass
                    dq.clear()
                return
        except discord.HTTPException:
            return

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel):
        await self._handle(channel.guild, discord.AuditLogAction.channel_delete, "حذف رومات")

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role):
        await self._handle(role.guild, discord.AuditLogAction.role_delete, "حذف رتب")

    @commands.Cog.listener()
    async def on_member_ban(self, guild, user):
        await self._handle(guild, discord.AuditLogAction.ban, "حظر أعضاء")

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        await self._handle(member.guild, discord.AuditLogAction.kick, "طرد أعضاء")


# ═══════════════════════════════════════════════════════════════════════
#                         قسم اللوق (Logging) + Snipe
# ═══════════════════════════════════════════════════════════════════════
@register
class Logging(commands.Cog):
    """سجلات السيرفر الكاملة"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.deleted: Dict[int, dict] = {}
        self.edited: Dict[int, dict] = {}

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    async def _log(self, guild, emb: discord.Embed):
        emb.timestamp = now_utc()
        await send_log(self.bot, guild, "logs", emb)

    @hybrid_command(name="setlogs", aliases=["لوق"], description="تحديد روم سجلات السيرفر")
    @commands.has_permissions(manage_guild=True)
    async def setlogs(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "logs", channel.id)
        await reply_ok(ctx, f"تم تعيين روم اللوق: {channel.mention}")

    @hybrid_command(name="snipe", aliases=["سنايب"], description="عرض آخر رسالة محذوفة في الروم")
    async def snipe(self, ctx):
        data = self.deleted.get(ctx.channel.id)
        if not data:
            return await reply_err(ctx, "لا توجد رسائل محذوفة حديثاً.")
        e = make_embed("🕵️ آخر رسالة محذوفة", data["content"] or "*بدون نص*", color=WARN_COLOR)
        e.set_author(name=str(data["author"]), icon_url=data["author"].display_avatar.url)
        e.timestamp = data["time"]
        if data.get("image"):
            e.set_image(url=data["image"])
        await ctx.send(embed=e)

    @hybrid_command(name="editsnipe", aliases=["esnipe"], description="عرض آخر رسالة معدلة في الروم")
    async def editsnipe(self, ctx):
        data = self.edited.get(ctx.channel.id)
        if not data:
            return await reply_err(ctx, "لا توجد رسائل معدلة حديثاً.")
        e = make_embed("✏️ آخر رسالة معدلة", color=INFO_COLOR)
        e.set_author(name=str(data["author"]), icon_url=data["author"].display_avatar.url)
        e.add_field(name="قبل", value=truncate(data["before"] or "—", 1000), inline=False)
        e.add_field(name="بعد", value=truncate(data["after"] or "—", 1000), inline=False)
        await ctx.send(embed=e)

    # ---------- الرسائل ----------
    @commands.Cog.listener()
    async def on_message_delete(self, m: discord.Message):
        if m.guild is None or m.author.bot:
            return
        img = m.attachments[0].url if m.attachments and m.attachments[0].content_type and m.attachments[0].content_type.startswith("image") else None
        self.deleted[m.channel.id] = {"content": m.content, "author": m.author, "time": now_utc(), "image": img}
        e = make_embed("🗑️ رسالة محذوفة", color=ERR_COLOR)
        e.add_field(name="الكاتب", value=f"{m.author.mention} (`{m.author.id}`)")
        e.add_field(name="الروم", value=m.channel.mention)
        e.add_field(name="المحتوى", value=truncate(m.content or "*بدون نص (مرفق/إيمبد)*", 1000), inline=False)
        if m.attachments:
            e.add_field(name="مرفقات", value="\n".join(a.filename for a in m.attachments)[:500], inline=False)
        await self._log(m.guild, e)

    @commands.Cog.listener()
    async def on_bulk_message_delete(self, messages):
        if not messages or messages[0].guild is None:
            return
        e = make_embed("🧹 حذف جماعي", f"تم حذف **{len(messages)}** رسالة في {messages[0].channel.mention}", ERR_COLOR)
        await self._log(messages[0].guild, e)

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if before.guild is None or before.author.bot or before.content == after.content:
            return
        self.edited[before.channel.id] = {"author": before.author, "before": before.content, "after": after.content}
        e = make_embed("✏️ رسالة معدلة", color=INFO_COLOR)
        e.add_field(name="الكاتب", value=f"{before.author.mention}")
        e.add_field(name="الروم", value=f"{before.channel.mention} [انتقال]({after.jump_url})")
        e.add_field(name="قبل", value=truncate(before.content or "—", 900), inline=False)
        e.add_field(name="بعد", value=truncate(after.content or "—", 900), inline=False)
        await self._log(before.guild, e)

    # ---------- الأعضاء ----------
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        e = make_embed("📥 عضو انضم", f"{member.mention} (`{member.id}`)", OK_COLOR)
        e.add_field(name="عمر الحساب", value=dt_fmt(member.created_at))
        e.add_field(name="عدد الأعضاء", value=str(member.guild.member_count))
        e.set_thumbnail(url=member.display_avatar.url)
        await self._log(member.guild, e)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        e = make_embed("📤 عضو غادر", f"{member} (`{member.id}`)", ERR_COLOR)
        roles = [r.mention for r in member.roles if r != member.guild.default_role]
        if roles:
            e.add_field(name="الرتب", value=truncate(" ".join(roles), 900), inline=False)
        e.set_thumbnail(url=member.display_avatar.url)
        await self._log(member.guild, e)

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        if before.nick != after.nick:
            e = make_embed("📛 تغيير لقب", f"{after.mention}\n`{before.nick}` ➜ `{after.nick}`", INFO_COLOR)
            await self._log(after.guild, e)
        if before.roles != after.roles:
            added = [r for r in after.roles if r not in before.roles]
            removed = [r for r in before.roles if r not in after.roles]
            e = make_embed("🎭 تغيير رتب", f"{after.mention}", INFO_COLOR)
            if added:
                e.add_field(name="➕ أضيفت", value=" ".join(r.mention for r in added))
            if removed:
                e.add_field(name="➖ أزيلت", value=" ".join(r.mention for r in removed))
            await self._log(after.guild, e)
        if before.timed_out_until != after.timed_out_until and after.timed_out_until:
            await self._log(after.guild, make_embed("🔇 كتم عضو", f"{after.mention} حتى {dt_fmt(after.timed_out_until, 'f')}", WARN_COLOR))

    @commands.Cog.listener()
    async def on_member_ban(self, guild, user):
        await self._log(guild, make_embed("🔨 حظر", f"{user} (`{user.id}`)", ERR_COLOR))

    @commands.Cog.listener()
    async def on_member_unban(self, guild, user):
        await self._log(guild, make_embed("♻️ فك حظر", f"{user} (`{user.id}`)", OK_COLOR))

    # ---------- الصوت ----------
    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        if before.channel == after.channel:
            return
        if before.channel is None:
            e = make_embed("🎙️ دخول صوتي", f"{member.mention} دخل {after.channel.mention}", OK_COLOR)
        elif after.channel is None:
            e = make_embed("🎙️ خروج صوتي", f"{member.mention} خرج من {before.channel.mention}", ERR_COLOR)
        else:
            e = make_embed("🎙️ انتقال صوتي", f"{member.mention}\n{before.channel.mention} ➜ {after.channel.mention}", INFO_COLOR)
        await self._log(member.guild, e)

    # ---------- الرومات والرتب ----------
    @commands.Cog.listener()
    async def on_guild_channel_create(self, ch):
        await self._log(ch.guild, make_embed("📁 روم جديد", f"{ch.mention} (`{ch.name}`)", OK_COLOR))

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, ch):
        await self._log(ch.guild, make_embed("🗑️ حذف روم", f"`#{ch.name}`", ERR_COLOR))

    @commands.Cog.listener()
    async def on_guild_role_create(self, role):
        await self._log(role.guild, make_embed("🎭 رتبة جديدة", f"{role.mention} (`{role.name}`)", OK_COLOR))

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role):
        await self._log(role.guild, make_embed("🎭 حذف رتبة", f"`{role.name}`", ERR_COLOR))

    @commands.Cog.listener()
    async def on_invite_create(self, invite):
        if invite.guild:
            await self._log(invite.guild, make_embed("🔗 دعوة جديدة", f"`{invite.code}` بواسطة {invite.inviter}", INFO_COLOR))


# ═══════════════════════════════════════════════════════════════════════
#                      قسم الترحيب والتحقق ورتب الأزرار
# ═══════════════════════════════════════════════════════════════════════
@register
class Welcome(commands.Cog):
    """الترحيب والمغادرة والرتبة التلقائية والتحقق"""

    DEFAULT_WELCOME = "أهلاً {user} في **{server}** 🎉\nأنت العضو رقم **{count}**"
    DEFAULT_LEAVE = "👋 **{name}** غادر السيرفر. نتمنى لك التوفيق!"

    def __init__(self, bot: LegendBot):
        self.bot = bot

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    # ---------- الأوامر ----------
    @hybrid_command(name="setwelcome", aliases=["ترحيب"], description="تحديد روم الترحيب")
    @commands.has_permissions(manage_guild=True)
    async def setwelcome(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "welcome_channel", channel.id)
        await reply_ok(ctx, f"تم تعيين روم الترحيب: {channel.mention}\nالمتغيرات: `{{user}} {{name}} {{server}} {{count}} {{tag}}`")

    @hybrid_command(name="welcomemsg", description="تخصيص رسالة الترحيب")
    @commands.has_permissions(manage_guild=True)
    async def welcomemsg(self, ctx, *, message: str):
        self.bot.db.set(ctx.guild.id, "welcome_msg", message)
        await reply_ok(ctx, "تم حفظ رسالة الترحيب. جرّبها بـ `testwelcome`.")

    @hybrid_command(name="setleave", description="تحديد روم المغادرة")
    @commands.has_permissions(manage_guild=True)
    async def setleave(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "leave_channel", channel.id)
        await reply_ok(ctx, f"تم تعيين روم المغادرة: {channel.mention}")

    @hybrid_command(name="leavemsg", description="تخصيص رسالة المغادرة")
    @commands.has_permissions(manage_guild=True)
    async def leavemsg(self, ctx, *, message: str):
        self.bot.db.set(ctx.guild.id, "leave_msg", message)
        await reply_ok(ctx, "تم حفظ رسالة المغادرة.")

    @hybrid_command(name="welcomedm", description="رسالة خاصة للأعضاء الجدد (off للإيقاف)")
    @commands.has_permissions(manage_guild=True)
    async def welcomedm(self, ctx, *, message: str):
        if message.lower() == "off":
            self.bot.db.delete(ctx.guild.id, "welcome_dm")
            return await reply_ok(ctx, "تم إيقاف رسالة الخاص.")
        self.bot.db.set(ctx.guild.id, "welcome_dm", message)
        await reply_ok(ctx, "تم حفظ رسالة الخاص للأعضاء الجدد.")

    @hybrid_command(name="testwelcome", description="تجربة رسالة الترحيب")
    @commands.has_permissions(manage_guild=True)
    async def testwelcome(self, ctx):
        await self._send_welcome(ctx.author, ctx.channel)

    @hybrid_command(name="autorole", aliases=["رتبة_تلقائية"], description="إضافة/إزالة رتبة تلقائية للأعضاء الجدد")
    @commands.has_permissions(manage_roles=True)
    async def autorole(self, ctx, role: discord.Role):
        roles = self.bot.db.get(ctx.guild.id, "autoroles", [])
        if role.id in roles:
            roles.remove(role.id)
            txt = f"تمت إزالة {role.mention} من الرتب التلقائية."
        else:
            if role >= ctx.guild.me.top_role:
                return await reply_err(ctx, "هذه الرتبة أعلى من رتبتي.")
            roles.append(role.id)
            txt = f"سيحصل الأعضاء الجدد على {role.mention} تلقائياً."
        self.bot.db.set(ctx.guild.id, "autoroles", roles)
        await reply_ok(ctx, txt)

    @hybrid_command(name="setboost", description="روم رسائل شكر البوست")
    @commands.has_permissions(manage_guild=True)
    async def setboost(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "boost_channel", channel.id)
        await reply_ok(ctx, f"سأشكر المعززين في {channel.mention}")

    # ---------- التحقق ----------
    @hybrid_command(name="verifypanel", aliases=["تحقق"], description="إرسال لوحة التحقق وتحديد الرتبة")
    @commands.has_permissions(administrator=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def verifypanel(self, ctx, role: discord.Role, channel: Optional[discord.TextChannel] = None):
        channel = channel or ctx.channel
        if role >= ctx.guild.me.top_role:
            return await reply_err(ctx, "هذه الرتبة أعلى من رتبتي.")
        self.bot.db.set(ctx.guild.id, "verify_role", role.id)
        e = make_embed("✅ التحقق من الهوية", "اضغط على الزر بالأسفل للحصول على صلاحية الدخول إلى السيرفر.", OK_COLOR)
        view = component_view(ComponentButton(label="تحقق", emoji="✅", style=discord.ButtonStyle.success, custom_id="verify:go"))
        await channel.send(embed=e, view=view)
        await reply_ok(ctx, "تم إرسال لوحة التحقق.", ephemeral=True)

    # ---------- رتب بالأزرار (بريفكس فقط لأنها تقبل عدة رتب) ----------
    @commands.command(name="rolepanel", aliases=["رتب_ازرار"], help="rolepanel <العنوان> <رتبة1> <رتبة2> ... (حتى 20)")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def rolepanel(self, ctx, title: str, *roles: discord.Role):
        if not roles:
            return await reply_err(ctx, f"الاستخدام: `{ctx.clean_prefix}rolepanel \"العنوان\" @رتبة1 @رتبة2`")
        buttons = []
        for r in roles[:20]:
            if r >= ctx.guild.me.top_role:
                return await reply_err(ctx, f"الرتبة {r.mention} أعلى من رتبتي.")
            buttons.append(ComponentButton(label=r.name[:80], style=discord.ButtonStyle.primary, custom_id=f"rr:{r.id}"))
        e = make_embed(f"🎭 {title}", "اضغط على الزر للحصول على الرتبة أو إزالتها:\n" + "\n".join(f"• {r.mention}" for r in roles[:20]))
        await ctx.send(embed=e, view=component_view(*buttons))
        try:
            await ctx.message.delete()
        except discord.HTTPException:
            pass

    # ---------- الأحداث ----------
    async def _send_welcome(self, member: discord.Member, channel=None):
        db = self.bot.db
        cid = db.get(member.guild.id, "welcome_channel")
        channel = channel or (member.guild.get_channel(cid) if cid else None)
        if channel is None:
            return
        text = fill_placeholders(db.get(member.guild.id, "welcome_msg", self.DEFAULT_WELCOME), member)
        e = make_embed("👋 عضو جديد!", text, OK_COLOR)
        e.set_thumbnail(url=member.display_avatar.url)
        e.set_footer(text=member.guild.name, icon_url=member.guild.icon.url if member.guild.icon else None)
        e.timestamp = now_utc()
        try:
            await channel.send(content=member.mention, embed=e)
        except discord.HTTPException:
            pass

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        db = self.bot.db
        await self._send_welcome(member)
        dm = db.get(member.guild.id, "welcome_dm")
        if dm:
            await try_dm(member, embed=info_embed(fill_placeholders(dm, member), f"أهلاً بك في {member.guild.name}"))
        for rid in db.get(member.guild.id, "autoroles", []):
            role = member.guild.get_role(rid)
            if role and role < member.guild.me.top_role:
                try:
                    await member.add_roles(role, reason="Autorole")
                except discord.HTTPException:
                    pass

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        cid = self.bot.db.get(member.guild.id, "leave_channel")
        ch = member.guild.get_channel(cid) if cid else None
        if ch:
            text = fill_placeholders(self.bot.db.get(member.guild.id, "leave_msg", self.DEFAULT_LEAVE), member)
            try:
                await ch.send(embed=make_embed(None, text, ERR_COLOR))
            except discord.HTTPException:
                pass

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        if before.premium_since is None and after.premium_since is not None:
            cid = self.bot.db.get(after.guild.id, "boost_channel")
            ch = after.guild.get_channel(cid) if cid else None
            if ch:
                e = make_embed("💎 بوست جديد!", f"شكراً {after.mention} على دعم **{after.guild.name}** بالبوست! 💜", 0xF47FFF)
                e.set_thumbnail(url=after.display_avatar.url)
                await ch.send(embed=e)

    @commands.Cog.listener()
    async def on_interaction(self, interaction: discord.Interaction):
        if interaction.type is not discord.InteractionType.component or interaction.guild is None:
            return
        cid = interaction.data.get("custom_id", "")
        member = interaction.user
        if cid == "verify:go":
            rid = self.bot.db.get(interaction.guild.id, "verify_role")
            role = interaction.guild.get_role(rid) if rid else None
            if role is None:
                return await interaction.response.send_message("لم يتم إعداد التحقق بعد.", ephemeral=True)
            if role in member.roles:
                return await interaction.response.send_message("✅ أنت متحقق بالفعل.", ephemeral=True)
            try:
                await member.add_roles(role, reason="Verification")
                await interaction.response.send_message(f"✅ تم التحقق! حصلت على {role.mention}", ephemeral=True)
            except discord.HTTPException:
                await interaction.response.send_message("❌ تعذر إعطاؤك الرتبة، تواصل مع الإدارة.", ephemeral=True)
        elif cid.startswith("rr:"):
            role = interaction.guild.get_role(int(cid[3:]))
            if role is None:
                return await interaction.response.send_message("هذه الرتبة لم تعد موجودة.", ephemeral=True)
            try:
                if role in member.roles:
                    await member.remove_roles(role, reason="Role panel")
                    await interaction.response.send_message(f"➖ تمت إزالة {role.mention}", ephemeral=True)
                else:
                    await member.add_roles(role, reason="Role panel")
                    await interaction.response.send_message(f"➕ حصلت على {role.mention}", ephemeral=True)
            except discord.HTTPException:
                await interaction.response.send_message("❌ لا أستطيع التحكم بهذه الرتبة.", ephemeral=True)


# ═══════════════════════════════════════════════════════════════════════
#                         قسم المستويات (XP / Levels)
# ═══════════════════════════════════════════════════════════════════════
def xp_for_level(level: int) -> int:
    """إجمالي الـ XP المطلوب للوصول إلى مستوى معين."""
    if level <= 0:
        return 0
    return (5 * (level - 1) * level * (2 * level - 1)) // 6 + 25 * level * (level - 1) + 100 * level


def level_from_xp(xp: int) -> int:
    lvl = 0
    while xp >= xp_for_level(lvl + 1):
        lvl += 1
    return lvl


@register
class Levels(commands.Cog):
    """نظام المستويات والخبرة"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.cooldown: Dict[tuple, float] = {}

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    def _row(self, gid, uid):
        row = self.bot.db.one("SELECT * FROM levels WHERE guild_id=? AND user_id=?", (gid, uid))
        if row is None:
            self.bot.db.execute("INSERT INTO levels(guild_id,user_id) VALUES(?,?)", (gid, uid))
            row = self.bot.db.one("SELECT * FROM levels WHERE guild_id=? AND user_id=?", (gid, uid))
        return row

    @commands.Cog.listener()
    async def on_message(self, m: discord.Message):
        if m.author.bot or m.guild is None or not m.content:
            return
        if not self.bot.db.get(m.guild.id, "levels_enabled", True):
            return
        if m.channel.id in self.bot.db.get(m.guild.id, "levels_ignore", []):
            return
        key = (m.guild.id, m.author.id)
        if time.time() - self.cooldown.get(key, 0) < 45:
            return
        self.cooldown[key] = time.time()
        mult = self.bot.db.get(m.guild.id, "xp_multiplier", 1)
        gain = int(random.randint(15, 25) * mult)
        row = self._row(*key)
        xp = row["xp"] + gain
        new_level = level_from_xp(xp)
        self.bot.db.execute(
            "UPDATE levels SET xp=?, level=?, messages=messages+1 WHERE guild_id=? AND user_id=?",
            (xp, new_level, *key),
        )
        if new_level > row["level"]:
            await self._on_level_up(m, new_level)

    async def _on_level_up(self, m: discord.Message, level: int):
        cid = self.bot.db.get(m.guild.id, "level_channel")
        target = m.guild.get_channel(cid) if cid else m.channel
        text = self.bot.db.get(m.guild.id, "level_msg", "🎉 مبروك {user}! وصلت إلى المستوى **{level}**")
        text = text.replace("{user}", m.author.mention).replace("{level}", str(level))
        try:
            await (target or m.channel).send(text)
        except discord.HTTPException:
            pass
        # رتب المستويات
        rewards = self.bot.db.get(m.guild.id, "level_roles", {})
        for lvl_str, rid in rewards.items():
            if level >= int(lvl_str):
                role = m.guild.get_role(rid)
                if role and role not in m.author.roles and role < m.guild.me.top_role:
                    try:
                        await m.author.add_roles(role, reason=f"Level {lvl_str}")
                    except discord.HTTPException:
                        pass

    @hybrid_command(name="rank", aliases=["level", "رانك", "مستوى"], description="عرض مستواك أو مستوى عضو")
    async def rank(self, ctx, member: Optional[discord.Member] = None):
        member = member or ctx.author
        row = self._row(ctx.guild.id, member.id)
        lvl, xp = row["level"], row["xp"]
        cur_floor, nxt = xp_for_level(lvl), xp_for_level(lvl + 1)
        position = self.bot.db.one(
            "SELECT COUNT(*)+1 p FROM levels WHERE guild_id=? AND xp>?", (ctx.guild.id, xp)
        )["p"]
        e = make_embed(f"📊 بطاقة {member.display_name}", color=member.color.value or EMBED_COLOR)
        e.set_thumbnail(url=member.display_avatar.url)
        e.add_field(name="المستوى", value=f"**{lvl}**")
        e.add_field(name="الترتيب", value=f"**#{position}**")
        e.add_field(name="الرسائل", value=f"**{fmt_num(row['messages'])}**")
        e.add_field(
            name=f"التقدم ({xp - cur_floor}/{nxt - cur_floor})",
            value=f"{progress_bar(xp - cur_floor, nxt - cur_floor, 15)} `{int((xp - cur_floor) / max(1, nxt - cur_floor) * 100)}%`",
            inline=False,
        )
        e.add_field(name="إجمالي XP", value=fmt_num(xp))
        await ctx.send(embed=e)

    @hybrid_command(name="leaderboard", aliases=["lb", "top", "توب", "المتصدرين"], description="قائمة أعلى الأعضاء مستوى")
    async def leaderboard(self, ctx):
        rows = self.bot.db.all("SELECT * FROM levels WHERE guild_id=? ORDER BY xp DESC LIMIT 100", (ctx.guild.id,))
        medals = ["🥇", "🥈", "🥉"]
        lines = []
        for i, r in enumerate(rows, 1):
            icon = medals[i - 1] if i <= 3 else f"`{i}.`"
            lines.append(f"{icon} <@{r['user_id']}> — المستوى **{r['level']}** • {fmt_num(r['xp'])} XP")
        await paginate(ctx, build_pages(f"🏆 متصدرو {ctx.guild.name}", lines, 10, 0xF1C40F))

    @hybrid_command(name="setxp", description="تعيين XP لعضو (للإدارة)")
    @commands.has_permissions(administrator=True)
    async def setxp(self, ctx, member: discord.Member, xp: commands.Range[int, 0, 100000000]):
        self._row(ctx.guild.id, member.id)
        self.bot.db.execute("UPDATE levels SET xp=?, level=? WHERE guild_id=? AND user_id=?", (xp, level_from_xp(xp), ctx.guild.id, member.id))
        await reply_ok(ctx, f"تم ضبط XP الخاص بـ {member.mention} على **{fmt_num(xp)}** (المستوى {level_from_xp(xp)}).")

    @hybrid_command(name="addxp", description="إضافة XP لعضو (للإدارة)")
    @commands.has_permissions(administrator=True)
    async def addxp(self, ctx, member: discord.Member, amount: int):
        row = self._row(ctx.guild.id, member.id)
        xp = max(0, row["xp"] + amount)
        self.bot.db.execute("UPDATE levels SET xp=?, level=? WHERE guild_id=? AND user_id=?", (xp, level_from_xp(xp), ctx.guild.id, member.id))
        await reply_ok(ctx, f"أصبح XP لـ {member.mention}: **{fmt_num(xp)}**")

    @hybrid_command(name="resetlevels", description="تصفير مستويات السيرفر بالكامل")
    @commands.has_permissions(administrator=True)
    async def resetlevels(self, ctx):
        if await confirm(ctx, "سيتم حذف كل مستويات السيرفر نهائياً. متأكد؟"):
            self.bot.db.execute("DELETE FROM levels WHERE guild_id=?", (ctx.guild.id,))
            await reply_ok(ctx, "تم تصفير المستويات.")

    @hybrid_command(name="levelrole", description="ربط رتبة بمستوى (أعد الأمر لإزالتها)")
    @commands.has_permissions(manage_roles=True)
    async def levelrole(self, ctx, level: commands.Range[int, 1, 500], role: discord.Role):
        rewards = self.bot.db.get(ctx.guild.id, "level_roles", {})
        if rewards.get(str(level)) == role.id:
            del rewards[str(level)]
            txt = f"تم إلغاء ربط المستوى {level}."
        else:
            rewards[str(level)] = role.id
            txt = f"عند المستوى **{level}** سيحصل العضو على {role.mention}"
        self.bot.db.set(ctx.guild.id, "level_roles", rewards)
        await reply_ok(ctx, txt)

    @hybrid_command(name="levelroles", description="عرض رتب المستويات")
    async def levelroles(self, ctx):
        rewards = self.bot.db.get(ctx.guild.id, "level_roles", {})
        if not rewards:
            return await ctx.send(embed=info_embed("لا توجد رتب مستويات."))
        lines = [f"المستوى **{l}** ← <@&{r}>" for l, r in sorted(rewards.items(), key=lambda x: int(x[0]))]
        await ctx.send(embed=info_embed("\n".join(lines), "🎖️ رتب المستويات"))

    @hybrid_command(name="levelchannel", description="روم إعلان الترقيات (بدون قيمة = نفس الروم)")
    @commands.has_permissions(manage_guild=True)
    async def levelchannel(self, ctx, channel: Optional[discord.TextChannel] = None):
        if channel:
            self.bot.db.set(ctx.guild.id, "level_channel", channel.id)
            await reply_ok(ctx, f"إعلانات الترقية في {channel.mention}")
        else:
            self.bot.db.delete(ctx.guild.id, "level_channel")
            await reply_ok(ctx, "الإعلانات ستكون في نفس روم الرسالة.")

    @hybrid_command(name="levelmsg", description="تخصيص رسالة الترقية ({user} {level})")
    @commands.has_permissions(manage_guild=True)
    async def levelmsg(self, ctx, *, message: str):
        self.bot.db.set(ctx.guild.id, "level_msg", message)
        await reply_ok(ctx, "تم حفظ رسالة الترقية.")

    @hybrid_command(name="levels", description="تفعيل/تعطيل نظام المستويات")
    @commands.has_permissions(manage_guild=True)
    async def levels_toggle(self, ctx, state: Literal["on", "off"]):
        self.bot.db.set(ctx.guild.id, "levels_enabled", state == "on")
        await reply_ok(ctx, f"نظام المستويات: **{'مفعل' if state == 'on' else 'معطل'}**")

    @hybrid_command(name="xpboost", description="مضاعف الخبرة (مثال 2 = ضعف)")
    @commands.has_permissions(manage_guild=True)
    async def xpboost(self, ctx, multiplier: commands.Range[float, 0.1, 10.0]):
        self.bot.db.set(ctx.guild.id, "xp_multiplier", multiplier)
        await reply_ok(ctx, f"مضاعف الخبرة الآن **x{multiplier}**")


# ═══════════════════════════════════════════════════════════════════════
#                            قسم الاقتصاد
# ═══════════════════════════════════════════════════════════════════════
WORK_JOBS = ["مبرمج", "طباخ", "سائق تاكسي", "مصمم", "معلم", "طبيب", "مزارع", "ميكانيكي", "صحفي", "بائع", "مهندس", "يوتيوبر"]
CRIME_STORIES = ["سرقت متجراً صغيراً", "اخترقت حساباً بنكياً", "هربت بضاعة", "بعت لوحة مزيفة", "سرقت محفظة"]
FISH = [("🐟 سمكة عادية", 40), ("🐠 سمكة استوائية", 90), ("🦈 قرش!", 400), ("🐙 أخطبوط", 150), ("🥾 حذاء قديم", 1), ("🦀 سلطعون", 60)]
MINE = [("⛏️ حجر", 15), ("🪙 نحاس", 45), ("🥈 فضة", 120), ("🥇 ذهب", 300), ("💎 ألماس", 800)]


@register
class Economy(commands.Cog):
    """نظام الاقتصاد والمتجر"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    @property
    def db(self):
        return self.bot.db

    async def _cooldown(self, ctx, name: str, seconds: int) -> bool:
        left = cd_remaining(self.db, ctx.guild.id, ctx.author.id, name)
        if left > 0:
            await ctx.send(embed=warn_embed(f"انتظر **{fmt_duration(left)}** قبل استخدام هذا الأمر مجدداً."))
            return False
        cd_set(self.db, ctx.guild.id, ctx.author.id, name, seconds)
        return True

    # ---------- الرصيد ----------
    @hybrid_command(name="balance", aliases=["bal", "رصيد", "فلوس"], description="عرض رصيدك أو رصيد عضو")
    async def balance(self, ctx, member: Optional[discord.Member] = None):
        member = member or ctx.author
        row = eco_get(self.db, ctx.guild.id, member.id)
        e = make_embed(f"💰 رصيد {member.display_name}", color=0xF1C40F)
        e.set_thumbnail(url=member.display_avatar.url)
        e.add_field(name="المحفظة", value=f"{fmt_num(row['wallet'])} {CURRENCY}")
        e.add_field(name="البنك", value=f"{fmt_num(row['bank'])} {CURRENCY}")
        e.add_field(name="الإجمالي", value=f"**{fmt_num(row['wallet'] + row['bank'])}** {CURRENCY}")
        await ctx.send(embed=e)

    @hybrid_command(name="daily", aliases=["يومي"], description="استلم راتبك اليومي")
    async def daily(self, ctx):
        left = cd_remaining(self.db, ctx.guild.id, ctx.author.id, "daily")
        if left > 0:
            return await ctx.send(embed=warn_embed(f"راتبك اليومي بعد **{fmt_duration(left)}**"))
        row = eco_get(self.db, ctx.guild.id, ctx.author.id)
        streak_alive = cd_remaining(self.db, ctx.guild.id, ctx.author.id, "daily_streak") > 0
        streak = (row["streak"] + 1) if streak_alive else 1
        reward = 500 + min(streak, 30) * 50
        cd_set(self.db, ctx.guild.id, ctx.author.id, "daily", 86400)
        cd_set(self.db, ctx.guild.id, ctx.author.id, "daily_streak", 172800)
        self.db.execute("UPDATE economy SET streak=? WHERE guild_id=? AND user_id=?", (streak, ctx.guild.id, ctx.author.id))
        eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=reward)
        await ctx.send(embed=make_embed("🎁 الراتب اليومي", f"حصلت على **{fmt_num(reward)}** {CURRENCY}\n🔥 سلسلة الأيام: **{streak}**", OK_COLOR))

    @hybrid_command(name="work", aliases=["عمل"], description="اشتغل واكسب فلوس (كل ساعة)")
    async def work(self, ctx):
        if not await self._cooldown(ctx, "work", 3600):
            return
        gain = random.randint(150, 600)
        eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=gain)
        await ctx.send(embed=make_embed("💼 عمل", f"اشتغلت كـ **{random.choice(WORK_JOBS)}** وكسبت **{gain}** {CURRENCY}", OK_COLOR))

    @hybrid_command(name="beg", aliases=["تسول"], description="تسوّل بعض العملات")
    async def beg(self, ctx):
        if not await self._cooldown(ctx, "beg", 120):
            return
        if random.random() < 0.3:
            return await ctx.send(embed=warn_embed("لم يعطك أحد شيئاً هذه المرة 😔"))
        gain = random.randint(10, 100)
        eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=gain)
        await ctx.send(embed=ok_embed(f"أعطاك أحد المارة **{gain}** {CURRENCY}"))

    @hybrid_command(name="crime", aliases=["جريمة"], description="مخاطرة: اربح كثيراً أو اخسر")
    async def crime(self, ctx):
        if not await self._cooldown(ctx, "crime", 1800):
            return
        if random.random() < 0.5:
            gain = random.randint(300, 1200)
            eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=gain)
            await ctx.send(embed=make_embed("🦹 نجحت!", f"{random.choice(CRIME_STORIES)} وكسبت **{gain}** {CURRENCY}", OK_COLOR))
        else:
            row = eco_get(self.db, ctx.guild.id, ctx.author.id)
            fine = min(row["wallet"], random.randint(200, 700))
            eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=-fine)
            await ctx.send(embed=make_embed("🚔 قبضوا عليك!", f"دفعت غرامة **{fine}** {CURRENCY}", ERR_COLOR))

    @hybrid_command(name="fish", aliases=["صيد"], description="اصطد سمكاً")
    async def fish(self, ctx):
        if not await self._cooldown(ctx, "fish", 300):
            return
        name, value = random.choice(FISH)
        eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=value)
        await ctx.send(embed=ok_embed(f"🎣 اصطدت {name} وبعتها بـ **{value}** {CURRENCY}"))

    @hybrid_command(name="mine", aliases=["تعدين"], description="نقّب عن المعادن")
    async def mine(self, ctx):
        if not await self._cooldown(ctx, "mine", 300):
            return
        name, value = random.choices(MINE, weights=[40, 30, 15, 10, 5])[0]
        eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=value)
        await ctx.send(embed=ok_embed(f"⛏️ وجدت {name} وبعته بـ **{value}** {CURRENCY}"))

    # ---------- البنك والتحويل ----------
    @hybrid_command(name="deposit", aliases=["dep", "ايداع"], description="إيداع فلوس في البنك (رقم أو all)")
    async def deposit(self, ctx, amount: str):
        row = eco_get(self.db, ctx.guild.id, ctx.author.id)
        amt = row["wallet"] if amount.lower() in ("all", "الكل") else (int(amount) if amount.isdigit() else 0)
        if amt <= 0 or amt > row["wallet"]:
            return await reply_err(ctx, "مبلغ غير صالح أو لا تملك ما يكفي.")
        eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=-amt, bank=amt)
        await reply_ok(ctx, f"تم إيداع **{fmt_num(amt)}** {CURRENCY} في البنك.")

    @hybrid_command(name="withdraw", aliases=["with", "سحب"], description="سحب فلوس من البنك (رقم أو all)")
    async def withdraw(self, ctx, amount: str):
        row = eco_get(self.db, ctx.guild.id, ctx.author.id)
        amt = row["bank"] if amount.lower() in ("all", "الكل") else (int(amount) if amount.isdigit() else 0)
        if amt <= 0 or amt > row["bank"]:
            return await reply_err(ctx, "مبلغ غير صالح أو لا تملك ما يكفي في البنك.")
        eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=amt, bank=-amt)
        await reply_ok(ctx, f"تم سحب **{fmt_num(amt)}** {CURRENCY} من البنك.")

    @hybrid_command(name="pay", aliases=["transfer", "حول"], description="تحويل فلوس لعضو")
    async def pay(self, ctx, member: discord.Member, amount: commands.Range[int, 1, 1000000000]):
        if member.bot or member.id == ctx.author.id:
            return await reply_err(ctx, "لا يمكنك التحويل لهذا الحساب.")
        row = eco_get(self.db, ctx.guild.id, ctx.author.id)
        if row["wallet"] < amount:
            return await reply_err(ctx, "رصيد محفظتك لا يكفي.")
        eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=-amount)
        eco_add(self.db, ctx.guild.id, member.id, wallet=amount)
        await reply_ok(ctx, f"تم تحويل **{fmt_num(amount)}** {CURRENCY} إلى {member.mention}.")

    @hybrid_command(name="rob", aliases=["سرقة"], description="حاول سرقة عضو")
    async def rob(self, ctx, member: discord.Member):
        if member.bot or member.id == ctx.author.id:
            return await reply_err(ctx, "هدف غير صالح.")
        victim = eco_get(self.db, ctx.guild.id, member.id)
        me = eco_get(self.db, ctx.guild.id, ctx.author.id)
        if victim["wallet"] < 200:
            return await reply_err(ctx, "الضحية فقيرة جداً! 😅")
        if me["wallet"] < 100:
            return await reply_err(ctx, "تحتاج 100 على الأقل في محفظتك كضمان.")
        if not await self._cooldown(ctx, "rob", 3600):
            return
        if random.random() < 0.4:
            stolen = random.randint(50, max(51, int(victim["wallet"] * 0.3)))
            eco_add(self.db, ctx.guild.id, member.id, wallet=-stolen)
            eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=stolen)
            await ctx.send(embed=make_embed("🥷 سرقة ناجحة", f"سرقت **{fmt_num(stolen)}** {CURRENCY} من {member.mention}", OK_COLOR))
        else:
            fine = random.randint(50, 100)
            eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=-fine)
            eco_add(self.db, ctx.guild.id, member.id, wallet=fine)
            await ctx.send(embed=make_embed("🚔 فشلت!", f"تم القبض عليك ودفعت **{fine}** {CURRENCY} لـ {member.mention}", ERR_COLOR))

    @hybrid_command(name="richest", aliases=["الأغنى"], description="قائمة أغنى الأعضاء")
    async def richest(self, ctx):
        rows = self.db.all("SELECT *, wallet+bank total FROM economy WHERE guild_id=? ORDER BY total DESC LIMIT 100", (ctx.guild.id,))
        lines = [f"`{i}.` <@{r['user_id']}> — **{fmt_num(r['total'])}** {CURRENCY}" for i, r in enumerate(rows, 1)]
        await paginate(ctx, build_pages("💎 أغنى الأعضاء", lines, 10, 0xF1C40F))

    # ---------- المتجر ----------
    @hybrid_command(name="shop", aliases=["متجر"], description="عرض متجر السيرفر")
    async def shop(self, ctx):
        rows = self.db.all("SELECT * FROM shop WHERE guild_id=? ORDER BY price", (ctx.guild.id,))
        if not rows:
            return await ctx.send(embed=info_embed("المتجر فارغ. الإدارة تضيف عناصر بـ `shopadd`."))
        lines = [f"**{r['name']}** — {fmt_num(r['price'])} {CURRENCY}\n└ {r['description'] or 'بدون وصف'}{' • 🎭 رتبة' if r['role_id'] else ''}" for r in rows]
        await paginate(ctx, build_pages("🛒 المتجر", lines, 6, 0x9B59B6))

    @hybrid_command(name="shopadd", description="إضافة عنصر للمتجر")
    @commands.has_permissions(manage_guild=True)
    async def shopadd(self, ctx, name: str, price: commands.Range[int, 1, 1000000000], role: Optional[discord.Role] = None, *, description: str = ""):
        self.db.execute(
            "INSERT INTO shop(guild_id,name,price,description,role_id) VALUES(?,?,?,?,?) "
            "ON CONFLICT(guild_id,name) DO UPDATE SET price=excluded.price, description=excluded.description, role_id=excluded.role_id",
            (ctx.guild.id, name, price, description, role.id if role else None),
        )
        await reply_ok(ctx, f"تمت إضافة **{name}** بسعر {fmt_num(price)} {CURRENCY}")

    @hybrid_command(name="shopremove", description="حذف عنصر من المتجر")
    @commands.has_permissions(manage_guild=True)
    async def shopremove(self, ctx, *, name: str):
        cur = self.db.execute("DELETE FROM shop WHERE guild_id=? AND name=?", (ctx.guild.id, name))
        await (reply_ok(ctx, "تم الحذف.") if cur.rowcount else reply_err(ctx, "العنصر غير موجود."))

    @hybrid_command(name="buy", aliases=["شراء"], description="شراء عنصر من المتجر")
    async def buy(self, ctx, *, name: str):
        item = self.db.one("SELECT * FROM shop WHERE guild_id=? AND name=?", (ctx.guild.id, name))
        if not item:
            return await reply_err(ctx, "هذا العنصر غير موجود في المتجر.")
        row = eco_get(self.db, ctx.guild.id, ctx.author.id)
        if row["wallet"] < item["price"]:
            return await reply_err(ctx, f"تحتاج **{fmt_num(item['price'])}** {CURRENCY} في المحفظة.")
        eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=-item["price"])
        if item["role_id"]:
            role = ctx.guild.get_role(item["role_id"])
            if role:
                try:
                    await ctx.author.add_roles(role, reason="Shop purchase")
                except discord.HTTPException:
                    pass
        self.db.execute(
            "INSERT INTO inventory(guild_id,user_id,item,qty) VALUES(?,?,?,1) ON CONFLICT(guild_id,user_id,item) DO UPDATE SET qty=qty+1",
            (ctx.guild.id, ctx.author.id, item["name"]),
        )
        await reply_ok(ctx, f"اشتريت **{item['name']}** بـ {fmt_num(item['price'])} {CURRENCY}")

    @hybrid_command(name="inventory", aliases=["inv", "حقيبة"], description="عرض حقيبتك")
    async def inventory(self, ctx, member: Optional[discord.Member] = None):
        member = member or ctx.author
        rows = self.db.all("SELECT * FROM inventory WHERE guild_id=? AND user_id=? AND qty>0", (ctx.guild.id, member.id))
        desc = "\n".join(f"• **{r['item']}** × {r['qty']}" for r in rows) or "الحقيبة فارغة."
        await ctx.send(embed=make_embed(f"🎒 حقيبة {member.display_name}", desc, 0x9B59B6))

    @hybrid_command(name="addmoney", description="إضافة فلوس لعضو (للإدارة)")
    @commands.has_permissions(administrator=True)
    async def addmoney(self, ctx, member: discord.Member, amount: int):
        eco_add(self.db, ctx.guild.id, member.id, wallet=amount)
        await reply_ok(ctx, f"تم تعديل رصيد {member.mention} بمقدار **{fmt_num(amount)}** {CURRENCY}")

    @hybrid_command(name="resetmoney", description="تصفير اقتصاد السيرفر")
    @commands.has_permissions(administrator=True)
    async def resetmoney(self, ctx):
        if await confirm(ctx, "سيتم حذف أرصدة كل الأعضاء. متأكد؟"):
            self.db.execute("DELETE FROM economy WHERE guild_id=?", (ctx.guild.id,))
            await reply_ok(ctx, "تم تصفير الاقتصاد.")

    # ---------- القمار ----------
    async def _bet(self, ctx, amount: str) -> Optional[int]:
        row = eco_get(self.db, ctx.guild.id, ctx.author.id)
        amt = row["wallet"] if amount.lower() in ("all", "الكل") else (int(amount) if amount.isdigit() else 0)
        if amt <= 0:
            await reply_err(ctx, "مبلغ الرهان غير صالح.")
            return None
        if amt > row["wallet"]:
            await reply_err(ctx, "رصيد محفظتك لا يكفي.")
            return None
        return min(amt, 1000000)

    @hybrid_command(name="slots", aliases=["سلوت"], description="لعبة السلوت")
    async def slots(self, ctx, bet: str = "100"):
        amt = await self._bet(ctx, bet)
        if amt is None:
            return
        sym = ["🍒", "🍋", "🍇", "🔔", "💎", "7️⃣"]
        res = [random.choices(sym, weights=[30, 25, 20, 12, 8, 5])[0] for _ in range(3)]
        if res[0] == res[1] == res[2]:
            mult = {"🍒": 3, "🍋": 4, "🍇": 5, "🔔": 8, "💎": 15, "7️⃣": 30}[res[0]]
            win, color, title = amt * (mult - 1), OK_COLOR, "🎰 جاكبوت!!"
        elif len(set(res)) == 2:
            win, color, title = amt // 2, OK_COLOR, "🎰 فوز صغير"
        else:
            win, color, title = -amt, ERR_COLOR, "🎰 خسرت"
        eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=win)
        await ctx.send(embed=make_embed(title, f"**[ {' | '.join(res)} ]**\n{'ربحت' if win > 0 else 'خسرت'} **{fmt_num(abs(win))}** {CURRENCY}", color))

    @hybrid_command(name="coinbet", aliases=["رهان"], description="راهن على وجه أو كتابة")
    async def coinbet(self, ctx, side: Literal["head", "tail"], bet: str = "100"):
        amt = await self._bet(ctx, bet)
        if amt is None:
            return
        result = random.choice(["head", "tail"])
        names = {"head": "🪙 وجه", "tail": "📀 كتابة"}
        won = side == result
        eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=amt if won else -amt)
        await ctx.send(embed=make_embed(names[result], f"{'🎉 ربحت' if won else '💀 خسرت'} **{fmt_num(amt)}** {CURRENCY}", OK_COLOR if won else ERR_COLOR))

    @hybrid_command(name="roulette", aliases=["روليت"], description="روليت: red / black / green")
    async def roulette(self, ctx, color: Literal["red", "black", "green"], bet: str = "100"):
        amt = await self._bet(ctx, bet)
        if amt is None:
            return
        n = random.randint(0, 36)
        res = "green" if n == 0 else ("red" if n % 2 else "black")
        icons = {"red": "🔴", "black": "⚫", "green": "🟢"}
        mult = 14 if res == "green" else 2
        won = color == res
        delta = amt * (mult - 1) if won else -amt
        eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=delta)
        await ctx.send(embed=make_embed(f"🎡 خرج {icons[res]} {n}", f"{'🎉 ربحت' if won else '💀 خسرت'} **{fmt_num(abs(delta))}** {CURRENCY}", OK_COLOR if won else ERR_COLOR))

    @hybrid_command(name="blackjack", aliases=["bj", "بلاك_جاك"], description="لعبة بلاك جاك ضد البوت")
    async def blackjack(self, ctx, bet: str = "100"):
        amt = await self._bet(ctx, bet)
        if amt is None:
            return
        eco_add(self.db, ctx.guild.id, ctx.author.id, wallet=-amt)  # حجز الرهان
        view = BlackjackView(self.bot, ctx.author, amt)
        view.message = await ctx.send(embed=view.make_embed(), view=view)


class BlackjackView(discord.ui.View):
    CARDS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]

    def __init__(self, bot, player, bet):
        super().__init__(timeout=60)
        self.bot, self.player, self.bet = bot, player, bet
        self.gid = player.guild.id
        self.hand = [self._draw(), self._draw()]
        self.dealer = [self._draw(), self._draw()]
        self.done = False
        self.message: Optional[discord.Message] = None

    def _draw(self):
        return random.choice(self.CARDS)

    @staticmethod
    def total(hand):
        t, aces = 0, 0
        for c in hand:
            if c == "A":
                aces += 1
                t += 11
            elif c in "JQK":
                t += 10
            else:
                t += int(c)
        while t > 21 and aces:
            t -= 10
            aces -= 1
        return t

    def make_embed(self, reveal=False, result=None, color=EMBED_COLOR):
        e = make_embed("🃏 بلاك جاك", color=color)
        e.add_field(name=f"يدك ({self.total(self.hand)})", value=" ".join(f"`{c}`" for c in self.hand))
        d = self.dealer if reveal else [self.dealer[0], "?"]
        e.add_field(name=f"الموزع ({self.total(self.dealer) if reveal else '?'})", value=" ".join(f"`{c}`" for c in d))
        e.add_field(name="الرهان", value=f"{fmt_num(self.bet)} {CURRENCY}", inline=False)
        if result:
            e.description = result
        return e

    async def interaction_check(self, interaction):
        if interaction.user.id != self.player.id:
            await interaction.response.send_message("هذه ليست لعبتك.", ephemeral=True)
            return False
        return True

    async def finish(self, interaction, result_text, payout, color):
        self.done = True
        for c in self.children:
            c.disabled = True
        eco_add(self.bot.db, self.gid, self.player.id, wallet=payout)
        emb = self.make_embed(True, result_text, color)
        if interaction:
            await interaction.response.edit_message(embed=emb, view=self)
        elif self.message:
            await self.message.edit(embed=emb, view=self)
        self.stop()

    @discord.ui.button(label="سحب ورقة", style=discord.ButtonStyle.primary, emoji="🃏")
    async def hit(self, interaction, button):
        self.hand.append(self._draw())
        t = self.total(self.hand)
        if t > 21:
            await self.finish(interaction, f"💥 تجاوزت 21! خسرت **{fmt_num(self.bet)}** {CURRENCY}", 0, ERR_COLOR)
        elif t == 21:
            await self.stand.callback(interaction)
        else:
            await interaction.response.edit_message(embed=self.make_embed(), view=self)

    @discord.ui.button(label="ثبات", style=discord.ButtonStyle.success, emoji="✋")
    async def stand(self, interaction, button=None):
        while self.total(self.dealer) < 17:
            self.dealer.append(self._draw())
        p, d = self.total(self.hand), self.total(self.dealer)
        if d > 21 or p > d:
            await self.finish(interaction, f"🎉 فزت! ربحت **{fmt_num(self.bet)}** {CURRENCY}", self.bet * 2, OK_COLOR)
        elif p == d:
            await self.finish(interaction, "🤝 تعادل، تم إرجاع رهانك.", self.bet, WARN_COLOR)
        else:
            await self.finish(interaction, f"💀 الموزع فاز. خسرت **{fmt_num(self.bet)}** {CURRENCY}", 0, ERR_COLOR)

    async def on_timeout(self):
        if not self.done:
            self.done = True
            try:
                await self.finish(None, "⌛ انتهى الوقت، خسرت الرهان.", 0, ERR_COLOR)
            except discord.HTTPException:
                pass


# ═══════════════════════════════════════════════════════════════════════
#                              قسم الألعاب
# ═══════════════════════════════════════════════════════════════════════
class TTTButton(discord.ui.Button):
    def __init__(self, idx: int):
        super().__init__(style=discord.ButtonStyle.secondary, label="\u200b", row=idx // 3)
        self.idx = idx

    async def callback(self, interaction: discord.Interaction):
        v: "TicTacToeView" = self.view
        if interaction.user.id != v.current.id:
            return await interaction.response.send_message("ليس دورك!", ephemeral=True)
        await v.play(interaction, self.idx)


class TicTacToeView(discord.ui.View):
    LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]

    def __init__(self, p1, p2, vs_bot: bool):
        super().__init__(timeout=120)
        self.p1, self.p2, self.vs_bot = p1, p2, vs_bot
        self.current = p1
        self.board = [0] * 9
        for i in range(9):
            self.add_item(TTTButton(i))

    def winner(self):
        for a, b, c in self.LINES:
            if self.board[a] and self.board[a] == self.board[b] == self.board[c]:
                return self.board[a]
        return 0

    def status(self):
        return f"❌ {self.p1.mention}   ⚔️   ⭕ {self.p2.mention}\nالدور على: {self.current.mention}"

    def _mark(self, idx, who):
        self.board[idx] = who
        btn = self.children[idx]
        btn.label = "X" if who == 1 else "O"
        btn.style = discord.ButtonStyle.danger if who == 1 else discord.ButtonStyle.primary
        btn.disabled = True

    def _bot_move(self):
        empty = [i for i, v in enumerate(self.board) if v == 0]
        for who in (2, 1):  # فوز ثم صد
            for a, b, c in self.LINES:
                vals = [self.board[a], self.board[b], self.board[c]]
                if vals.count(who) == 2 and vals.count(0) == 1:
                    return (a, b, c)[vals.index(0)]
        if 4 in empty:
            return 4
        return random.choice(empty)

    async def _end(self, interaction, text):
        for c in self.children:
            c.disabled = True
        await interaction.response.edit_message(content=text, view=self)
        self.stop()

    async def play(self, interaction, idx):
        self._mark(idx, 1 if self.current.id == self.p1.id else 2)
        w = self.winner()
        if w:
            return await self._end(interaction, f"🏆 الفائز: {(self.p1 if w == 1 else self.p2).mention}!")
        if 0 not in self.board:
            return await self._end(interaction, "🤝 تعادل!")
        self.current = self.p2 if self.current.id == self.p1.id else self.p1
        if self.vs_bot and self.current.id == self.p2.id:
            self._mark(self._bot_move(), 2)
            w = self.winner()
            if w:
                return await self._end(interaction, f"🏆 الفائز: {self.p2.mention}!")
            if 0 not in self.board:
                return await self._end(interaction, "🤝 تعادل!")
            self.current = self.p1
        await interaction.response.edit_message(content=self.status(), view=self)


class RPSView(discord.ui.View):
    def __init__(self, player):
        super().__init__(timeout=45)
        self.player = player

    async def interaction_check(self, interaction):
        if interaction.user.id != self.player.id:
            await interaction.response.send_message("هذه اللعبة ليست لك.", ephemeral=True)
            return False
        return True

    async def _play(self, interaction, choice):
        opts = {"rock": "🪨 حجر", "paper": "📄 ورقة", "scissors": "✂️ مقص"}
        bot_choice = random.choice(list(opts))
        wins = {("rock", "scissors"), ("paper", "rock"), ("scissors", "paper")}
        if choice == bot_choice:
            res, color = "🤝 تعادل!", WARN_COLOR
        elif (choice, bot_choice) in wins:
            res, color = "🎉 فزت!", OK_COLOR
        else:
            res, color = "💀 خسرت!", ERR_COLOR
        for c in self.children:
            c.disabled = True
        e = make_embed(res, f"أنت: {opts[choice]}\nالبوت: {opts[bot_choice]}", color)
        await interaction.response.edit_message(embed=e, view=self)
        self.stop()

    @discord.ui.button(label="حجر", emoji="🪨", style=discord.ButtonStyle.secondary)
    async def rock(self, interaction, button):
        await self._play(interaction, "rock")

    @discord.ui.button(label="ورقة", emoji="📄", style=discord.ButtonStyle.secondary)
    async def paper(self, interaction, button):
        await self._play(interaction, "paper")

    @discord.ui.button(label="مقص", emoji="✂️", style=discord.ButtonStyle.secondary)
    async def scissors(self, interaction, button):
        await self._play(interaction, "scissors")


class Connect4Button(discord.ui.Button):
    def __init__(self, col: int):
        super().__init__(style=discord.ButtonStyle.primary, label=str(col + 1), row=col // 4)
        self.col = col

    async def callback(self, interaction):
        v: "Connect4View" = self.view
        if interaction.user.id != v.current.id:
            return await interaction.response.send_message("ليس دورك!", ephemeral=True)
        await v.drop(interaction, self.col)


class Connect4View(discord.ui.View):
    ICONS = {0: "⚪", 1: "🔴", 2: "🟡"}

    def __init__(self, p1, p2):
        super().__init__(timeout=300)
        self.p1, self.p2 = p1, p2
        self.current = p1
        self.grid = [[0] * 7 for _ in range(6)]
        for c in range(7):
            self.add_item(Connect4Button(c))

    def render(self):
        rows = ["".join(self.ICONS[c] for c in r) for r in self.grid]
        return "1️⃣2️⃣3️⃣4️⃣5️⃣6️⃣7️⃣\n" + "\n".join(rows)

    def header(self):
        return f"🔴 {self.p1.mention} ⚔️ 🟡 {self.p2.mention}\nالدور: {self.current.mention}\n\n{self.render()}"

    def _check(self, r, c, who):
        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            count = 1
            for sign in (1, -1):
                rr, cc = r + dr * sign, c + dc * sign
                while 0 <= rr < 6 and 0 <= cc < 7 and self.grid[rr][cc] == who:
                    count += 1
                    rr += dr * sign
                    cc += dc * sign
            if count >= 4:
                return True
        return False

    async def drop(self, interaction, col):
        who = 1 if self.current.id == self.p1.id else 2
        for r in range(5, -1, -1):
            if self.grid[r][col] == 0:
                self.grid[r][col] = who
                break
        else:
            return await interaction.response.send_message("هذا العمود ممتلئ!", ephemeral=True)
        if self._check(r, col, who):
            for c in self.children:
                c.disabled = True
            await interaction.response.edit_message(content=f"🏆 الفائز: {self.current.mention}!\n\n{self.render()}", view=self)
            return self.stop()
        if all(self.grid[0][c] for c in range(7)):
            for c in self.children:
                c.disabled = True
            await interaction.response.edit_message(content=f"🤝 تعادل!\n\n{self.render()}", view=self)
            return self.stop()
        self.current = self.p2 if self.current.id == self.p1.id else self.p1
        await interaction.response.edit_message(content=self.header(), view=self)


TRIVIA = [
    ("ما هي عاصمة اليابان؟", ["طوكيو", "كيوتو", "أوساكا", "سابورو"], 0),
    ("كم عدد كواكب المجموعة الشمسية؟", ["7", "8", "9", "10"], 1),
    ("ما هو أكبر محيط في العالم؟", ["الأطلسي", "الهندي", "الهادئ", "المتجمد"], 2),
    ("من مخترع المصباح الكهربائي؟", ["نيوتن", "إديسون", "تسلا", "أينشتاين"], 1),
    ("ما هو أسرع حيوان بري؟", ["الأسد", "الفهد", "النمر", "الحصان"], 1),
    ("كم عدد أضلاع المسدس؟", ["5", "6", "7", "8"], 1),
    ("ما هي عاصمة السعودية؟", ["جدة", "مكة", "الرياض", "الدمام"], 2),
    ("ما هو العنصر الكيميائي للذهب؟", ["Ag", "Au", "Fe", "Go"], 1),
    ("ما أطول نهر في العالم؟", ["النيل", "الأمازون", "الفرات", "اليانغتسي"], 0),
    ("في أي عام هبط الإنسان على القمر؟", ["1965", "1969", "1972", "1975"], 1),
    ("كم عدد ألوان قوس قزح؟", ["5", "6", "7", "8"], 2),
    ("ما هي أكبر دولة في العالم مساحة؟", ["الصين", "كندا", "أمريكا", "روسيا"], 3),
    ("ما هي لغة البرمجة التي تحمل اسم ثعبان؟", ["Java", "Python", "Ruby", "Swift"], 1),
    ("أي كوكب يُعرف بالكوكب الأحمر؟", ["الزهرة", "المريخ", "عطارد", "زحل"], 1),
    ("كم يساوي 12 × 12؟", ["124", "144", "154", "164"], 1),
    ("ما هو أكبر عضو في جسم الإنسان؟", ["الكبد", "الرئة", "الجلد", "القلب"], 2),
    ("ما هي عاصمة مصر؟", ["الإسكندرية", "القاهرة", "الجيزة", "أسوان"], 1),
    ("كم عدد القارات؟", ["5", "6", "7", "8"], 2),
    ("ما هو الغاز الذي نتنفسه ليبقينا أحياء؟", ["نيتروجين", "أكسجين", "هيدروجين", "هيليوم"], 1),
    ("أي حيوان يُلقب بملك الغابة؟", ["النمر", "الفيل", "الأسد", "الذئب"], 2),
    ("ما هي عملة اليابان؟", ["اليوان", "الوون", "الين", "الدولار"], 2),
    ("كم عدد لاعبي فريق كرة القدم داخل الملعب؟", ["9", "10", "11", "12"], 2),
    ("ما هي أصغر دولة في العالم؟", ["موناكو", "الفاتيكان", "مالطا", "سان مارينو"], 1),
    ("من رسم لوحة الموناليزا؟", ["بيكاسو", "دافنشي", "فان غوخ", "مايكل أنجلو"], 1),
]

HANGMAN_WORDS = ["ديسكورد", "برمجة", "حاسوب", "مكتبة", "سيارة", "طائرة", "مدرسة", "شجرة", "قمر", "صحراء", "بحيرة", "جامعة", "كتاب", "مفتاح", "هاتف"]
HANGMAN_STAGES = ["😀", "🙂", "😐", "😟", "😨", "😱", "💀"]


class TriviaView(discord.ui.View):
    def __init__(self, bot, author, q):
        super().__init__(timeout=20)
        self.bot, self.author, self.q = bot, author, q
        self.message: Optional[discord.Message] = None
        self.answered = False
        for i, opt in enumerate(q[1]):
            b = discord.ui.Button(label=opt, style=discord.ButtonStyle.secondary, row=i // 2)
            b.callback = self._make_cb(i)
            self.add_item(b)

    def _make_cb(self, idx):
        async def cb(interaction: discord.Interaction):
            if interaction.user.id != self.author.id:
                return await interaction.response.send_message("هذا السؤال لغيرك!", ephemeral=True)
            self.answered = True
            correct = idx == self.q[2]
            for i, c in enumerate(self.children):
                c.disabled = True
                c.style = discord.ButtonStyle.success if i == self.q[2] else (discord.ButtonStyle.danger if i == idx else discord.ButtonStyle.secondary)
            if correct and interaction.guild:
                eco_add(self.bot.db, interaction.guild.id, interaction.user.id, wallet=100)
            e = make_embed("✅ إجابة صحيحة! (+100 " + CURRENCY + ")" if correct else f"❌ خطأ! الإجابة: {self.q[1][self.q[2]]}", color=OK_COLOR if correct else ERR_COLOR)
            await interaction.response.edit_message(embed=e, view=self)
            self.stop()
        return cb

    async def on_timeout(self):
        if not self.answered and self.message:
            for c in self.children:
                c.disabled = True
            try:
                await self.message.edit(embed=err_embed(f"⌛ انتهى الوقت! الإجابة: {self.q[1][self.q[2]]}"), view=self)
            except discord.HTTPException:
                pass


@register
class Games(commands.Cog):
    """ألعاب جماعية وفردية"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    @hybrid_command(name="tictactoe", aliases=["ttt", "اكس_او"], description="لعبة إكس أو (ضد عضو أو البوت)")
    @commands.guild_only()
    async def tictactoe(self, ctx, opponent: Optional[discord.Member] = None):
        if opponent is None or opponent.bot:
            opponent, vs_bot = ctx.guild.me, True
        else:
            vs_bot = False
            if opponent.id == ctx.author.id:
                return await reply_err(ctx, "لا يمكنك اللعب ضد نفسك.")
        view = TicTacToeView(ctx.author, opponent, vs_bot)
        await ctx.send(content=view.status(), view=view)

    @hybrid_command(name="connect4", aliases=["c4", "اربعة"], description="لعبة أربعة في صف ضد عضو")
    @commands.guild_only()
    async def connect4(self, ctx, opponent: discord.Member):
        if opponent.bot or opponent.id == ctx.author.id:
            return await reply_err(ctx, "اختر عضواً حقيقياً آخر.")
        view = Connect4View(ctx.author, opponent)
        await ctx.send(content=view.header(), view=view)

    @hybrid_command(name="rps", aliases=["حجرة", "حجر_ورقة"], description="حجر ورقة مقص ضد البوت")
    async def rps(self, ctx):
        await ctx.send(embed=make_embed("✂️ حجر ورقة مقص", "اختر حركتك:"), view=RPSView(ctx.author))

    @hybrid_command(name="trivia", aliases=["سؤال", "مسابقة"], description="سؤال ثقافي واربح 100 عملة")
    async def trivia(self, ctx):
        q = random.choice(TRIVIA)
        view = TriviaView(self.bot, ctx.author, q)
        view.message = await ctx.send(embed=make_embed("🧠 سؤال ثقافي", f"**{q[0]}**\n\nلديك 20 ثانية!", INFO_COLOR), view=view)

    @commands.command(name="guess", aliases=["خمن"], help="خمن رقماً بين 1 و 100")
    async def guess(self, ctx):
        number, tries = random.randint(1, 100), 7
        await ctx.send(embed=info_embed(f"فكرت برقم بين **1 و 100**. لديك **{tries}** محاولات! اكتب رقمك.", "🔢 خمن الرقم"))

        def check(m):
            return m.author.id == ctx.author.id and m.channel.id == ctx.channel.id and m.content.isdigit()

        while tries:
            try:
                m = await self.bot.wait_for("message", check=check, timeout=40)
            except asyncio.TimeoutError:
                return await ctx.send(embed=err_embed(f"انتهى الوقت! الرقم كان **{number}**"))
            g = int(m.content)
            tries -= 1
            if g == number:
                if ctx.guild:
                    eco_add(self.bot.db, ctx.guild.id, ctx.author.id, wallet=50 + tries * 20)
                return await ctx.send(embed=ok_embed(f"🎉 صح! الرقم **{number}** (ربحت {50 + tries * 20} {CURRENCY})"))
            await ctx.send(("⬆️ أعلى!" if g < number else "⬇️ أقل!") + f" (المتبقي {tries})")
        await ctx.send(embed=err_embed(f"خسرت! الرقم كان **{number}**"))

    @commands.command(name="hangman", aliases=["اعدام"], help="لعبة تخمين الكلمة")
    async def hangman(self, ctx):
        word = random.choice(HANGMAN_WORDS)
        guessed, wrong = set(), 0

        def display():
            return " ".join(c if c in guessed else "▫️" for c in word)

        msg = await ctx.send(embed=info_embed(f"{HANGMAN_STAGES[0]}\n\n{display()}\n\nأرسل حرفاً واحداً!", "🔤 المشنقة"))

        def check(m):
            return m.author.id == ctx.author.id and m.channel.id == ctx.channel.id and len(m.content) == 1

        while wrong < 6:
            try:
                m = await self.bot.wait_for("message", check=check, timeout=45)
            except asyncio.TimeoutError:
                return await ctx.send(embed=err_embed(f"انتهى الوقت! الكلمة: **{word}**"))
            ch = m.content
            if ch in guessed:
                continue
            guessed.add(ch)
            if ch not in word:
                wrong += 1
            if all(c in guessed for c in word):
                return await ctx.send(embed=ok_embed(f"🎉 فزت! الكلمة: **{word}**"))
            await msg.edit(embed=info_embed(f"{HANGMAN_STAGES[wrong]}\n\n{display()}\n\nأخطاء: {wrong}/6 • جرّبت: {' '.join(guessed)}", "🔤 المشنقة"))
        await ctx.send(embed=err_embed(f"💀 خسرت! الكلمة: **{word}**"))

    @commands.command(name="math", aliases=["حساب_سريع"], help="سؤال حسابي سريع")
    async def math_quiz(self, ctx):
        a, b = random.randint(5, 60), random.randint(5, 60)
        op = random.choice(["+", "-", "*"])
        ans = eval(f"{a}{op}{b}")
        await ctx.send(embed=info_embed(f"احسب: **{a} {op.replace('*', '×')} {b}** ؟\nلديك 15 ثانية!", "🧮 رياضيات"))
        try:
            m = await self.bot.wait_for("message", timeout=15, check=lambda m: m.channel.id == ctx.channel.id and not m.author.bot and m.content.lstrip("-").isdigit() and int(m.content) == ans)
            if ctx.guild:
                eco_add(self.bot.db, ctx.guild.id, m.author.id, wallet=50)
            await ctx.send(embed=ok_embed(f"{m.author.mention} أجاب أولاً! الجواب **{ans}** (+50 {CURRENCY})"))
        except asyncio.TimeoutError:
            await ctx.send(embed=err_embed(f"انتهى الوقت! الجواب: **{ans}**"))

    @commands.command(name="typing", aliases=["كتابة"], help="سباق الكتابة السريعة")
    async def typing_race(self, ctx):
        words = ["البرمجة ممتعة جداً", "ديسكورد افضل منصة", "السرعة هي سر الفوز", "اكتب هذه الجملة بسرعة", "الصبر مفتاح الفرج"]
        sentence = random.choice(words)
        await ctx.send(embed=info_embed(f"اكتب الجملة التالية بأسرع ما يمكن:\n\n**`{sentence}`**", "⌨️ سباق الكتابة"))
        start = time.time()
        try:
            m = await self.bot.wait_for("message", timeout=30, check=lambda m: m.channel.id == ctx.channel.id and not m.author.bot and m.content.strip() == sentence)
            t = time.time() - start
            await ctx.send(embed=ok_embed(f"{m.author.mention} فاز في **{t:.2f}** ثانية! ⚡"))
        except asyncio.TimeoutError:
            await ctx.send(embed=err_embed("لم يكتبها أحد في الوقت المحدد."))

    @commands.command(name="scramble", aliases=["رتب"], help="رتب الحروف المبعثرة")
    async def scramble(self, ctx):
        word = random.choice(HANGMAN_WORDS)
        letters = list(word)
        for _ in range(10):
            random.shuffle(letters)
            if "".join(letters) != word:
                break
        await ctx.send(embed=info_embed(f"رتب الحروف: **{' '.join(letters)}**\nلديك 25 ثانية!", "🔀 ترتيب الحروف"))
        try:
            m = await self.bot.wait_for("message", timeout=25, check=lambda m: m.channel.id == ctx.channel.id and not m.author.bot and m.content.strip() == word)
            if ctx.guild:
                eco_add(self.bot.db, ctx.guild.id, m.author.id, wallet=60)
            await ctx.send(embed=ok_embed(f"{m.author.mention} صح! الكلمة **{word}** (+60 {CURRENCY})"))
        except asyncio.TimeoutError:
            await ctx.send(embed=err_embed(f"انتهى الوقت! الكلمة: **{word}**"))


# ═══════════════════════════════════════════════════════════════════════
#                              قسم الترفيه
# ═══════════════════════════════════════════════════════════════════════
EIGHT_BALL = ["نعم بالتأكيد ✅", "أكيد 100% 💯", "على الأغلب نعم 👍", "ممكن 🤔", "اسأل لاحقاً ⏳", "لا أظن 😕", "لا ❌", "مستحيل 🚫", "الإجابات غامضة 🔮"]
JOKES = [
    "ليش الكمبيوتر ما يحب الحر؟ عشان عنده Windows مفتوحة 😂",
    "واحد غبي راح للدكتور قاله: كل يوم أشوف الدنيا مقلوبة. قاله الدكتور: انت من الصبح كذا؟ قال: لا بس لما أصحى 😴",
    "مبرمج دخل مطعم، قالوا له وش تبغى؟ قال: أبغى ; في آخر الطلب 🍔",
    "ليش المبرمجين يخلطون بين الهالوين والكريسماس؟ لأن Oct 31 == Dec 25 🎃",
    "قال لي صديقي: عندي مشكلة بالواي فاي. قلت له: اتصل بنفسك أولاً 📶",
]
ROASTS = ["شكلك تكتب كودك بدون ما تحفظه 😂", "أنت مثل Ctrl+Z، دائماً تتراجع!", "نشاطك أقل من شحن جوال 1%", "حتى الواي فاي أسرع منك في الرد"]
COMPLIMENTS = ["أنت إنسان رائع ✨", "وجودك يضيف جمالاً للسيرفر 🌹", "ذكاؤك مبهر 🧠", "أنت أسطورة بكل معنى الكلمة 👑", "ابتسامتك تنير المكان 😊"]
FACTS = ["الأخطبوط لديه 3 قلوب 🐙", "العسل لا يفسد أبداً 🍯", "القلب الأزرق للحوت أكبر من سيارة 🐋", "الموز مشع قليلاً 🍌", "الضوء يستغرق 8 دقائق من الشمس إلى الأرض ☀️", "في الفضاء لا يمكنك سماع الصوت 🚀"]


@register
class Fun(commands.Cog):
    """أوامر ترفيهية ممتعة"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    @hybrid_command(name="8ball", aliases=["كرة", "سؤال_الكرة"], description="اسأل الكرة السحرية")
    async def eightball(self, ctx, *, question: str):
        await ctx.send(embed=make_embed("🎱 الكرة السحرية", f"**السؤال:** {truncate(question, 200)}\n**الجواب:** {random.choice(EIGHT_BALL)}"))

    @commands.command(name="dice", aliases=["نرد"], help="رمي النرد: dice 2d6")
    async def dice(self, ctx, spec: str = "1d6"):
        m = re.fullmatch(r"(\d{1,2})d(\d{1,4})", spec.lower())
        if not m:
            return await reply_err(ctx, "الصيغة: `dice 2d6`")
        n, sides = int(m[1]), int(m[2])
        rolls = [random.randint(1, sides) for _ in range(n)]
        await ctx.send(embed=info_embed(f"🎲 {', '.join(map(str, rolls))}\nالمجموع: **{sum(rolls)}**", f"رمي {spec}"))

    @commands.command(name="flip", aliases=["عملة"], help="رمي عملة")
    async def flip(self, ctx):
        await ctx.send(embed=info_embed(random.choice(["🪙 **وجه**", "📀 **كتابة**"]), "رمي العملة"))

    @commands.command(name="choose", aliases=["اختار"], help="اختر بين خيارات مفصولة بـ |")
    async def choose(self, ctx, *, options: str):
        opts = [o.strip() for o in re.split(r"[|،,]", options) if o.strip()]
        if len(opts) < 2:
            return await reply_err(ctx, "اكتب خيارين على الأقل مفصولة بـ `|`")
        await ctx.send(embed=ok_embed(f"اخترت لك: **{random.choice(opts)}**"))

    @commands.command(name="rate", aliases=["قيم"], help="قيّم أي شيء")
    async def rate(self, ctx, *, thing: str):
        score = int(hashlib.md5(thing.lower().encode()).hexdigest(), 16) % 11
        await ctx.send(embed=info_embed(f"أقيّم **{truncate(thing, 100)}** بـ **{score}/10** {'⭐' * score}"))

    @commands.command(name="ship", aliases=["حب"], help="نسبة الحب بين شخصين")
    async def ship(self, ctx, a: discord.Member, b: Optional[discord.Member] = None):
        b = b or ctx.author
        pct = (a.id + b.id) % 101
        await ctx.send(embed=make_embed("💘 مقياس الحب", f"{a.mention} ❤️ {b.mention}\n{progress_bar(pct, 100, 15)} **{pct}%**", 0xFF69B4))

    @commands.command(name="iq", aliases=["ذكاء"], help="قياس ذكائك")
    async def iq(self, ctx, member: Optional[discord.Member] = None):
        member = member or ctx.author
        await ctx.send(embed=info_embed(f"🧠 ذكاء {member.mention} هو **{(member.id % 100) + 70}**"))

    @commands.command(name="hug", aliases=["حضن"], help="عانق عضواً")
    async def hug(self, ctx, member: discord.Member):
        await ctx.send(embed=make_embed(None, f"🤗 {ctx.author.mention} عانق {member.mention} بقوة!", 0xFF69B4))

    @commands.command(name="slap", aliases=["كف"], help="اضرب عضواً بكف")
    async def slap(self, ctx, member: discord.Member):
        await ctx.send(embed=make_embed(None, f"👋 {ctx.author.mention} صفع {member.mention}!", ERR_COLOR))

    @commands.command(name="kiss", aliases=["بوسة"], help="قبّل عضواً")
    async def kiss(self, ctx, member: discord.Member):
        await ctx.send(embed=make_embed(None, f"😘 {ctx.author.mention} بوّس {member.mention}!", 0xFF69B4))

    @commands.command(name="pat", aliases=["ربت"], help="ربّت على عضو")
    async def pat(self, ctx, member: discord.Member):
        await ctx.send(embed=make_embed(None, f"🫳 {ctx.author.mention} ربّت على رأس {member.mention}", INFO_COLOR))

    @commands.command(name="joke", aliases=["نكتة"], help="نكتة عشوائية")
    async def joke(self, ctx):
        await ctx.send(embed=make_embed("😂 نكتة", random.choice(JOKES), WARN_COLOR))

    @commands.command(name="roast", aliases=["تحطيم"], help="تحطيم لطيف لعضو")
    async def roast(self, ctx, member: Optional[discord.Member] = None):
        member = member or ctx.author
        await ctx.send(f"{member.mention} {random.choice(ROASTS)}")

    @commands.command(name="compliment", aliases=["مدح"], help="مدح عضو")
    async def compliment(self, ctx, member: Optional[discord.Member] = None):
        member = member or ctx.author
        await ctx.send(f"{member.mention} {random.choice(COMPLIMENTS)}")

    @commands.command(name="fact", aliases=["معلومة"], help="معلومة عشوائية")
    async def fact(self, ctx):
        await ctx.send(embed=make_embed("📚 هل تعلم؟", random.choice(FACTS), INFO_COLOR))

    @commands.command(name="reverse", aliases=["اعكس"], help="عكس النص")
    async def reverse(self, ctx, *, text: str):
        await ctx.send(truncate(text[::-1], 1900), allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="mock", help="تحويل النص لأحرف متناوبة")
    async def mock(self, ctx, *, text: str):
        out = "".join(c.upper() if i % 2 else c.lower() for i, c in enumerate(text))
        await ctx.send(truncate(out, 1900), allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="clap", help="ضع 👏 بين الكلمات")
    async def clap(self, ctx, *, text: str):
        await ctx.send(truncate(" 👏 ".join(text.split()), 1900), allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="emojify", aliases=["ايموجي"], help="تحويل النص لإيموجي")
    async def emojify(self, ctx, *, text: str):
        out = []
        digits = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
        for c in text.lower():
            if c.isascii() and c.isalpha():
                out.append(f":regional_indicator_{c}:")
            elif c.isdigit():
                out.append(f":{digits[int(c)]}:")
            elif c == " ":
                out.append("   ")
            else:
                out.append(c)
        await ctx.send(truncate("".join(out), 1900))

    @commands.command(name="vaporwave", aliases=["واسع"], help="تباعد الحروف")
    async def vaporwave(self, ctx, *, text: str):
        await ctx.send(truncate(" ".join(text), 1900), allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="password", aliases=["باسورد"], help="توليد كلمة مرور قوية (ترسل لك بالخاص)")
    async def password(self, ctx, length: commands.Range[int, 8, 64] = 16):
        chars = string.ascii_letters + string.digits + "!@#$%^&*-_"
        pw = "".join(random.SystemRandom().choice(chars) for _ in range(length))
        if await try_dm(ctx.author, embed=info_embed(f"||`{pw}`||", "🔐 كلمة المرور")):
            await ctx.send(embed=ok_embed("أرسلتها لك في الخاص."))
        else:
            await reply_err(ctx, "فعّل رسائل الخاص أولاً.")

    @commands.command(name="meme", aliases=["ميم"], help="ميم عشوائي")
    async def meme(self, ctx):
        try:
            async with self.bot.session.get("https://meme-api.com/gimme", timeout=aiohttp.ClientTimeout(total=10)) as r:
                data = await r.json()
            e = make_embed(truncate(data["title"], 250), color=WARN_COLOR)
            e.set_image(url=data["url"])
            e.set_footer(text=f"r/{data['subreddit']} • 👍 {data['ups']}")
            await ctx.send(embed=e)
        except Exception:
            await reply_err(ctx, "تعذر جلب ميم الآن.")

    @commands.command(name="cat", aliases=["قطة"], help="صورة قطة")
    async def cat(self, ctx):
        try:
            async with self.bot.session.get("https://api.thecatapi.com/v1/images/search", timeout=aiohttp.ClientTimeout(total=10)) as r:
                data = await r.json()
            e = make_embed("🐱 قطة", color=INFO_COLOR)
            e.set_image(url=data[0]["url"])
            await ctx.send(embed=e)
        except Exception:
            await reply_err(ctx, "تعذر جلب الصورة.")

    @commands.command(name="dog", aliases=["كلب"], help="صورة كلب")
    async def dog(self, ctx):
        try:
            async with self.bot.session.get("https://dog.ceo/api/breeds/image/random", timeout=aiohttp.ClientTimeout(total=10)) as r:
                data = await r.json()
            e = make_embed("🐶 كلب", color=INFO_COLOR)
            e.set_image(url=data["message"])
            await ctx.send(embed=e)
        except Exception:
            await reply_err(ctx, "تعذر جلب الصورة.")


# ═══════════════════════════════════════════════════════════════════════
#                              قسم الأدوات
# ═══════════════════════════════════════════════════════════════════════
_ALLOWED_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}
_ALLOWED_FUNCS = {"sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan, "log": math.log, "abs": abs, "round": round, "floor": math.floor, "ceil": math.ceil}
_ALLOWED_NAMES = {"pi": math.pi, "e": math.e}


def safe_eval(expr: str):
    """حاسبة آمنة بدون eval مباشر."""
    def _ev(node):
        if isinstance(node, ast.Expression):
            return _ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.Name) and node.id in _ALLOWED_NAMES:
            return _ALLOWED_NAMES[node.id]
        if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_OPS:
            left, right = _ev(node.left), _ev(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 1000:
                raise ValueError("الأس كبير جداً")
            return _ALLOWED_OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_OPS:
            return _ALLOWED_OPS[type(node.op)](_ev(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _ALLOWED_FUNCS:
            return _ALLOWED_FUNCS[node.func.id](*[_ev(a) for a in node.args])
        raise ValueError("تعبير غير مسموح")

    return _ev(ast.parse(expr.replace("^", "**").replace("×", "*").replace("÷", "/"), mode="eval"))


@register
class Utility(commands.Cog):
    """أدوات ومعلومات مفيدة"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.remind_loop.start()

    def cog_unload(self):
        self.remind_loop.cancel()

    # ---------- معلومات البوت ----------
    @hybrid_command(name="ping", aliases=["بنق", "سرعة"], description="سرعة اتصال البوت")
    async def ping(self, ctx):
        start = time.perf_counter()
        msg = await ctx.send(embed=info_embed("🏓 جاري القياس..."))
        api = (time.perf_counter() - start) * 1000
        e = make_embed("🏓 Pong!", color=OK_COLOR)
        e.add_field(name="WebSocket", value=f"`{self.bot.latency * 1000:.0f}ms`")
        e.add_field(name="API", value=f"`{api:.0f}ms`")
        await msg.edit(embed=e)

    @hybrid_command(name="uptime", aliases=["مدة_التشغيل"], description="مدة تشغيل البوت")
    async def uptime(self, ctx):
        await ctx.send(embed=info_embed(f"⏱️ يعمل منذ **{fmt_duration(time.time() - self.bot.start_time)}**"))

    @hybrid_command(name="botinfo", aliases=["بوت", "about"], description="معلومات عن البوت")
    async def botinfo(self, ctx):
        b = self.bot
        users = sum(g.member_count or 0 for g in b.guilds)
        e = make_embed(f"🤖 {BOT_NAME}", f"بوت متعدد الوظائف يغنيك عن كل البوتات.", EMBED_COLOR)
        e.set_thumbnail(url=b.user.display_avatar.url)
        e.add_field(name="السيرفرات", value=fmt_num(len(b.guilds)))
        e.add_field(name="الأعضاء", value=fmt_num(users))
        e.add_field(name="الأوامر", value=str(len(set(c.qualified_name for c in b.walk_commands()))))
        e.add_field(name="الإصدار", value=f"v{VERSION}")
        e.add_field(name="Python", value=platform.python_version())
        e.add_field(name="discord.py", value=discord.__version__)
        e.add_field(name="مدة التشغيل", value=fmt_duration(time.time() - b.start_time), inline=False)
        await ctx.send(embed=e)

    @hybrid_command(name="stats", aliases=["احصائيات"], description="أكثر الأوامر استخداماً")
    async def stats(self, ctx):
        rows = self.bot.db.all("SELECT * FROM command_stats ORDER BY uses DESC LIMIT 15")
        lines = [f"`{i}.` **{r['name']}** — {fmt_num(r['uses'])}" for i, r in enumerate(rows, 1)]
        await ctx.send(embed=info_embed("\n".join(lines) or "لا توجد إحصائيات بعد.", "📈 أكثر الأوامر استخداماً"))

    @hybrid_command(name="invite", aliases=["دعوة"], description="رابط دعوة البوت")
    async def invite(self, ctx):
        url = discord.utils.oauth_url(self.bot.user.id, permissions=discord.Permissions(administrator=True), scopes=("bot", "applications.commands"))
        await ctx.send(embed=info_embed(f"[اضغط هنا لدعوة البوت]({url})", "📨 دعوة البوت"))

    # ---------- معلومات السيرفر والأعضاء ----------
    @hybrid_command(name="serverinfo", aliases=["سيرفر", "si"], description="معلومات السيرفر")
    @commands.guild_only()
    async def serverinfo(self, ctx):
        g = ctx.guild
        humans = sum(not m.bot for m in g.members)
        e = make_embed(f"🏰 {g.name}", g.description or "", EMBED_COLOR)
        if g.icon:
            e.set_thumbnail(url=g.icon.url)
        if g.banner:
            e.set_image(url=g.banner.url)
        e.add_field(name="👑 المالك", value=f"<@{g.owner_id}>")
        e.add_field(name="🆔 الآيدي", value=f"`{g.id}`")
        e.add_field(name="📅 أُنشئ", value=dt_fmt(g.created_at, "D"))
        e.add_field(name="👥 الأعضاء", value=f"{g.member_count} (👤 {humans} | 🤖 {g.member_count - humans})")
        e.add_field(name="💬 الرومات", value=f"نصي {len(g.text_channels)} | صوتي {len(g.voice_channels)} | فئات {len(g.categories)}")
        e.add_field(name="🎭 الرتب", value=str(len(g.roles)))
        e.add_field(name="😀 الإيموجي", value=f"{len(g.emojis)}/{g.emoji_limit}")
        e.add_field(name="💎 البوست", value=f"مستوى {g.premium_tier} ({g.premium_subscription_count})")
        e.add_field(name="🔒 التحقق", value=str(g.verification_level).title())
        await ctx.send(embed=e)

    @hybrid_command(name="userinfo", aliases=["user", "عضو", "ui", "whois"], description="معلومات عن عضو")
    async def userinfo(self, ctx, member: Optional[discord.Member] = None):
        m = member or ctx.author
        e = make_embed(f"👤 {m}", color=m.color.value or EMBED_COLOR)
        e.set_thumbnail(url=m.display_avatar.url)
        e.add_field(name="🆔 الآيدي", value=f"`{m.id}`")
        e.add_field(name="📛 الاسم الظاهر", value=m.display_name)
        e.add_field(name="🤖 بوت؟", value="نعم" if m.bot else "لا")
        e.add_field(name="📅 أنشأ الحساب", value=dt_fmt(m.created_at, "D") + "\n" + dt_fmt(m.created_at))
        if m.joined_at:
            e.add_field(name="📥 دخل السيرفر", value=dt_fmt(m.joined_at, "D") + "\n" + dt_fmt(m.joined_at))
        e.add_field(name="🏅 أعلى رتبة", value=m.top_role.mention)
        roles = [r.mention for r in reversed(m.roles) if r != ctx.guild.default_role]
        e.add_field(name=f"🎭 الرتب ({len(roles)})", value=truncate(" ".join(roles) or "لا يوجد", 1000), inline=False)
        key = [n.replace("_", " ") for n, v in m.guild_permissions if v and n in ("administrator", "manage_guild", "manage_roles", "manage_channels", "kick_members", "ban_members", "manage_messages", "moderate_members")]
        if key:
            e.add_field(name="🔑 صلاحيات مهمة", value=", ".join(key), inline=False)
        await ctx.send(embed=e)

    @hybrid_command(name="avatar", aliases=["av", "افتار", "صورة"], description="عرض صورة عضو")
    async def avatar(self, ctx, user: Optional[discord.User] = None):
        user = user or ctx.author
        e = make_embed(f"🖼️ صورة {user.display_name}", color=EMBED_COLOR)
        e.set_image(url=user.display_avatar.with_size(1024).url)
        e.description = " • ".join(f"[{f}]({user.display_avatar.with_format(f).with_size(1024).url})" for f in ("png", "jpg", "webp"))
        await ctx.send(embed=e)

    @hybrid_command(name="banner", aliases=["بنر"], description="عرض بنر عضو")
    async def banner(self, ctx, user: Optional[discord.User] = None):
        user = await self.bot.fetch_user((user or ctx.author).id)
        if not user.banner:
            return await reply_err(ctx, "هذا العضو ليس لديه بنر.")
        e = make_embed(f"🎨 بنر {user.display_name}")
        e.set_image(url=user.banner.with_size(1024).url)
        await ctx.send(embed=e)

    @hybrid_command(name="servericon", aliases=["ايقونة"], description="صورة السيرفر")
    @commands.guild_only()
    async def servericon(self, ctx):
        if not ctx.guild.icon:
            return await reply_err(ctx, "السيرفر بدون أيقونة.")
        e = make_embed(f"🖼️ {ctx.guild.name}")
        e.set_image(url=ctx.guild.icon.with_size(1024).url)
        await ctx.send(embed=e)

    @hybrid_command(name="roleinfo", aliases=["رتبة"], description="معلومات عن رتبة")
    @commands.guild_only()
    async def roleinfo(self, ctx, role: discord.Role):
        e = make_embed(f"🎭 {role.name}", color=role.color.value or EMBED_COLOR)
        e.add_field(name="🆔", value=f"`{role.id}`")
        e.add_field(name="🎨 اللون", value=str(role.color))
        e.add_field(name="👥 الأعضاء", value=str(len(role.members)))
        e.add_field(name="📍 الترتيب", value=str(role.position))
        e.add_field(name="📅 أُنشئت", value=dt_fmt(role.created_at, "D"))
        e.add_field(name="ميزات", value=f"منشن: {'✅' if role.mentionable else '❌'} | منفصلة: {'✅' if role.hoist else '❌'}")
        await ctx.send(embed=e)

    @hybrid_command(name="channelinfo", aliases=["روم"], description="معلومات عن روم")
    @commands.guild_only()
    async def channelinfo(self, ctx, channel: Optional[discord.TextChannel] = None):
        c = channel or ctx.channel
        e = make_embed(f"💬 #{c.name}")
        e.add_field(name="🆔", value=f"`{c.id}`")
        e.add_field(name="📁 الفئة", value=c.category.name if c.category else "—")
        e.add_field(name="📅 أُنشئ", value=dt_fmt(c.created_at, "D"))
        e.add_field(name="🐢 بطيء", value=f"{c.slowmode_delay}s")
        e.add_field(name="🔞 NSFW", value="نعم" if c.is_nsfw() else "لا")
        e.add_field(name="📌 الموضوع", value=c.topic or "—", inline=False)
        await ctx.send(embed=e)

    @hybrid_command(name="membercount", aliases=["اعضاء"], description="عدد أعضاء السيرفر")
    @commands.guild_only()
    async def membercount(self, ctx):
        g = ctx.guild
        online = sum(m.status != discord.Status.offline for m in g.members)
        await ctx.send(embed=info_embed(f"👥 الإجمالي: **{g.member_count}**\n🟢 المتصلون: **{online}**\n🤖 البوتات: **{sum(m.bot for m in g.members)}**", "إحصائيات الأعضاء"))

    @hybrid_command(name="roles", aliases=["الرتب"], description="قائمة رتب السيرفر")
    @commands.guild_only()
    async def roles(self, ctx):
        lines = [f"{r.mention} — {len(r.members)}" for r in reversed(ctx.guild.roles) if r != ctx.guild.default_role]
        await paginate(ctx, build_pages(f"🎭 رتب {ctx.guild.name}", lines, 20))

    @hybrid_command(name="inrole", description="الأعضاء الذين يملكون رتبة")
    @commands.guild_only()
    async def inrole(self, ctx, role: discord.Role):
        lines = [f"• {m.mention}" for m in role.members]
        await paginate(ctx, build_pages(f"👥 أعضاء {role.name} ({len(lines)})", lines or ["لا يوجد."], 20))

    @hybrid_command(name="emojis", aliases=["ايموجيات"], description="إيموجيات السيرفر")
    @commands.guild_only()
    async def emojis(self, ctx):
        lines = [f"{e} `:{e.name}:`" for e in ctx.guild.emojis]
        await paginate(ctx, build_pages(f"😀 إيموجيات ({len(lines)})", lines or ["لا يوجد."], 20))

    @hybrid_command(name="stealemoji", description="نسخ إيموجي مخصص إلى سيرفرك")
    @commands.has_permissions(manage_expressions=True)
    @commands.bot_has_permissions(manage_expressions=True)
    @commands.guild_only()
    async def stealemoji(self, ctx, emoji: str, name: Optional[str] = None):
        m = re.match(r"<(a?):(\w+):(\d+)>", emoji)
        if not m:
            return await reply_err(ctx, "أرسل إيموجي مخصص.")
        url = f"https://cdn.discordapp.com/emojis/{m[3]}.{'gif' if m[1] else 'png'}"
        async with self.bot.session.get(url) as r:
            data = await r.read()
        new = await ctx.guild.create_custom_emoji(name=name or m[2], image=data)
        await reply_ok(ctx, f"تمت إضافة {new}")

    # ---------- أدوات ----------
    @hybrid_command(name="calc", aliases=["احسب", "حاسبة"], description="حاسبة رياضية")
    async def calc(self, ctx, *, expression: str):
        try:
            res = safe_eval(expression)
        except ZeroDivisionError:
            return await reply_err(ctx, "لا يمكن القسمة على صفر.")
        except Exception as exc:
            return await reply_err(ctx, f"تعبير غير صالح: {exc}")
        await ctx.send(embed=info_embed(f"`{truncate(expression, 100)}` = **{res}**", "🧮 الحاسبة"))

    @hybrid_command(name="say", aliases=["قول"], description="اجعل البوت يقول شيئاً")
    @commands.has_permissions(manage_messages=True)
    async def say(self, ctx, *, text: str):
        if ctx.interaction:
            await ctx.send("✅", ephemeral=True)
            await ctx.channel.send(text, allowed_mentions=discord.AllowedMentions.none())
        else:
            try:
                await ctx.message.delete()
            except discord.HTTPException:
                pass
            await ctx.send(text, allowed_mentions=discord.AllowedMentions.none())

    @hybrid_command(name="embed", aliases=["ايمبد"], description="إرسال إيمبد: العنوان | الوصف | اللون(hex)")
    @commands.has_permissions(manage_messages=True)
    async def embed(self, ctx, *, content: str):
        parts = [p.strip() for p in content.split("|")]
        color = EMBED_COLOR
        if len(parts) >= 3:
            try:
                color = int(parts[2].lstrip("#"), 16)
            except ValueError:
                pass
        e = make_embed(parts[0], parts[1] if len(parts) > 1 else None, color)
        if ctx.interaction:
            await ctx.send("✅", ephemeral=True)
            await ctx.channel.send(embed=e)
        else:
            try:
                await ctx.message.delete()
            except discord.HTTPException:
                pass
            await ctx.send(embed=e)

    @hybrid_command(name="poll", aliases=["تصويت"], description="تصويت: السؤال | خيار1 | خيار2 ...")
    @commands.guild_only()
    async def poll(self, ctx, *, content: str):
        parts = [p.strip() for p in content.split("|") if p.strip()]
        if len(parts) == 1:
            e = make_embed("📊 تصويت", f"**{parts[0]}**", INFO_COLOR)
            e.set_footer(text=f"بواسطة {ctx.author.display_name}")
            msg = await ctx.send(embed=e)
            for r in ("👍", "👎"):
                await msg.add_reaction(r)
            return
        if len(parts) > 11:
            return await reply_err(ctx, "الحد الأقصى 10 خيارات.")
        nums = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
        e = make_embed(f"📊 {parts[0]}", "\n".join(f"{nums[i]} {o}" for i, o in enumerate(parts[1:])), INFO_COLOR)
        e.set_footer(text=f"بواسطة {ctx.author.display_name}")
        msg = await ctx.send(embed=e)
        for i in range(len(parts) - 1):
            await msg.add_reaction(nums[i])

    @hybrid_command(name="color", aliases=["لون"], description="معاينة لون hex")
    async def color(self, ctx, hex_code: str):
        try:
            val = int(hex_code.lstrip("#"), 16)
            assert 0 <= val <= 0xFFFFFF
        except (ValueError, AssertionError):
            return await reply_err(ctx, "أرسل كود لون صحيح مثل `#ff0000`")
        e = make_embed(f"🎨 #{val:06X}", f"RGB: `{(val >> 16) & 255}, {(val >> 8) & 255}, {val & 255}`", val)
        e.set_thumbnail(url=f"https://singlecolorimage.com/get/{val:06x}/100x100")
        await ctx.send(embed=e)

    @hybrid_command(name="qr", description="إنشاء QR Code لنص أو رابط")
    async def qr(self, ctx, *, text: str):
        from urllib.parse import quote
        e = make_embed("📱 QR Code")
        e.set_image(url=f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={quote(text)}")
        await ctx.send(embed=e)

    @hybrid_command(name="base64", description="تشفير/فك تشفير base64")
    async def b64(self, ctx, mode: Literal["encode", "decode"], *, text: str):
        try:
            out = base64.b64encode(text.encode()).decode() if mode == "encode" else base64.b64decode(text.encode()).decode()
        except Exception:
            return await reply_err(ctx, "نص غير صالح للفك.")
        await ctx.send(embed=info_embed(f"```{truncate(out, 1900)}```", "🔐 base64"), allowed_mentions=discord.AllowedMentions.none())

    @hybrid_command(name="snowflake", description="تاريخ إنشاء أي آيدي ديسكورد")
    async def snowflake(self, ctx, id: str):
        if not id.isdigit():
            return await reply_err(ctx, "أرسل أرقاماً فقط.")
        d = discord.utils.snowflake_time(int(id))
        await ctx.send(embed=info_embed(f"{dt_fmt(d, 'F')}\n{dt_fmt(d)}", "❄️ Snowflake"))

    @hybrid_command(name="wiki", aliases=["ويكي"], description="بحث في ويكيبيديا العربية")
    async def wiki(self, ctx, *, query: str):
        await ctx.defer()
        from urllib.parse import quote
        try:
            async with self.bot.session.get(f"https://ar.wikipedia.org/api/rest_v1/page/summary/{quote(query)}", timeout=aiohttp.ClientTimeout(total=10)) as r:
                if r.status != 200:
                    return await reply_err(ctx, "لم أجد نتيجة.")
                d = await r.json()
            e = make_embed(d.get("title"), truncate(d.get("extract", ""), 1500), INFO_COLOR, url=d.get("content_urls", {}).get("desktop", {}).get("page"))
            if d.get("thumbnail"):
                e.set_thumbnail(url=d["thumbnail"]["source"])
            await ctx.send(embed=e)
        except Exception:
            await reply_err(ctx, "تعذر الاتصال بويكيبيديا.")

    @hybrid_command(name="weather", aliases=["طقس"], description="حالة الطقس لمدينة")
    async def weather(self, ctx, *, city: str):
        await ctx.defer()
        from urllib.parse import quote
        try:
            async with self.bot.session.get(f"https://wttr.in/{quote(city)}?format=j1&lang=ar", timeout=aiohttp.ClientTimeout(total=12)) as r:
                d = await r.json(content_type=None)
            c = d["current_condition"][0]
            area = d["nearest_area"][0]["areaName"][0]["value"]
            desc = (c.get("lang_ar") or c["weatherDesc"])[0]["value"]
            e = make_embed(f"🌤️ الطقس في {area}", desc, INFO_COLOR)
            e.add_field(name="🌡️ الحرارة", value=f"{c['temp_C']}°C (تُحس {c['FeelsLikeC']}°C)")
            e.add_field(name="💧 الرطوبة", value=f"{c['humidity']}%")
            e.add_field(name="💨 الرياح", value=f"{c['windspeedKmph']} كم/س")
            await ctx.send(embed=e)
        except Exception:
            await reply_err(ctx, "تعذر جلب الطقس لهذه المدينة.")

    @hybrid_command(name="setprefix", description="تغيير بريفكس البوت في السيرفر")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def setprefix(self, ctx, prefix: str):
        if len(prefix) > 5:
            return await reply_err(ctx, "البريفكس طويل (الحد 5 أحرف).")
        self.bot.db.set(ctx.guild.id, "prefix", prefix)
        await reply_ok(ctx, f"البريفكس الجديد: `{prefix}`")

    @hybrid_command(name="prefix", aliases=["بريفكس"], description="عرض بريفكس البوت")
    async def prefix(self, ctx):
        p = self.bot.db.get(ctx.guild.id, "prefix", DEFAULT_PREFIX) if ctx.guild else DEFAULT_PREFIX
        await ctx.send(embed=info_embed(f"البريفكس الحالي: `{p}`\nأو منشن البوت."))

    # ---------- AFK ----------
    @hybrid_command(name="afk", description="تفعيل وضع الغياب")
    @commands.guild_only()
    async def afk(self, ctx, *, reason: str = "غير متواجد"):
        self.bot.db.execute(
            "INSERT INTO afk(guild_id,user_id,reason,since) VALUES(?,?,?,?) ON CONFLICT(guild_id,user_id) DO UPDATE SET reason=excluded.reason, since=excluded.since",
            (ctx.guild.id, ctx.author.id, truncate(reason, 150), time.time()),
        )
        await reply_ok(ctx, f"{ctx.author.mention} أصبحت الآن AFK: {truncate(reason, 150)}")

    @commands.Cog.listener()
    async def on_message(self, m: discord.Message):
        if m.author.bot or m.guild is None:
            return
        row = self.bot.db.one("SELECT * FROM afk WHERE guild_id=? AND user_id=?", (m.guild.id, m.author.id))
        if row and not m.content.lower().startswith(("!afk", "afk")):
            self.bot.db.execute("DELETE FROM afk WHERE guild_id=? AND user_id=?", (m.guild.id, m.author.id))
            await m.channel.send(embed=ok_embed(f"أهلاً بعودتك {m.author.mention}! غبت **{fmt_duration(time.time() - row['since'])}**"), delete_after=8)
        for u in m.mentions[:5]:
            r = self.bot.db.one("SELECT * FROM afk WHERE guild_id=? AND user_id=?", (m.guild.id, u.id))
            if r and u.id != m.author.id:
                await m.channel.send(embed=warn_embed(f"**{u.display_name}** غير متواجد منذ {ts_fmt(r['since'])}: {r['reason']}"), delete_after=10)

    # ---------- التذكيرات ----------
    @hybrid_command(name="remind", aliases=["ذكرني", "تذكير"], description="ذكرني بعد مدة (مثال: 10m)")
    async def remind(self, ctx, duration: str, *, message: str):
        secs = parse_duration(duration)
        if not secs or secs < 10:
            return await reply_err(ctx, "مدة غير صحيحة. مثال: `10m` `2h` `1d`")
        self.bot.db.execute(
            "INSERT INTO reminders(user_id,channel_id,message,due) VALUES(?,?,?,?)",
            (ctx.author.id, ctx.channel.id, truncate(message, 500), time.time() + secs),
        )
        await reply_ok(ctx, f"سأذكّرك بعد **{fmt_duration(secs)}**: {truncate(message, 100)}")

    @hybrid_command(name="reminders", aliases=["تذكيراتي"], description="عرض تذكيراتك")
    async def reminders(self, ctx):
        rows = self.bot.db.all("SELECT * FROM reminders WHERE user_id=? ORDER BY due", (ctx.author.id,))
        lines = [f"**#{r['id']}** {ts_fmt(r['due'])} — {truncate(r['message'], 60)}" for r in rows]
        await ctx.send(embed=info_embed("\n".join(lines) or "لا توجد تذكيرات.", "⏰ تذكيراتك"))

    @hybrid_command(name="delremind", description="حذف تذكير برقمه")
    async def delremind(self, ctx, reminder_id: int):
        cur = self.bot.db.execute("DELETE FROM reminders WHERE id=? AND user_id=?", (reminder_id, ctx.author.id))
        await (reply_ok(ctx, "تم الحذف.") if cur.rowcount else reply_err(ctx, "لم أجد التذكير."))

    @tasks.loop(seconds=10)
    async def remind_loop(self):
        for r in self.bot.db.all("SELECT * FROM reminders WHERE due<=?", (time.time(),)):
            self.bot.db.execute("DELETE FROM reminders WHERE id=?", (r["id"],))
            e = make_embed("⏰ تذكير!", r["message"], WARN_COLOR)
            user = self.bot.get_user(r["user_id"])
            ch = self.bot.get_channel(r["channel_id"])
            try:
                if ch:
                    await ch.send(content=f"<@{r['user_id']}>", embed=e)
                elif user:
                    await user.send(embed=e)
            except discord.HTTPException:
                if user:
                    await try_dm(user, embed=e)

    @remind_loop.before_loop
    async def _before_remind(self):
        await self.bot.wait_until_ready()


@register
class Tags(commands.Cog):
    """أوامر مخصصة (Tags) وردود تلقائية"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    @commands.hybrid_group(name="tag", aliases=["t", "تاق"], description="الأوامر المخصصة", invoke_without_command=True, fallback="show")
    async def tag(self, ctx, *, name: str):
        row = self.bot.db.one("SELECT * FROM tags WHERE guild_id=? AND name=?", (ctx.guild.id, name.lower()))
        if not row:
            return await reply_err(ctx, "لم أجد هذا التاق.")
        self.bot.db.execute("UPDATE tags SET uses=uses+1 WHERE guild_id=? AND name=?", (ctx.guild.id, name.lower()))
        await ctx.send(row["content"], allowed_mentions=discord.AllowedMentions.none())

    @tag.command(name="create", aliases=["add"], description="إنشاء تاق جديد")
    @commands.has_permissions(manage_messages=True)
    async def tag_create(self, ctx, name: str, *, content: str):
        name = name.lower()
        if self.bot.db.one("SELECT 1 FROM tags WHERE guild_id=? AND name=?", (ctx.guild.id, name)):
            return await reply_err(ctx, "هذا الاسم موجود مسبقاً.")
        self.bot.db.execute("INSERT INTO tags(guild_id,name,content,author_id) VALUES(?,?,?,?)", (ctx.guild.id, name, content, ctx.author.id))
        await reply_ok(ctx, f"تم إنشاء التاق **{name}**")

    @tag.command(name="delete", aliases=["remove"], description="حذف تاق")
    @commands.has_permissions(manage_messages=True)
    async def tag_delete(self, ctx, *, name: str):
        cur = self.bot.db.execute("DELETE FROM tags WHERE guild_id=? AND name=?", (ctx.guild.id, name.lower()))
        await (reply_ok(ctx, "تم الحذف.") if cur.rowcount else reply_err(ctx, "غير موجود."))

    @tag.command(name="list", description="قائمة التاقات")
    async def tag_list(self, ctx):
        rows = self.bot.db.all("SELECT * FROM tags WHERE guild_id=? ORDER BY uses DESC", (ctx.guild.id,))
        lines = [f"• **{r['name']}** ({r['uses']} استخدام)" for r in rows]
        await paginate(ctx, build_pages("🏷️ التاقات", lines or ["لا توجد تاقات."], 15))

    @hybrid_command(name="autoresponder", aliases=["رد"], description="رد تلقائي: الكلمة | الرد (أعد الكلمة بدون رد للحذف)")
    @commands.has_permissions(manage_guild=True)
    async def autoresponder(self, ctx, *, content: str):
        if "|" in content:
            trig, resp = [x.strip() for x in content.split("|", 1)]
            self.bot.db.execute(
                "INSERT INTO autoresponders(guild_id,trigger,response) VALUES(?,?,?) ON CONFLICT(guild_id,trigger) DO UPDATE SET response=excluded.response",
                (ctx.guild.id, trig.lower(), resp),
            )
            await reply_ok(ctx, f"إذا كتب أحد **{trig}** سأرد عليه.")
        else:
            cur = self.bot.db.execute("DELETE FROM autoresponders WHERE guild_id=? AND trigger=?", (ctx.guild.id, content.strip().lower()))
            await (reply_ok(ctx, "تم حذف الرد.") if cur.rowcount else reply_err(ctx, "لا يوجد رد بهذه الكلمة."))

    @hybrid_command(name="responders", description="قائمة الردود التلقائية")
    async def responders(self, ctx):
        rows = self.bot.db.all("SELECT * FROM autoresponders WHERE guild_id=?", (ctx.guild.id,))
        lines = [f"• **{r['trigger']}** ← {truncate(r['response'], 60)}" for r in rows]
        await paginate(ctx, build_pages("🤖 الردود التلقائية", lines or ["لا توجد ردود."], 15))

    @commands.Cog.listener()
    async def on_message(self, m: discord.Message):
        if m.author.bot or m.guild is None or not m.content:
            return
        row = self.bot.db.one("SELECT response FROM autoresponders WHERE guild_id=? AND trigger=?", (m.guild.id, m.content.strip().lower()))
        if row:
            await m.channel.send(row["response"], allowed_mentions=discord.AllowedMentions.none())


# ═══════════════════════════════════════════════════════════════════════
#                          نظام التذاكر (Tickets)
# ═══════════════════════════════════════════════════════════════════════
@register
class Tickets(commands.Cog):
    """نظام تذاكر الدعم الفني"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    @hybrid_command(name="ticketsetup", description="إعداد التذاكر: الفئة + رتبة الدعم + روم السجل")
    @commands.has_permissions(administrator=True)
    async def ticketsetup(self, ctx, category: discord.CategoryChannel, support_role: discord.Role, log_channel: Optional[discord.TextChannel] = None):
        self.bot.db.set(ctx.guild.id, "ticket_category", category.id)
        self.bot.db.set(ctx.guild.id, "ticket_role", support_role.id)
        if log_channel:
            self.bot.db.set(ctx.guild.id, "ticket_log", log_channel.id)
        await reply_ok(ctx, f"تم إعداد التذاكر.\nالفئة: **{category.name}**\nالدعم: {support_role.mention}\nالآن أرسل اللوحة بـ `ticketpanel`.")

    @hybrid_command(name="ticketpanel", description="إرسال لوحة فتح التذاكر")
    @commands.has_permissions(administrator=True)
    async def ticketpanel(self, ctx, channel: Optional[discord.TextChannel] = None, *, text: str = "اضغط على الزر بالأسفل لفتح تذكرة والتواصل مع فريق الدعم."):
        channel = channel or ctx.channel
        if not self.bot.db.get(ctx.guild.id, "ticket_category"):
            return await reply_err(ctx, "شغّل `ticketsetup` أولاً.")
        e = make_embed("🎫 الدعم الفني", text, EMBED_COLOR)
        e.set_footer(text=ctx.guild.name)
        view = component_view(ComponentButton(label="فتح تذكرة", emoji="🎫", style=discord.ButtonStyle.primary, custom_id="ticket:open"))
        await channel.send(embed=e, view=view)
        await reply_ok(ctx, "تم إرسال اللوحة.", ephemeral=True)

    def _is_ticket(self, ch) -> bool:
        return isinstance(ch, discord.TextChannel) and (ch.topic or "").startswith("ticket:")

    def _owner_id(self, ch) -> int:
        return int((ch.topic or "ticket:0").split(":")[1].split()[0])

    @hybrid_command(name="close", aliases=["اغلاق"], description="إغلاق التذكرة الحالية")
    async def close(self, ctx):
        if not self._is_ticket(ctx.channel):
            return await reply_err(ctx, "هذا ليس روم تذكرة.")
        await ctx.send(embed=warn_embed("سيتم إغلاق التذكرة خلال 5 ثوانٍ..."))
        await self._close(ctx.channel, ctx.author)

    @hybrid_command(name="ticketadd", description="إضافة عضو للتذكرة")
    async def ticketadd(self, ctx, member: discord.Member):
        if not self._is_ticket(ctx.channel):
            return await reply_err(ctx, "هذا ليس روم تذكرة.")
        await ctx.channel.set_permissions(member, view_channel=True, send_messages=True, read_message_history=True)
        await reply_ok(ctx, f"تمت إضافة {member.mention}")

    @hybrid_command(name="ticketremove", description="إزالة عضو من التذكرة")
    async def ticketremove(self, ctx, member: discord.Member):
        if not self._is_ticket(ctx.channel):
            return await reply_err(ctx, "هذا ليس روم تذكرة.")
        await ctx.channel.set_permissions(member, overwrite=None)
        await reply_ok(ctx, f"تمت إزالة {member.mention}")

    @hybrid_command(name="ticketrename", description="تغيير اسم التذكرة")
    async def ticketrename(self, ctx, *, name: str):
        if not self._is_ticket(ctx.channel):
            return await reply_err(ctx, "هذا ليس روم تذكرة.")
        await ctx.channel.edit(name=f"ticket-{name}"[:90])
        await reply_ok(ctx, "تم تغيير الاسم.")

    async def _transcript(self, channel: discord.TextChannel) -> discord.File:
        lines = []
        async for m in channel.history(limit=1000, oldest_first=True):
            content = m.clean_content or ""
            if m.attachments:
                content += " " + " ".join(a.url for a in m.attachments)
            lines.append(f"[{m.created_at:%Y-%m-%d %H:%M}] {m.author} : {content}")
        data = "\n".join(lines) or "لا توجد رسائل."
        return discord.File(io.BytesIO(data.encode("utf-8")), filename=f"transcript-{channel.name}.txt")

    async def _close(self, channel: discord.TextChannel, closer: discord.abc.User):
        guild = channel.guild
        owner_id = self._owner_id(channel)
        try:
            f = await self._transcript(channel)
            log_id = self.bot.db.get(guild.id, "ticket_log")
            log_ch = guild.get_channel(log_id) if log_id else None
            e = make_embed("🎫 تذكرة مغلقة", f"**الروم:** {channel.name}\n**صاحبها:** <@{owner_id}>\n**أغلقها:** {closer.mention}", WARN_COLOR)
            if log_ch:
                await log_ch.send(embed=e, file=f)
            owner = guild.get_member(owner_id)
            if owner:
                f2 = await self._transcript(channel)
                await try_dm(owner, embed=e, file=f2)
        except Exception:
            log.warning("فشل إنشاء سجل التذكرة", exc_info=True)
        await asyncio.sleep(5)
        try:
            await channel.delete(reason=f"Ticket closed by {closer}")
        except discord.HTTPException:
            pass

    @commands.Cog.listener()
    async def on_interaction(self, interaction: discord.Interaction):
        if interaction.type is not discord.InteractionType.component or interaction.guild is None:
            return
        cid = interaction.data.get("custom_id", "")
        guild, user, db = interaction.guild, interaction.user, self.bot.db
        if cid == "ticket:open":
            cat = guild.get_channel(db.get(guild.id, "ticket_category") or 0)
            role = guild.get_role(db.get(guild.id, "ticket_role") or 0)
            if cat is None:
                return await interaction.response.send_message("نظام التذاكر غير مُعد.", ephemeral=True)
            for ch in guild.text_channels:
                if (ch.topic or "").startswith(f"ticket:{user.id}"):
                    return await interaction.response.send_message(f"لديك تذكرة مفتوحة بالفعل: {ch.mention}", ephemeral=True)
            ow = {
                guild.default_role: discord.PermissionOverwrite(view_channel=False),
                user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True),
                guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
            }
            if role:
                ow[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_messages=True)
            try:
                ch = await guild.create_text_channel(
                    f"ticket-{user.name}"[:90], category=cat, overwrites=ow, topic=f"ticket:{user.id} • تذكرة {user}"
                )
            except discord.HTTPException:
                return await interaction.response.send_message("تعذر إنشاء التذكرة (تحقق من صلاحياتي).", ephemeral=True)
            view = component_view(
                ComponentButton(label="إغلاق", emoji="🔒", style=discord.ButtonStyle.danger, custom_id="ticket:close"),
                ComponentButton(label="استلام", emoji="🙋", style=discord.ButtonStyle.success, custom_id="ticket:claim"),
            )
            e = make_embed("🎫 تذكرة جديدة", f"أهلاً {user.mention}!\nاشرح مشكلتك وسيرد عليك فريق الدعم قريباً.", EMBED_COLOR)
            await ch.send(content=f"{user.mention} {role.mention if role else ''}", embed=e, view=view, allowed_mentions=discord.AllowedMentions(users=True, roles=True))
            await interaction.response.send_message(f"✅ تم فتح تذكرتك: {ch.mention}", ephemeral=True)
        elif cid == "ticket:close":
            ch = interaction.channel
            if not self._is_ticket(ch):
                return
            role = guild.get_role(db.get(guild.id, "ticket_role") or 0)
            if not (user.id == self._owner_id(ch) or user.guild_permissions.manage_channels or (role and role in user.roles)):
                return await interaction.response.send_message("لا يمكنك إغلاق هذه التذكرة.", ephemeral=True)
            await interaction.response.send_message(embed=warn_embed("سيتم إغلاق التذكرة خلال 5 ثوانٍ..."))
            await self._close(ch, user)
        elif cid == "ticket:claim":
            role = guild.get_role(db.get(guild.id, "ticket_role") or 0)
            if not (user.guild_permissions.manage_channels or (role and role in user.roles)):
                return await interaction.response.send_message("للدعم الفني فقط.", ephemeral=True)
            await interaction.response.send_message(embed=ok_embed(f"{user.mention} استلم هذه التذكرة 🙋"))


# ═══════════════════════════════════════════════════════════════════════
#                         نظام السحوبات (Giveaways)
# ═══════════════════════════════════════════════════════════════════════
@register
class Giveaways(commands.Cog):
    """سحوبات وجوائز"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.giveaway_loop.start()

    def cog_unload(self):
        self.giveaway_loop.cancel()

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    def _embed(self, prize, winners, end_time, host_id, entries=0, ended=False, winner_text=""):
        e = make_embed(f"🎉 {prize}", color=0xF1C40F if not ended else 0x95A5A6)
        if ended:
            e.description = f"**انتهى السحب!**\n🏆 الفائزون: {winner_text or 'لا يوجد مشاركون'}\n👤 المنظم: <@{host_id}>"
        else:
            e.description = f"اضغط على 🎉 للمشاركة!\n\n⏰ ينتهي: {ts_fmt(end_time)} ({ts_fmt(end_time, 'f')})\n🏆 عدد الفائزين: **{winners}**\n👤 المنظم: <@{host_id}>\n👥 المشاركون: **{entries}**"
        return e

    @hybrid_command(name="gstart", aliases=["جيف"], description="بدء سحب: المدة، عدد الفائزين، الجائزة")
    @commands.has_permissions(manage_guild=True)
    async def gstart(self, ctx, duration: str, winners: commands.Range[int, 1, 20], *, prize: str):
        secs = parse_duration(duration)
        if not secs or secs < 10:
            return await reply_err(ctx, "مدة غير صحيحة. مثال: `1h` `30m` `2d`")
        end = time.time() + secs
        view = component_view(ComponentButton(label="شارك", emoji="🎉", style=discord.ButtonStyle.success, custom_id="gw:join"))
        if ctx.interaction:
            await ctx.send("✅ تم إنشاء السحب.", ephemeral=True)
            msg = await ctx.channel.send(embed=self._embed(prize, winners, end, ctx.author.id), view=view)
        else:
            msg = await ctx.send(embed=self._embed(prize, winners, end, ctx.author.id), view=view)
        self.bot.db.execute(
            "INSERT INTO giveaways(guild_id,channel_id,message_id,prize,winners,end_time,host_id) VALUES(?,?,?,?,?,?,?)",
            (ctx.guild.id, ctx.channel.id, msg.id, prize, winners, end, ctx.author.id),
        )

    @hybrid_command(name="gend", description="إنهاء سحب فوراً (آيدي رسالة السحب)")
    @commands.has_permissions(manage_guild=True)
    async def gend(self, ctx, message_id: str):
        g = self.bot.db.one("SELECT * FROM giveaways WHERE guild_id=? AND message_id=? AND ended=0", (ctx.guild.id, int(message_id) if message_id.isdigit() else 0))
        if not g:
            return await reply_err(ctx, "لم أجد سحباً نشطاً بهذا الآيدي.")
        await self._end(g)
        await reply_ok(ctx, "تم إنهاء السحب.", ephemeral=True)

    @hybrid_command(name="greroll", description="إعادة اختيار فائز (آيدي رسالة السحب)")
    @commands.has_permissions(manage_guild=True)
    async def greroll(self, ctx, message_id: str):
        g = self.bot.db.one("SELECT * FROM giveaways WHERE guild_id=? AND message_id=? AND ended=1", (ctx.guild.id, int(message_id) if message_id.isdigit() else 0))
        if not g:
            return await reply_err(ctx, "لم أجد سحباً منتهياً بهذا الآيدي.")
        winners = self._pick(g, 1)
        if not winners:
            return await reply_err(ctx, "لا يوجد مشاركون.")
        await ctx.send(f"🎉 الفائز الجديد: <@{winners[0]}>! مبروك على **{g['prize']}**")

    @hybrid_command(name="glist", description="السحوبات النشطة")
    async def glist(self, ctx):
        rows = self.bot.db.all("SELECT * FROM giveaways WHERE guild_id=? AND ended=0", (ctx.guild.id,))
        lines = [f"**{r['prize']}** — ينتهي {ts_fmt(r['end_time'])} • `{r['message_id']}`" for r in rows]
        await ctx.send(embed=info_embed("\n".join(lines) or "لا توجد سحوبات نشطة.", "🎁 السحوبات"))

    def _pick(self, g, n):
        entries = [r["user_id"] for r in self.bot.db.all("SELECT user_id FROM giveaway_entries WHERE giveaway_id=?", (g["id"],))]
        guild = self.bot.get_guild(g["guild_id"])
        if guild:
            entries = [u for u in entries if guild.get_member(u)]
        return random.sample(entries, min(n, len(entries)))

    async def _end(self, g):
        self.bot.db.execute("UPDATE giveaways SET ended=1 WHERE id=?", (g["id"],))
        ch = self.bot.get_channel(g["channel_id"])
        if ch is None:
            return
        winners = self._pick(g, g["winners"])
        wtext = ", ".join(f"<@{w}>" for w in winners)
        try:
            msg = await ch.fetch_message(g["message_id"])
            await msg.edit(embed=self._embed(g["prize"], g["winners"], g["end_time"], g["host_id"], ended=True, winner_text=wtext), view=None)
        except discord.HTTPException:
            pass
        if winners:
            await ch.send(f"🎉 مبروك {wtext}! فزتم بـ **{g['prize']}**", allowed_mentions=discord.AllowedMentions(users=True))
        else:
            await ch.send(f"😔 انتهى سحب **{g['prize']}** بدون مشاركين.")

    @tasks.loop(seconds=15)
    async def giveaway_loop(self):
        for g in self.bot.db.all("SELECT * FROM giveaways WHERE ended=0 AND end_time<=?", (time.time(),)):
            try:
                await self._end(g)
            except Exception:
                log.warning("خطأ في إنهاء سحب", exc_info=True)

    @giveaway_loop.before_loop
    async def _before(self):
        await self.bot.wait_until_ready()

    @commands.Cog.listener()
    async def on_interaction(self, interaction: discord.Interaction):
        if interaction.type is not discord.InteractionType.component or interaction.guild is None:
            return
        if interaction.data.get("custom_id") != "gw:join":
            return
        g = self.bot.db.one("SELECT * FROM giveaways WHERE message_id=? AND ended=0", (interaction.message.id,))
        if not g:
            return await interaction.response.send_message("هذا السحب انتهى.", ephemeral=True)
        db = self.bot.db
        if db.one("SELECT 1 FROM giveaway_entries WHERE giveaway_id=? AND user_id=?", (g["id"], interaction.user.id)):
            db.execute("DELETE FROM giveaway_entries WHERE giveaway_id=? AND user_id=?", (g["id"], interaction.user.id))
            msg = "تم سحب مشاركتك ❌"
        else:
            db.execute("INSERT INTO giveaway_entries(giveaway_id,user_id) VALUES(?,?)", (g["id"], interaction.user.id))
            msg = "تم تسجيل مشاركتك 🎉 حظاً موفقاً!"
        count = db.one("SELECT COUNT(*) c FROM giveaway_entries WHERE giveaway_id=?", (g["id"],))["c"]
        await interaction.response.send_message(msg, ephemeral=True)
        try:
            await interaction.message.edit(embed=self._embed(g["prize"], g["winners"], g["end_time"], g["host_id"], count))
        except discord.HTTPException:
            pass


# ═══════════════════════════════════════════════════════════════════════
#             الستار بورد + الاقتراحات + رومات مؤقتة + العد + ...
# ═══════════════════════════════════════════════════════════════════════
@register
class Community(commands.Cog):
    """أنظمة المجتمع: ستار بورد، اقتراحات، رومات مؤقتة، عد، أعياد ميلاد، رسائل ثابتة"""

    def __init__(self, bot: LegendBot):
        self.bot = bot
        self.birthday_loop.start()

    def cog_unload(self):
        self.birthday_loop.cancel()

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    # ---------- ستار بورد ----------
    @hybrid_command(name="setstarboard", description="تحديد روم الستار بورد وعدد النجوم المطلوب")
    @commands.has_permissions(manage_guild=True)
    async def setstarboard(self, ctx, channel: discord.TextChannel, threshold: commands.Range[int, 1, 50] = 3):
        self.bot.db.set(ctx.guild.id, "starboard", {"channel": channel.id, "threshold": threshold})
        await reply_ok(ctx, f"الرسائل التي تصل **{threshold}** ⭐ ستظهر في {channel.mention}")

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent):
        await self._star_update(payload)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent):
        await self._star_update(payload)

    async def _star_update(self, payload):
        if payload.guild_id is None or str(payload.emoji) != "⭐":
            return
        cfg = self.bot.db.get(payload.guild_id, "starboard")
        if not cfg:
            return
        guild = self.bot.get_guild(payload.guild_id)
        sb = guild.get_channel(cfg["channel"]) if guild else None
        src = guild.get_channel(payload.channel_id) if guild else None
        if sb is None or src is None or src.id == sb.id:
            return
        try:
            msg = await src.fetch_message(payload.message_id)
        except discord.HTTPException:
            return
        react = discord.utils.get(msg.reactions, emoji="⭐")
        count = react.count if react else 0
        row = self.bot.db.one("SELECT * FROM starboard WHERE guild_id=? AND message_id=?", (guild.id, msg.id))
        text = f"⭐ **{count}** | {src.mention}"
        if count >= cfg["threshold"]:
            e = make_embed(None, msg.content or "", 0xF1C40F)
            e.set_author(name=msg.author.display_name, icon_url=msg.author.display_avatar.url)
            e.add_field(name="المصدر", value=f"[انتقال للرسالة]({msg.jump_url})")
            if msg.attachments:
                e.set_image(url=msg.attachments[0].url)
            e.timestamp = msg.created_at
            if row:
                try:
                    sm = await sb.fetch_message(row["star_message_id"])
                    await sm.edit(content=text, embed=e)
                except discord.HTTPException:
                    pass
            else:
                sm = await sb.send(content=text, embed=e)
                self.bot.db.execute("INSERT INTO starboard(guild_id,message_id,star_message_id) VALUES(?,?,?)", (guild.id, msg.id, sm.id))
        elif row:
            try:
                sm = await sb.fetch_message(row["star_message_id"])
                await sm.delete()
            except discord.HTTPException:
                pass
            self.bot.db.execute("DELETE FROM starboard WHERE guild_id=? AND message_id=?", (guild.id, msg.id))

    # ---------- الاقتراحات ----------
    @hybrid_command(name="setsuggest", description="تحديد روم الاقتراحات")
    @commands.has_permissions(manage_guild=True)
    async def setsuggest(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "suggest_channel", channel.id)
        await reply_ok(ctx, f"روم الاقتراحات: {channel.mention}")

    @hybrid_command(name="suggest", aliases=["اقتراح"], description="إرسال اقتراح للإدارة")
    async def suggest(self, ctx, *, suggestion: str):
        cid = self.bot.db.get(ctx.guild.id, "suggest_channel")
        ch = ctx.guild.get_channel(cid) if cid else None
        if ch is None:
            return await reply_err(ctx, "لم يتم تحديد روم الاقتراحات.")
        e = make_embed("💡 اقتراح جديد", suggestion, WARN_COLOR)
        e.set_author(name=ctx.author.display_name, icon_url=ctx.author.display_avatar.url)
        e.set_footer(text=f"ID: {ctx.author.id}")
        msg = await ch.send(embed=e)
        for r in ("✅", "❌"):
            await msg.add_reaction(r)
        await reply_ok(ctx, f"تم إرسال اقتراحك في {ch.mention}", ephemeral=True)
        if ctx.interaction is None:
            try:
                await ctx.message.delete()
            except discord.HTTPException:
                pass

    async def _resolve_suggestion(self, ctx, message_id: str, status: str, color: int, reason: str):
        cid = self.bot.db.get(ctx.guild.id, "suggest_channel")
        ch = ctx.guild.get_channel(cid) if cid else None
        if ch is None or not message_id.isdigit():
            return await reply_err(ctx, "تحقق من الآيدي وروم الاقتراحات.")
        try:
            msg = await ch.fetch_message(int(message_id))
        except discord.HTTPException:
            return await reply_err(ctx, "لم أجد الاقتراح.")
        e = msg.embeds[0]
        e.color = color
        e.title = f"💡 اقتراح — {status}"
        e.clear_fields()
        e.add_field(name=f"رد {ctx.author.display_name}", value=reason)
        await msg.edit(embed=e)
        await reply_ok(ctx, "تم التحديث.", ephemeral=True)

    @hybrid_command(name="approve", description="قبول اقتراح (آيدي الرسالة)")
    @commands.has_permissions(manage_guild=True)
    async def approve(self, ctx, message_id: str, *, reason: str = "تم القبول"):
        await self._resolve_suggestion(ctx, message_id, "✅ مقبول", OK_COLOR, reason)

    @hybrid_command(name="deny", description="رفض اقتراح (آيدي الرسالة)")
    @commands.has_permissions(manage_guild=True)
    async def deny(self, ctx, message_id: str, *, reason: str = "تم الرفض"):
        await self._resolve_suggestion(ctx, message_id, "❌ مرفوض", ERR_COLOR, reason)

    # ---------- الرومات الصوتية المؤقتة ----------
    @hybrid_command(name="settempvoice", description="تحديد روم صوتي لإنشاء رومات مؤقتة عند الدخول")
    @commands.has_permissions(manage_channels=True)
    async def settempvoice(self, ctx, channel: discord.VoiceChannel):
        self.bot.db.set(ctx.guild.id, "tempvoice", channel.id)
        await reply_ok(ctx, f"عند دخول {channel.mention} سأنشئ روماً خاصاً للعضو.")

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        db = self.bot.db
        gid = member.guild.id
        temp = db.get(gid, "tempvc_ids", [])
        trigger = db.get(gid, "tempvoice")
        if after.channel and trigger and after.channel.id == trigger:
            try:
                ch = await member.guild.create_voice_channel(
                    f"🔊 {member.display_name}", category=after.channel.category,
                    overwrites={member: discord.PermissionOverwrite(manage_channels=True, move_members=True)},
                )
                temp.append(ch.id)
                db.set(gid, "tempvc_ids", temp)
                await member.move_to(ch)
            except discord.HTTPException:
                pass
        if before.channel and before.channel.id in temp and len(before.channel.members) == 0:
            try:
                await before.channel.delete(reason="Temp voice empty")
            except discord.HTTPException:
                pass
            temp.remove(before.channel.id)
            db.set(gid, "tempvc_ids", temp)

    # ---------- روم العد ----------
    @hybrid_command(name="setcounting", description="تحديد روم لعبة العد")
    @commands.has_permissions(manage_guild=True)
    async def setcounting(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "counting", {"channel": channel.id, "count": 0, "last": 0})
        await reply_ok(ctx, f"ابدأوا العد من **1** في {channel.mention}!")

    @commands.Cog.listener()
    async def on_message(self, m: discord.Message):
        if m.author.bot or m.guild is None:
            return
        db = self.bot.db
        # العد
        cfg = db.get(m.guild.id, "counting")
        if cfg and cfg["channel"] == m.channel.id:
            if m.content.strip().isdigit():
                n = int(m.content.strip())
                if n == cfg["count"] + 1 and m.author.id != cfg["last"]:
                    cfg.update(count=n, last=m.author.id)
                    db.set(m.guild.id, "counting", cfg)
                    await m.add_reaction("✅")
                else:
                    await m.add_reaction("❌")
                    reason = "نفس الشخص مرتين" if m.author.id == cfg["last"] and n == cfg["count"] + 1 else f"الرقم الصحيح كان {cfg['count'] + 1}"
                    await m.channel.send(embed=err_embed(f"{m.author.mention} أفسد العد! ({reason}) — نبدأ من **1**"))
                    cfg.update(count=0, last=0)
                    db.set(m.guild.id, "counting", cfg)
        # الرسائل الثابتة
        sticky = db.get(m.guild.id, "sticky", {})
        s = sticky.get(str(m.channel.id))
        if s:
            try:
                if s.get("last"):
                    old = await m.channel.fetch_message(s["last"])
                    await old.delete()
            except discord.HTTPException:
                pass
            new = await m.channel.send(embed=make_embed("📌 رسالة ثابتة", s["text"], WARN_COLOR))
            s["last"] = new.id
            db.set(m.guild.id, "sticky", sticky)

    @hybrid_command(name="sticky", aliases=["ثابتة"], description="رسالة ثابتة في الروم (sticky off للإلغاء)")
    @commands.has_permissions(manage_messages=True)
    async def sticky(self, ctx, *, text: str):
        sticky = self.bot.db.get(ctx.guild.id, "sticky", {})
        if text.lower() == "off":
            sticky.pop(str(ctx.channel.id), None)
            self.bot.db.set(ctx.guild.id, "sticky", sticky)
            return await reply_ok(ctx, "تم إلغاء الرسالة الثابتة.")
        sticky[str(ctx.channel.id)] = {"text": text, "last": 0}
        self.bot.db.set(ctx.guild.id, "sticky", sticky)
        await reply_ok(ctx, "تم تفعيل الرسالة الثابتة في هذا الروم.")

    # ---------- أعياد الميلاد ----------
    @commands.hybrid_group(name="birthday", aliases=["ميلاد"], description="أعياد الميلاد", invoke_without_command=True)
    async def birthday(self, ctx):
        rows = self.bot.db.all("SELECT * FROM birthdays WHERE guild_id=? ORDER BY month, day", (ctx.guild.id,))
        lines = [f"🎂 <@{r['user_id']}> — {r['day']}/{r['month']}" for r in rows]
        await paginate(ctx, build_pages("🎂 أعياد الميلاد", lines or ["لا توجد بيانات."], 15))

    @birthday.command(name="set", description="سجّل تاريخ ميلادك")
    async def birthday_set(self, ctx, day: commands.Range[int, 1, 31], month: commands.Range[int, 1, 12]):
        try:
            datetime.date(2024, month, day)
        except ValueError:
            return await reply_err(ctx, "تاريخ غير صحيح.")
        self.bot.db.execute(
            "INSERT INTO birthdays(guild_id,user_id,day,month) VALUES(?,?,?,?) ON CONFLICT(guild_id,user_id) DO UPDATE SET day=excluded.day, month=excluded.month",
            (ctx.guild.id, ctx.author.id, day, month),
        )
        await reply_ok(ctx, f"تم تسجيل ميلادك: **{day}/{month}** 🎂")

    @birthday.command(name="channel", description="تحديد روم التهاني")
    @commands.has_permissions(manage_guild=True)
    async def birthday_channel(self, ctx, channel: discord.TextChannel):
        self.bot.db.set(ctx.guild.id, "birthday_channel", channel.id)
        await reply_ok(ctx, f"سأهنئ أصحاب الميلاد في {channel.mention}")

    @tasks.loop(minutes=30)
    async def birthday_loop(self):
        today = datetime.date.today()
        for guild in self.bot.guilds:
            cid = self.bot.db.get(guild.id, "birthday_channel")
            if not cid or self.bot.db.get(guild.id, "birthday_last") == today.isoformat():
                continue
            ch = guild.get_channel(cid)
            if ch is None:
                continue
            rows = self.bot.db.all("SELECT user_id FROM birthdays WHERE guild_id=? AND day=? AND month=?", (guild.id, today.day, today.month))
            for r in rows:
                if guild.get_member(r["user_id"]):
                    try:
                        await ch.send(embed=make_embed("🎂 عيد ميلاد سعيد!", f"كل عام وأنت بخير <@{r['user_id']}> 🎉🎈", 0xFF69B4))
                    except discord.HTTPException:
                        pass
            self.bot.db.set(guild.id, "birthday_last", today.isoformat())

    @birthday_loop.before_loop
    async def _before_bd(self):
        await self.bot.wait_until_ready()


# ═══════════════════════════════════════════════════════════════════════
#                  قسم الموسيقى (يحتاج yt-dlp + FFmpeg + PyNaCl)
# ═══════════════════════════════════════════════════════════════════════
YTDL_OPTS = {
    "format": "bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "no_warnings": True,
    "default_search": "ytsearch",
    "source_address": "0.0.0.0",
}
FFMPEG_OPTS = {"before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5", "options": "-vn"}


class Track:
    def __init__(self, data: dict, requester: discord.abc.User):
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
        self.text_channel: Optional[discord.abc.Messageable] = None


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

    def player(self, guild_id: int) -> GuildPlayer:
        return self.players.setdefault(guild_id, GuildPlayer())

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
            return await loop.run_in_executor(None, run)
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
            e.add_field(name="المدة", value=track.length)
            e.add_field(name="بطلب", value=track.requester.mention)
            if track.thumbnail:
                e.set_thumbnail(url=track.thumbnail)
            await pl.text_channel.send(embed=e)

    @hybrid_command(name="play", aliases=["p", "شغل"], description="تشغيل أغنية (اسم أو رابط يوتيوب)")
    async def play(self, ctx, *, query: str):
        await ctx.defer()
        vc = await self._ensure_voice(ctx)
        if vc is None:
            return
        data = await self._extract(query)
        if not data:
            return await reply_err(ctx, "لم أجد نتائج أو تعذر جلب الأغنية.")
        pl = self.player(ctx.guild.id)
        pl.text_channel = ctx.channel
        track = Track(data, ctx.author)
        pl.queue.append(track)
        if vc.is_playing() or vc.is_paused():
            await ctx.send(embed=ok_embed(f"تمت الإضافة للقائمة: **{track.title}** (#{len(pl.queue)})"))
        else:
            await ctx.send(embed=ok_embed(f"جاري التحضير: **{track.title}**"))
            await self._advance(ctx.guild)

    @hybrid_command(name="pause", aliases=["ايقاف_مؤقت"], description="إيقاف مؤقت")
    async def pause(self, ctx):
        vc = ctx.guild.voice_client
        if vc and vc.is_playing():
            vc.pause()
            await reply_ok(ctx, "⏸️ تم الإيقاف المؤقت.")
        else:
            await reply_err(ctx, "لا يوجد شيء يعمل.")

    @hybrid_command(name="resume", aliases=["استمرار"], description="استكمال التشغيل")
    async def resume(self, ctx):
        vc = ctx.guild.voice_client
        if vc and vc.is_paused():
            vc.resume()
            await reply_ok(ctx, "▶️ تم الاستكمال.")
        else:
            await reply_err(ctx, "التشغيل ليس متوقفاً مؤقتاً.")

    @hybrid_command(name="skip", aliases=["تخطي", "s"], description="تخطي الأغنية الحالية")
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

    @hybrid_command(name="stop", aliases=["ايقاف"], description="إيقاف الموسيقى ومسح القائمة")
    async def stop(self, ctx):
        vc = ctx.guild.voice_client
        pl = self.player(ctx.guild.id)
        pl.queue.clear()
        pl.loop = False
        pl.current = None
        if vc:
            vc.stop()
        await reply_ok(ctx, "⏹️ تم الإيقاف ومسح القائمة.")

    @hybrid_command(name="leave", aliases=["disconnect", "اخرج"], description="خروج البوت من الروم الصوتي")
    async def leave(self, ctx):
        vc = ctx.guild.voice_client
        if not vc:
            return await reply_err(ctx, "أنا لست في روم صوتي.")
        self.players.pop(ctx.guild.id, None)
        await vc.disconnect()
        await reply_ok(ctx, "👋 تم الخروج.")

    @hybrid_command(name="queue", aliases=["q", "قائمة"], description="عرض قائمة التشغيل")
    async def queue(self, ctx):
        pl = self.player(ctx.guild.id)
        lines = []
        if pl.current:
            lines.append(f"▶️ **الآن:** {pl.current.title} `{pl.current.length}`")
        lines += [f"`{i}.` {t.title} `{t.length}`" for i, t in enumerate(pl.queue, 1)]
        await paginate(ctx, build_pages("🎼 قائمة التشغيل", lines or ["القائمة فارغة."], 10))

    @hybrid_command(name="nowplaying", aliases=["np", "الان"], description="الأغنية الحالية")
    async def nowplaying(self, ctx):
        pl = self.player(ctx.guild.id)
        if not pl.current:
            return await reply_err(ctx, "لا يوجد شيء يعمل.")
        t = pl.current
        e = make_embed("🎶 الآن", f"[{t.title}]({t.webpage})\nالمدة: `{t.length}`\nبطلب: {t.requester.mention}")
        if t.thumbnail:
            e.set_thumbnail(url=t.thumbnail)
        await ctx.send(embed=e)

    @hybrid_command(name="volume", aliases=["vol", "صوت"], description="ضبط مستوى الصوت 1-100")
    async def volume(self, ctx, level: commands.Range[int, 1, 100]):
        pl = self.player(ctx.guild.id)
        pl.volume = level / 100
        vc = ctx.guild.voice_client
        if vc and vc.source and isinstance(vc.source, discord.PCMVolumeTransformer):
            vc.source.volume = pl.volume
        await reply_ok(ctx, f"🔊 مستوى الصوت: **{level}%**")

    @hybrid_command(name="loop", aliases=["تكرار"], description="تكرار الأغنية الحالية")
    async def loop_cmd(self, ctx):
        pl = self.player(ctx.guild.id)
        pl.loop = not pl.loop
        await reply_ok(ctx, f"🔁 التكرار: **{'مفعل' if pl.loop else 'معطل'}**")

    @hybrid_command(name="shuffle", aliases=["خلط"], description="خلط قائمة التشغيل")
    async def shuffle(self, ctx):
        pl = self.player(ctx.guild.id)
        items = list(pl.queue)
        random.shuffle(items)
        pl.queue = collections.deque(items)
        await reply_ok(ctx, "🔀 تم خلط القائمة.")

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        vc = member.guild.voice_client
        if vc and vc.channel and before.channel == vc.channel and len([m for m in vc.channel.members if not m.bot]) == 0:
            await asyncio.sleep(60)
            if vc.is_connected() and len([m for m in vc.channel.members if not m.bot]) == 0:
                self.players.pop(member.guild.id, None)
                await vc.disconnect()


# ═══════════════════════════════════════════════════════════════════════
#                            نظام المساعدة (Help)
# ═══════════════════════════════════════════════════════════════════════
CATEGORY_LABELS = {
    "Moderation": ("🛡️", "الإدارة"),
    "AutoMod": ("🤖", "الحماية التلقائية"),
    "AntiRaid": ("🚨", "مكافحة الرايد"),
    "AntiNuke": ("☢️", "مكافحة التخريب"),
    "Logging": ("📜", "السجلات"),
    "Welcome": ("👋", "الترحيب والتحقق"),
    "Levels": ("📊", "المستويات"),
    "Economy": ("💰", "الاقتصاد"),
    "Games": ("🎮", "الألعاب"),
    "Fun": ("🎉", "الترفيه"),
    "Utility": ("🧰", "الأدوات"),
    "Tags": ("🏷️", "التاقات والردود"),
    "Tickets": ("🎫", "التذاكر"),
    "Giveaways": ("🎁", "السحوبات"),
    "Community": ("🌐", "المجتمع"),
    "Music": ("🎵", "الموسيقى"),
    "Owner": ("👑", "المالك"),
}


class HelpSelect(discord.ui.Select):
    def __init__(self, bot, author_id):
        self.bot, self.author_id = bot, author_id
        options = []
        for name, (emoji, label) in CATEGORY_LABELS.items():
            cog = bot.get_cog(name)
            if cog and name != "Owner":
                n = len([c for c in cog.walk_commands()])
                options.append(discord.SelectOption(label=label, value=name, emoji=emoji, description=f"{n} أمر"))
        super().__init__(placeholder="اختر قسماً لعرض أوامره...", options=options[:25])

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.author_id:
            return await interaction.response.send_message("اكتب أمر المساعدة بنفسك.", ephemeral=True)
        await interaction.response.edit_message(embed=build_category_embed(self.bot, self.values[0], interaction), view=self.view)


def build_category_embed(bot, cog_name, ctx_like) -> discord.Embed:
    emoji, label = CATEGORY_LABELS.get(cog_name, ("📁", cog_name))
    cog = bot.get_cog(cog_name)
    prefix = DEFAULT_PREFIX
    guild = getattr(ctx_like, "guild", None)
    if guild:
        prefix = bot.db.get(guild.id, "prefix", DEFAULT_PREFIX)
    lines = []
    for c in sorted(cog.get_commands(), key=lambda x: x.name):
        if c.hidden:
            continue
        desc = c.description or c.help or ""
        lines.append(f"`{prefix}{c.name}` — {truncate(desc.split(chr(10))[0], 70)}")
        if isinstance(c, commands.Group):
            for sc in sorted(c.commands, key=lambda x: x.name):
                lines.append(f"　└ `{prefix}{c.name} {sc.name}` — {truncate((sc.description or sc.help or '').split(chr(10))[0], 60)}")
    e = make_embed(f"{emoji} {label}", "\n".join(lines)[:4000] or "لا توجد أوامر.", EMBED_COLOR)
    e.set_footer(text=f"{prefix}help <أمر> لتفاصيل أمر معين")
    return e


class HelpView(discord.ui.View):
    def __init__(self, bot, author_id):
        super().__init__(timeout=180)
        self.add_item(HelpSelect(bot, author_id))


@register
class Help(commands.Cog):
    """قائمة المساعدة"""

    def __init__(self, bot: LegendBot):
        self.bot = bot

    @hybrid_command(name="help", aliases=["h", "مساعدة", "اوامر"], description="عرض قائمة الأوامر")
    async def help(self, ctx, *, command: Optional[str] = None):
        prefix = ctx.clean_prefix
        if command:
            cmd = self.bot.get_command(command.lower())
            if not cmd:
                return await reply_err(ctx, "لم أجد هذا الأمر.")
            e = make_embed(f"📖 {prefix}{cmd.qualified_name}", cmd.description or cmd.help or "بدون وصف", EMBED_COLOR)
            e.add_field(name="الاستخدام", value=f"`{prefix}{cmd.qualified_name} {cmd.signature}`", inline=False)
            if cmd.aliases:
                e.add_field(name="الأسماء البديلة", value=" ".join(f"`{a}`" for a in cmd.aliases), inline=False)
            if isinstance(cmd, commands.Group):
                e.add_field(name="الأوامر الفرعية", value=" ".join(f"`{c.name}`" for c in cmd.commands), inline=False)
            return await ctx.send(embed=e)
        total = len(set(c.qualified_name for c in self.bot.walk_commands()))
        e = make_embed(f"✨ {BOT_NAME} — مركز المساعدة", color=EMBED_COLOR)
        e.description = (
            f"أهلاً {ctx.author.mention}! أنا بوت متكامل يضم **{total}+ أمر** في **{len(CATEGORY_LABELS) - 1} قسم**.\n"
            f"البريفكس: `{prefix}` • يدعم أيضاً أوامر السلاش `/`\n\n"
            "اختر قسماً من القائمة بالأسفل 👇"
        )
        for name, (emoji, label) in CATEGORY_LABELS.items():
            cog = self.bot.get_cog(name)
            if cog and name != "Owner":
                e.add_field(name=f"{emoji} {label}", value=f"`{len(list(cog.walk_commands()))}` أمر")
        e.set_thumbnail(url=self.bot.user.display_avatar.url)
        e.set_footer(text=f"{prefix}help <أمر> لتفاصيل أمر معين")
        await ctx.send(embed=e, view=HelpView(self.bot, ctx.author.id))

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
            e = make_embed(f"شكراً لإضافتي! 💙", f"أنا **{BOT_NAME}** — اكتب `{DEFAULT_PREFIX}help` للبدء.\nأوامر السلاش `/` مفعلة أيضاً.", EMBED_COLOR)
            try:
                await ch.send(embed=e)
            except discord.HTTPException:
                pass


# ═══════════════════════════════════════════════════════════════════════
#                         أوامر مالك البوت (Owner)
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
        lines = [f"**{g.name}** (`{g.id}`) — {g.member_count} عضو" for g in sorted(self.bot.guilds, key=lambda g: -(g.member_count or 0))]
        await paginate(ctx, build_pages(f"🌍 السيرفرات ({len(lines)})", lines, 10))

    @commands.command(name="leaveguild", help="مغادرة سيرفر بالآيدي")
    async def leaveguild(self, ctx, guild_id: int):
        g = self.bot.get_guild(guild_id)
        if not g:
            return await reply_err(ctx, "لم أجد السيرفر.")
        await g.leave()
        await reply_ok(ctx, f"غادرت **{g.name}**")

    @commands.command(name="blacklist", help="blacklist add/remove <آيدي> [سبب]")
    async def blacklist(self, ctx, action: Literal["add", "remove"], user_id: int, *, reason: str = "بدون سبب"):
        if action == "add":
            self.bot.db.execute("INSERT OR REPLACE INTO blacklist(user_id,reason) VALUES(?,?)", (user_id, reason))
            await reply_ok(ctx, f"تمت إضافة `{user_id}` للقائمة السوداء.")
        else:
            self.bot.db.execute("DELETE FROM blacklist WHERE user_id=?", (user_id,))
            await reply_ok(ctx, f"تمت إزالة `{user_id}` من القائمة السوداء.")

    @commands.command(name="setstatus", help="setstatus online/idle/dnd/invisible")
    async def setstatus(self, ctx, status: Literal["online", "idle", "dnd", "invisible"]):
        await self.bot.change_presence(status=getattr(discord.Status, status), activity=self.bot.activity)
        await reply_ok(ctx, f"الحالة: **{status}**")

    @commands.command(name="setactivity", help="setactivity playing/watching/listening/competing <نص>")
    async def setactivity(self, ctx, kind: Literal["playing", "watching", "listening", "competing"], *, text: str):
        types = {"playing": discord.ActivityType.playing, "watching": discord.ActivityType.watching, "listening": discord.ActivityType.listening, "competing": discord.ActivityType.competing}
        await self.bot.change_presence(activity=discord.Activity(type=types[kind], name=text))
        await reply_ok(ctx, "تم تحديث النشاط.")

    @commands.command(name="sync", help="مزامنة أوامر السلاش")
    async def sync(self, ctx):
        synced = await self.bot.tree.sync()
        await reply_ok(ctx, f"تمت مزامنة **{len(synced)}** أمر.")

    @commands.command(name="dbbackup", help="إرسال نسخة من قاعدة البيانات")
    async def dbbackup(self, ctx):
        await ctx.author.send(file=discord.File(DB_PATH))
        await reply_ok(ctx, "أرسلت النسخة في الخاص.")

    @commands.command(name="announce", help="إرسال إعلان لمالكي كل السيرفرات")
    async def announce(self, ctx, *, text: str):
        if not await confirm(ctx, f"سيتم إرسال الإعلان لمالكي **{len(self.bot.guilds)}** سيرفر. متأكد؟"):
            return
        sent = 0
        for g in self.bot.guilds:
            if g.owner and await try_dm(g.owner, embed=info_embed(text, f"📢 إعلان من {BOT_NAME}")):
                sent += 1
        await reply_ok(ctx, f"تم الإرسال لـ **{sent}** مالك.")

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
#                              نقطة التشغيل
# ═══════════════════════════════════════════════════════════════════════
def main():
    token = os.getenv("DISCORD_TOKEN") or TOKEN
    if not token or token.startswith("YOUR_"):
        print("❌ لم تضع توكن البوت! افتح الملف وعدّل المتغير TOKEN في أعلاه")
        print("   أو عيّن متغير البيئة DISCORD_TOKEN")
        sys.exit(1)
    bot = LegendBot()
    try:
        bot.run(token, log_handler=None)
    except discord.LoginFailure:
        print("❌ التوكن غير صحيح. تحقق منه من Developer Portal.")
    except discord.PrivilegedIntentsRequired:
        print("❌ فعّل Privileged Intents الثلاثة من Developer Portal > Bot.")


if __name__ == "__main__":
    main()
