import os, json, time, threading, telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from flask import Flask

BOT_TOKEN = "9147031108:AAEFWbuu-Ohyl_G75NkB3upqoc5iDLDnrfE"
OWNER_ID = 8798123736
ADMIN_ID = 9006724545
STAFF_IDS = [OWNER_ID, ADMIN_ID]

OWNER_CONTACT_URL = "https://t.me/Xghksj"
ADMIN_CONTACT_URL = "https://t.me/NAK_2027_BOT"

DB_FILE = "seller_bot_db.json"
DEFAULT_DELAY_SEC = 2
WEB_PORT = int(os.environ.get("PORT", "8080"))

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")
ACTIVE_SHARES = set()

web_app = Flask(__name__)

@web_app.route("/")
def home():
    return "Seller Bot Online", 200

threading.Thread(
    target=lambda: web_app.run(host="0.0.0.0", port=WEB_PORT, debug=False, use_reloader=False),
    daemon=True,
).start()

def is_staff(message):
    return bool(message.from_user and message.from_user.id in STAFF_IDS)

def load_db():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                data.setdefault("bot_users", [])
                data.setdefault("user_profiles", {})
                data.setdefault("groups", [])
                data.setdefault("group_profiles", {})
                data.setdefault("user_groups", {})
                data.setdefault("delay_sec", DEFAULT_DELAY_SEC)
                return data
        except Exception:
            pass
    return {
        "bot_users": [],
        "user_profiles": {},
        "groups": [],
        "group_profiles": {},
        "user_groups": {},
        "delay_sec": DEFAULT_DELAY_SEC,
    }

def save_db(data):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def extract_group_info(chat):
    title = (getattr(chat, "title", None) or "").strip() or f"Group {chat.id}"
    username = (getattr(chat, "username", None) or "").strip()
    link = f"https://t.me/{username}" if username else ""
    return {"title": title, "username": f"@{username}" if username else "-", "link": link}

def get_total_user_group_slots(db):
    ug_map = db.get("user_groups", {})
    total = 0
    for _, g_list in ug_map.items():
        if isinstance(g_list, list):
            total += len(g_list)
    return total

def get_all_user_added_groups(db):
    ug_map = db.get("user_groups", {})
    gids = []
    for _, g_list in ug_map.items():
        if isinstance(g_list, list):
            for gid in g_list:
                if gid not in gids:
                    gids.append(gid)
    return gids

def track_entity(message):
    db = load_db()
    changed = False
    u = message.from_user
    if u and u.id:
        if u.id not in db["bot_users"]:
            db["bot_users"].append(u.id)
            changed = True
        full_name = f"{u.first_name or ''} {u.last_name or ''}".strip() or "User"
        uname = f"@{u.username}" if u.username else "-"
        prev = db["user_profiles"].get(str(u.id))
        cur = {"name": full_name, "username": uname}
        if prev != cur:
            db["user_profiles"][str(u.id)] = cur
            changed = True

    chat = message.chat
    if chat and chat.type in ["group", "supergroup"]:
        if chat.id not in db["groups"]:
            db["groups"].append(chat.id)
            changed = True
        g_cur = extract_group_info(chat)
        g_prev = db["group_profiles"].get(str(chat.id))
        if g_prev != g_cur:
            db["group_profiles"][str(chat.id)] = g_cur
            changed = True

        if u and u.id and not getattr(u, "is_bot", False):
            ukey = str(u.id)
            u_glist = db["user_groups"].setdefault(ukey, [])
            if chat.id not in u_glist:
                u_glist.append(chat.id)
                changed = True

    if changed:
        save_db(db)

def format_group_label(gid, profiles):
    info = profiles.get(str(gid), {})
    title = info.get("title") or f"Group {gid}"
    link = (info.get("link") or "").strip()
    if link:
        return f"<b>{title}</b>\n🔗 {link}"
    return f"<b>{title}</b>\n🆔 <code>{gid}</code> (Private / No Link)"

def send_long_text(chat_id, text, reply_markup=None):
    limit = 3900
    if len(text) <= limit:
        bot.send_message(chat_id, text, reply_markup=reply_markup, disable_web_page_preview=True)
        return
    parts = []
    cur = ""
    for line in text.split("\n"):
        add = line + "\n"
        if len(cur) + len(add) > limit:
            parts.append(cur.rstrip())
            cur = add
        else:
            cur += add
    if cur.strip():
        parts.append(cur.rstrip())
    for i, part in enumerate(parts):
        kb = reply_markup if i == len(parts) - 1 else None
        bot.send_message(chat_id, part, reply_markup=kb, disable_web_page_preview=True)

