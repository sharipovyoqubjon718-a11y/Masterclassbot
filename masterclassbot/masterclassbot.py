import os
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

def start_health_server():
    port = int(os.getenv("PORT", "10000"))
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")
        def log_message(self, *args):
            pass
    threading.Thread(
        target=lambda: HTTPServer(("0.0.0.0", port), Handler).serve_forever(),
        daemon=True,
    ).start()

BOT_TOKEN = os.getenv("BOT_TOKEN", "TOKEN_AZ_BOTFATHER")
ADMIN_ID = int(os.getenv("ADMIN_ID", "8820954428"))
PAYMENT_PHONE = "988078169"
PRICE = "10 сомонӣ"
EVENT_DATE = "5-уми январ"
MASTERCLASS_INFO = (
    f"🎬 МАСТЕР-КЛАСС: ВИДЕО БО ЗЕҲНИ СУНЪӢ\n"
    f"• Сохтани видео бо кумаки ChatGPT ва абзорҳои AI\n"
    f"• Гирифтани бисёр AI-ҳои премиум ба сурати ройгон/камхарҷ\n"
    f"• Сана: {EVENT_DATE}\n"
    f"• Нарх: {PRICE}"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.getenv("DB_PATH", os.path.join(BASE_DIR, "masterclass_clean.db"))
db_dir = os.path.dirname(DB_PATH)
if db_dir:
    os.makedirs(db_dir, exist_ok=True)

conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
cur = conn.cursor()
cur.execute("CREATE TABLE IF NOT EXISTS users (chat_id INTEGER PRIMARY KEY, username TEXT, full_name TEXT, step TEXT DEFAULT 'start', status TEXT DEFAULT 'new')")
conn.commit()
bot = telebot.TeleBot(BOT_TOKEN)

def get_user(cid):
    cur.execute("SELECT chat_id, username, full_name, step, status FROM users WHERE chat_id = ?", (cid,))
    return cur.fetchone()

def set_step(cid, step): cur.execute("UPDATE users SET step = ? WHERE chat_id = ?", (step, cid)); conn.commit()
def set_status(cid, st): cur.execute("UPDATE users SET status = ? WHERE chat_id = ?", (st, cid)); conn.commit()
def get_paid_users(): cur.execute("SELECT chat_id, full_name, username FROM users WHERE status = 'paid'"); return cur.fetchall()
def pay_button_kb(): return InlineKeyboardMarkup().add(InlineKeyboardButton("💳 Пардохт кардан", callback_data="pay_menu"))
def dc_button_kb(): return InlineKeyboardMarkup().add(InlineKeyboardButton("🏦 Dushanbe City", callback_data="pay_dc"))
def decision_kb(cid): return InlineKeyboardMarkup().row(InlineKeyboardButton("1. ✅ Тасдиқ кардан", callback_data=f"approve:{cid}"), InlineKeyboardButton("2. ❌ Рад кардан", callback_data=f"reject:{cid}"))

def forward_receipt_to_admin(message, file_id, is_document):
    u, cid = message.from_user, message.chat.id
    user = get_user(cid)
    name = user[2] if user and user[2] else (u.full_name or "Номаълум")
    if (user[4] if user else "new") == "paid":
        bot.send_message(cid, f"Шумо сабт шудаед, рӯзи {EVENT_DATE} ба шумо меравад линки иштирок."); return
    set_status(cid, "pending"); set_step(cid, "done_pending")
    cap = f"🧾 Чек барои санҷиш (Dushanbe City)\n👤 Ном ва насаб: {name}\n🔗 Username: @{u.username or 'нест'}\n🆔 Chat ID: {cid}\n💰 Маблағ: {PRICE}"
    try:
        (bot.send_document if is_document else bot.send_photo)(ADMIN_ID, file_id, caption=cap, reply_markup=decision_kb(cid))
    except Exception as e:
        print(f"[ERROR] {e}"); bot.send_message(cid, "⚠️ Хатогӣ ҳангоми фиристодани чек ба админ."); return
    bot.send_message(cid, "⏳ Чеки шумо ба админ фиристода шуд. Пас аз тасдиқ хабар мегиред.")

@bot.message_handler(commands=["start"])
def cmd_start(m):
    u, cid = m.from_user, m.chat.id
    cur.execute("INSERT INTO users (chat_id, username, full_name, step, status) VALUES (?, ?, NULL, 'waiting_name', 'new') ON CONFLICT(chat_id) DO UPDATE SET username = excluded.username, step = CASE WHEN status = 'paid' THEN status ELSE 'waiting_name' END", (cid, u.username or ""))
    conn.commit()
    bot.send_message(cid, f"{MASTERCLASS_INFO}\n\nБарои сабти ном ном ва насаби худро нависед:")

@bot.callback_query_handler(func=lambda c: c.data == "pay_menu")
def on_pay_menu(c): bot.answer_callback_query(c.id); bot.send_message(c.message.chat.id, f"Маблағи пардохт: {PRICE}\nУсули пардохтро интихоб кунед:", reply_markup=dc_button_kb())

@bot.callback_query_handler(func=lambda c: c.data == "pay_dc")
def on_pay_dc(c):
    cid = c.message.chat.id; user = get_user(cid); name = user[2] if user and user[2] else "Иштирокчӣ"
    set_step(cid, "waiting_receipt"); bot.answer_callback_query(c.id)
    bot.send_message(cid, f"🏦 Dushanbe City\n👤 Иштирокчӣ: {name}\n📱 Рақам барои пардохт: {PAYMENT_PHONE}\n💰 Маблағ: {PRICE}\n\nПас аз пардохт чек (скриншот)-ро дар ҳамин бот равон кунед.")

@bot.message_handler(content_types=["photo"])
def on_photo(m): forward_receipt_to_admin(m, m.photo[-1].file_id, False)

@bot.message_handler(content_types=["document"])
def on_doc(m):
    if (m.document.mime_type or "").lower().startswith("image/"): forward_receipt_to_admin(m, m.document.file_id, True)
    else: bot.send_message(m.chat.id, "Лутфан расми чекро (PNG/JPG) фиристед.")

@bot.callback_query_handler(func=lambda c: c.data.startswith(("approve:", "reject:")))
def on_decision(c):
    if c.from_user.id != ADMIN_ID: bot.answer_callback_query(c.id, "Танҳо админ ҳуқуқ дорад.", show_alert=True); return
    act, tid = c.data.split(":", 1); tid = int(tid)
    if act == "approve":
        set_status(tid, "paid")
        try: bot.send_message(tid, f"Шумо сабт шудед, рӯзи {EVENT_DATE} ба шумо меравад линки иштирок.")
        except Exception as e: print(f"[ERROR] {e}")
        tag = "\n\n✅ 1. ТАСДИҚ КАРДА ШУД"
    else:
        set_status(tid, "rejected")
        try: bot.send_message(tid, "❌ Чеки шумо рад карда шуд. Дубора пардохт карда, чек фиристед.", reply_markup=pay_button_kb())
        except Exception as e: print(f"[ERROR] {e}")
        tag = "\n\n❌ 2. РАД КАРДА ШУД"
    try:
        if c.message.caption is not None: bot.edit_message_caption(c.message.caption + tag, c.message.chat.id, c.message.message_id)
        else: bot.edit_message_text((c.message.text or "Чек") + tag, c.message.chat.id, c.message.message_id)
    except Exception as e: print(f"[ERROR] {e}")
    bot.answer_callback_query(c.id, "Анҷом ёфт.")

@bot.message_handler(commands=["paid_list"])
def cmd_paid_list(m):
    if m.from_user.id != ADMIN_ID: bot.send_message(m.chat.id, "⛔ Дастрасӣ нест."); return
    paid = get_paid_users()
    bot.send_message(m.chat.id, "Рӯйхати пардохткардаҳо холӣ аст." if not paid else "📋 Рӯйхати пардохткардаҳо:\n\n" + "\n".join(f"{i+1}. {n} (@{u or 'нест'}) — {cid}" for i,(cid,n,u) in enumerate(paid)))

@bot.message_handler(commands=["remove_paid"])
def cmd_remove_paid(m):
    if m.from_user.id != ADMIN_ID: bot.send_message(m.chat.id, "⛔ Дастрасӣ нест."); return
    p = m.text.split(maxsplit=1)
    if len(p) < 2 or not p[1].strip().isdigit(): bot.send_message(m.chat.id, "Истифода: /remove_paid <chat_id>"); return
    tid = int(p[1].strip()); cur.execute("UPDATE users SET status = 'new', step = 'waiting_name' WHERE chat_id = ?", (tid,)); conn.commit()
    bot.send_message(m.chat.id, f"🗑 Истифодабарандаи {tid} бароварда шуд.")

@bot.message_handler(commands=["clear_paid"])
def cmd_clear_paid(m):
    if m.from_user.id != ADMIN_ID: bot.send_message(m.chat.id, "⛔ Дастрасӣ нест."); return
    cur.execute("UPDATE users SET status = 'new', step = 'waiting_name' WHERE status = 'paid'"); n = cur.rowcount; conn.commit()
    bot.send_message(m.chat.id, f"🗑 Рӯйхати пардохткардаҳо тоза карда шуд (тағйир ёфт: {n}).")

@bot.message_handler(commands=["send_link"])
def cmd_send_link(m):
    if m.from_user.id != ADMIN_ID: bot.send_message(m.chat.id, "⛔ Дастрасӣ нест."); return
    p = m.text.split(maxsplit=1)
    if len(p) < 2 or not p[1].startswith("http"): bot.send_message(m.chat.id, "Истифода: /send_link https://..."); return
    link, paid, sent = p[1].strip(), get_paid_users(), 0
    for cid, name, _ in paid:
        try: bot.send_message(cid, f"🎥 Мастер-класс пас аз 10 дақиқа оғоз мешавад!\nСалом, {name}! Линки вуруд:\n{link}"); sent += 1; time.sleep(0.08)
        except Exception as e: print(f"[ERROR] {e}")
    bot.send_message(m.chat.id, f"📤 Линк ба {sent} аз {len(paid)} пардохткарда фиристода шуд.")

@bot.message_handler(func=lambda m: m.content_type == "text" and not m.text.startswith("/"))
def on_text(m):
    u, cid = m.from_user, m.chat.id; user = get_user(cid); step = user[3] if user else "waiting_name"
    if step == "waiting_name":
        name = m.text.strip()
        cur.execute("INSERT INTO users (chat_id, username, full_name, step, status) VALUES (?, ?, ?, 'ready_to_pay', 'new') ON CONFLICT(chat_id) DO UPDATE SET username = excluded.username, full_name = excluded.full_name, step = CASE WHEN status = 'paid' THEN status ELSE 'ready_to_pay' END", (cid, u.username or "", name))
        conn.commit(); bot.send_message(cid, f"Ташаккур, {name}! Барои идома тугмаи пардохтро пахш кунед:", reply_markup=pay_button_kb())
    else: bot.send_message(cid, "Барои пардохт тугмаи поёнро пахш кунед ё /start фиристед.", reply_markup=pay_button_kb())

if __name__ == "__main__":
    print(f"Bot started. ADMIN_ID={ADMIN_ID}, DB={DB_PATH}")
    start_health_server()
    bot.infinity_polling(skip_pending=True)