def build_start_text(db):
    total_user_slots = get_total_user_group_slots(db)
    total_bot_groups = len(db.get("groups", []))
    return (
        "✨ <b>SELLER BOT • AUTO SHARE SYSTEM</b> ✨\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👤 <b>User များ ထည့်ထားသော Group ပေါင်းစု:</b> <code>{total_user_slots}</code> ခု\n"
        f"📥 <b>Bot ရှိနေသော Group စုစုပေါင်း:</b> <code>{total_bot_groups}</code> ခု\n\n"
        "Bot ကို သင် Share ချင်တဲ့ Group များထဲ ထည့်ထားပြီး စိတ်ချလက်ခံ အသုံးပြုနိုင်ပါသည်။\n"
        "Bot Chat ထဲ <b>စာ / ပုံ / Video / Forward</b> ချပေးလိုက်တာနဲ့ Group အကုန်ကို အလိုအလျောက် Share ပေးပါမည်။\n\n"
        "📌 <b>အသုံးပြုနည်း အဆင့်ဆင့်</b>\n"
        "▫️ <b>အဆင့် ၁ —</b> Bot ကို Group များထဲ ထည့်ထားပါ။\n"
        "▫️ <b>အဆင့် ၂ —</b> ဒီ Bot Chat ထဲ Share ချင်တဲ့ Post / စာ / ပုံကို ပို့ပေးပါ။\n"
        "▫️ <b>အဆင့် ၃ —</b> Share ပြီးတာနဲ့ Bot Chat ထဲ Share Report ကို ချက်ချင်းပြပေးမည်။\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "🛡️ <i>Fast • Reliable • Safe for Sellers</i>"
    )

def contact_kb():
    kb = InlineKeyboardMarkup(row_width=1)
    kb.add(
        InlineKeyboardButton("👑 Owner သို့ဆက်သွယ်ရန်", url=OWNER_CONTACT_URL),
        InlineKeyboardButton("🛡️ Admin သို့ဆက်သွယ်ရန်", url=ADMIN_CONTACT_URL),
    )
    return kb

@bot.message_handler(commands=["start", "help"])
def cmd_start(message):
    if message.chat.type != "private":
        track_entity(message)
        return
    track_entity(message)
    db = load_db()
    bot.send_message(message.chat.id, build_start_text(db), reply_markup=contact_kb(), disable_web_page_preview=True)

@bot.message_handler(commands=["users", "user", "stats"])
def cmd_users(message):
    track_entity(message)
    if message.chat.type != "private" or not is_staff(message):
        return
    db = load_db()
    total_users = len(db.get("bot_users", []))
    all_group_ids = list(db.get("groups", []))
    user_added_gids = get_all_user_added_groups(db)
    total_user_slots = get_total_user_group_slots(db)
    g_profiles = db.get("group_profiles", {})
    delay_sec = db.get("delay_sec", DEFAULT_DELAY_SEC)

    lines = [
        "👑 <b>OWNER / ADMIN သီးသန့်</b>\n",
        f"• /start နှိပ်ထားသူ: <code>{total_users}</code> ယောက်",
        f"• User များ ထည့်ထားသော Group ပေါင်းစု: <code>{total_user_slots}</code> ခု",
        f"• User ထည့်ထားသော Group (သီးခြား): <code>{len(user_added_gids)}</code> ခု",
        f"• Bot ရှိနေသော Group စုစုပေါင်း: <code>{len(all_group_ids)}</code> ခု",
        f"• Share Delay: <code>{delay_sec}</code> စက္ကန့်",
        "• User စာရင်းကြည့်ရန်: <code>/userlist</code>\n",
    ]

    if user_added_gids:
        lines.append("👤 <b>USER ထည့်ထားသော GROUP စာရင်း</b>")
        for i, gid in enumerate(user_added_gids, 1):
            lines.append(f"{i}. {format_group_label(gid, g_profiles)}")
        lines.append("")

    if all_group_ids:
        lines.append("📌 <b>GROUP စုစုပေါင်း စာရင်း</b>")
        for i, gid in enumerate(all_group_ids, 1):
            lines.append(f"{i}. {format_group_label(gid, g_profiles)}")

    send_long_text(message.chat.id, "\n".join(lines), reply_markup=contact_kb())

@bot.message_handler(commands=["userlist"])
def cmd_userlist(message):
    track_entity(message)
    if message.chat.type != "private" or not is_staff(message):
        return
    db = load_db()
    uids = list(db.get("bot_users", []))
    profiles = db.get("user_profiles", {})
    ug_map = db.get("user_groups", {})
    total_user_slots = get_total_user_group_slots(db)
    if not uids:
        bot.send_message(message.chat.id, "👑 <b>OWNER / ADMIN သီးသန့် • USER စာရင်း</b>\n\nUser မရှိသေးပါ။")
        return
    lines = [
        f"👑 <b>OWNER / ADMIN သီးသန့် • USER စာရင်း ({len(uids)} ယောက်)</b>",
        f"📊 <b>User များ ထည့်ထားသော Group ပေါင်းစု:</b> <code>{total_user_slots}</code> ခု\n",
    ]
    for idx, uid in enumerate(uids, 1):
        p = profiles.get(str(uid), {})
        name = p.get("name", "User")
        uname = p.get("username", "-")
        ug_count = len(ug_map.get(str(uid), []))
        lines.append(f"{idx}. <b>{name}</b> ({uname}) — <code>{uid}</code> | Group: <code>{ug_count}</code> ခု")
    send_long_text(message.chat.id, "\n".join(lines), reply_markup=contact_kb())

@bot.message_handler(commands=["setdelay"])
def cmd_setdelay(message):
    track_entity(message)
    if message.chat.type != "private" or not is_staff(message):
        return
    parts = (message.text or "").strip().split()
    if len(parts) < 2 or not parts[1].isdigit():
        bot.send_message(message.chat.id, "သုံးနည်း: <code>/setdelay 2</code> (0 မှ 60 စက္ကန့်အတွင်း)")
        return
    val = max(0, min(60, int(parts[1])))
    db = load_db()
    db["delay_sec"] = val
    save_db(db)
    bot.send_message(message.chat.id, f"✅ Share delay ကို <code>{val}</code> စက္ကန့် သတ်မှတ်ပြီးပါပြီ။")

@bot.message_handler(
    content_types=["new_chat_members", "text", "photo", "video", "document", "audio", "voice", "animation", "sticker"],
    func=lambda m: m.chat.type in ["group", "supergroup"],
)
def on_group_activity(message):
    track_entity(message)

def share_to_bot_groups(sender_chat_id, uid, kind, text="", file_id="", from_chat_id=None, message_id=None):
    if uid in ACTIVE_SHARES:
        bot.send_message(sender_chat_id, "⏳ Share လုပ်နေဆဲ ဖြစ်ပါသည်။ ခဏစောင့်ပါ။")
        return
    ACTIVE_SHARES.add(uid)
    wait = bot.send_message(sender_chat_id, "⚡ Group များဆီ Share နေပါတယ်...")
    try:
        db = load_db()
        group_ids = list(db.get("groups", []))
        user_added_gids = get_all_user_added_groups(db)
        total_user_slots = get_total_user_group_slots(db)
        g_profiles = db.get("group_profiles", {})
        delay_sec = max(0, min(60, int(db.get("delay_sec", DEFAULT_DELAY_SEC))))
        total_groups = len(group_ids)
        shared_items = []
        failed_items = []

        for idx, gid in enumerate(group_ids):
            try:
                if kind == "forward" and from_chat_id and message_id:
                    try:
                        bot.forward_message(gid, from_chat_id, message_id)
                    except Exception:
                        bot.copy_message(gid, sender_chat_id, message_id)
                elif kind == "photo" and file_id:
                    bot.send_photo(gid, file_id, caption=text or None)
                elif kind == "video" and file_id:
                    bot.send_video(gid, file_id, caption=text or None)
                elif kind == "document" and file_id:
                    bot.send_document(gid, file_id, caption=text or None)
                elif kind == "animation" and file_id:
                    bot.send_animation(gid, file_id, caption=text or None)
                elif kind == "text" and text:
                    bot.send_message(gid, text)
                else:
                    bot.copy_message(gid, sender_chat_id, message_id)
                shared_items.append(format_group_label(gid, g_profiles))
            except Exception:
                failed_items.append(format_group_label(gid, g_profiles))

            if delay_sec > 0 and idx < total_groups - 1:
                time.sleep(delay_sec)

        report_lines = [
            "💬 <b>BOT CHAT • SHARE REPORT</b>\n",
            f"👤 <b>User များ ထည့်ထားသော Group ပေါင်းစု:</b> <code>{total_user_slots}</code> ခု",
            f"📥 <b>Group စုစုပေါင်း:</b> <code>{total_groups}</code> ခု",
            f"📤 <b>Share ပြီးသော Group:</b> <code>{len(shared_items)}</code> ခု",
            f"⚠️ <b>မရောက်သော Group:</b> <code>{len(failed_items)}</code> ခု",
        ]

        if user_added_gids:
            report_lines.append("\n👤 <b>User ထည့်ထားသော Group များ:</b>")
            for i, gid in enumerate(user_added_gids, 1):
                report_lines.append(f"{i}. {format_group_label(gid, g_profiles)}")

        if shared_items:
            report_lines.append("\n📤 <b>Share ရောက်သော Group များ:</b>")
            for i, item in enumerate(shared_items, 1):
                report_lines.append(f"{i}. {item}")

        if failed_items:
            report_lines.append("\n⚠️ <b>မရောက်သော Group များ:</b>")
            for i, item in enumerate(failed_items, 1):
                report_lines.append(f"{i}. {item}")

        if total_groups == 0:
            report_lines.append("\nℹ️ Group မှတ်မိမထားသေးပါ။ Group ထဲ စာတစ်ကြောင်း ရိုက်ထည့်ပြီး ထပ်စမ်းပါ။")

        report_lines.append("\n🔒 စိတ်ချလက်ခံ အသုံးပြုနိုင်ပါသည်။")
        full_report = "\n".join(report_lines)

        try:
            bot.delete_message(sender_chat_id, wait.message_id)
        except Exception:
            pass
        send_long_text(sender_chat_id, full_report, reply_markup=contact_kb())
    finally:
        ACTIVE_SHARES.discard(uid)

@bot.message_handler(
    content_types=["text", "photo", "video", "document", "audio", "voice", "animation", "sticker"],
    func=lambda m: m.chat.type == "private",
)
def on_private_message(message):
    track_entity(message)
    uid = message.from_user.id
    if message.content_type == "text" and message.text.startswith("/"):
        return

    is_forwarded = bool(
        getattr(message, "forward_from", None)
        or getattr(message, "forward_from_chat", None)
        or getattr(message, "forward_sender_name", None)
    )

    if is_forwarded:
        src_chat = (
            getattr(getattr(message, "forward_from_chat", None), "id", None)
            or getattr(getattr(message, "forward_from", None), "id", None)
            or message.chat.id
        )
        src_msg_id = getattr(message, "forward_from_message_id", None) or message.message_id
        share_to_bot_groups(message.chat.id, uid, "forward", from_chat_id=src_chat, message_id=src_msg_id)
        return
    if message.content_type == "photo" and message.photo:
        share_to_bot_groups(message.chat.id, uid, "photo", text=(message.caption or "").strip(), file_id=message.photo[-1].file_id, message_id=message.message_id)
        return
    if message.content_type == "video" and message.video:
        share_to_bot_groups(message.chat.id, uid, "video", text=(message.caption or "").strip(), file_id=message.video.file_id, message_id=message.message_id)
        return
    if message.content_type == "document" and message.document:
        share_to_bot_groups(message.chat.id, uid, "document", text=(message.caption or "").strip(), file_id=message.document.file_id, message_id=message.message_id)
        return
    if message.content_type == "animation" and message.animation:
        share_to_bot_groups(message.chat.id, uid, "animation", text=(message.caption or "").strip(), file_id=message.animation.file_id, message_id=message.message_id)
        return
    if message.content_type == "text" and message.text.strip():
        share_to_bot_groups(message.chat.id, uid, "text", text=message.text.strip(), message_id=message.message_id)
        return

    share_to_bot_groups(message.chat.id, uid, "copy", from_chat_id=message.chat.id, message_id=message.message_id)

if __name__ == "__main__":
    print("Seller Bot is running...")
    bot.infinity_polling(skip_pending=True)
