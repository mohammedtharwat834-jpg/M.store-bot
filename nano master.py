import telebot
import sqlite3
from telebot import types
import time

# --- الإعدادات الأساسية ---
BOT_TOKEN = "8766232139:AAGbgPsVXvbzA6ntCMFjdsMsyFFpBcrMiIU"
ADMIN_ID = "6750410996"
CHANNEL_USER = "jdjdie83iwo" 
CHANNEL_URL = "https://t.me/jdjdie83iwo"

# الرابط المباشر الصحيح لصورتك
PHOTO_URL = "https://i.ibb.co/6R4BtsfJL/image.jpg" 

bot = telebot.TeleBot(BOT_TOKEN, threaded=False)

# --- نظام قاعدة البيانات ---
def db_query(query, params=(), fetch=False):
    conn = sqlite3.connect('hacker_pro.db')
    cursor = conn.cursor()
    cursor.execute(query, params)
    data = cursor.fetchall() if fetch else None
    conn.commit()
    conn.close()
    return data

def init_db():
    db_query("CREATE TABLE IF NOT EXISTS users (user_id TEXT UNIQUE, points INTEGER DEFAULT 0, requests_made INTEGER DEFAULT 0, referred_by TEXT)")
    db_query("CREATE TABLE IF NOT EXISTS cats (name TEXT UNIQUE)")
    db_query("CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY, cat TEXT, file_id TEXT, title TEXT)")
    db_query("CREATE TABLE IF NOT EXISTS settings (key TEXT UNIQUE, value TEXT)")
    db_query("INSERT OR IGNORE INTO settings VALUES ('sub', 'on')")

# --- فحص الاشتراك الإجباري ---
def check_sub(user_id):
    sub_status = db_query("SELECT value FROM settings WHERE key='sub'", fetch=True)[0][0]
    if sub_status == 'off' or str(user_id) == ADMIN_ID: return True
    try:
        status = bot.get_chat_member(f"@{CHANNEL_USER}", user_id).status
        return status in ['member', 'administrator', 'creator']
    except: return False

# --- تحديد الرتبة ---
def get_rank(p):
    if p < 50: return "مبتدئ 🌱"
    elif p < 200: return "محترف ⚡"
    else: return "ماستر 👑"

# --- القائمة الرئيسية ---
def main_menu(user_id):
    res = db_query("SELECT points, requests_made FROM users WHERE user_id=?", (str(user_id),), fetch=True)[0]
    p, req = res
    rank = get_rank(p)
    markup = types.InlineKeyboardMarkup(row_width=2)
    cats = db_query("SELECT name FROM cats", fetch=True)
    for c in cats:
        markup.add(types.InlineKeyboardButton(text=f"📂 {c[0]}", callback_data=f"v_{c[0]}"))
    
    markup.add(
        types.InlineKeyboardButton(text="🔍 بحث", callback_data="search_start"),
        types.InlineKeyboardButton(text="💰 جمع نقاط", callback_data="my_link")
    )
    markup.add(types.InlineKeyboardButton(text="📥 طلب سكريبت", callback_data="req_script"))
    markup.add(types.InlineKeyboardButton(text="👤 حسابي", callback_data="my_account"))
    if str(user_id) == ADMIN_ID:
        markup.add(types.InlineKeyboardButton(text="💾 نسخة احتياطية (DB)", callback_data="backup_db"))
    return markup, p, rank, req

@bot.message_handler(commands=['start'])
def start(message):
    user_id = str(message.chat.id)
    ref = message.text.split()[1] if len(message.text.split()) > 1 else None
    
    # التأكد من وجود المستخدم في القاعدة
    if not db_query("SELECT user_id FROM users WHERE user_id=?", (user_id,), fetch=True):
        db_query("INSERT INTO users (user_id, referred_by) VALUES (?, ?)", (user_id, ref))
        if ref and ref != user_id:
            db_query("UPDATE users SET points = points + 5 WHERE user_id=?", (ref,))
            try: bot.send_message(ref, "<b>✅ رفيق جديد انضم من رابطك! حصلت على +5 نقاط.</b>", parse_mode="HTML")
            except: pass

    # فحص الاشتراك
    if not check_sub(user_id):
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("📢 انضم للقناة الآن", url=CHANNEL_URL))
        markup.add(types.InlineKeyboardButton("🔄 تفعيل الحساب", callback_data="check_sub_again"))
        return bot.send_message(user_id, "<b>⚠️ عذراً! يجب الاشتراك في القناة أولاً لاستخدام المتجر.</b>", parse_mode="HTML", reply_markup=markup)

    m, p, r, req = main_menu(user_id)
    welcome = (f"<b>─── 💠 M.THARWAT STORE 💠 ───</b>\n\n"
               f"👋 أهلاً بك: <code>{message.from_user.first_name}</code>\n"
               f"🏅 رتبتك: <b>{r}</b>\n"
               f"💰 رصيدك: <b>{p} نقطة</b>\n\n"
               f"<i>تصفح الأقسام وحمل أقوى السكريبتات مجاناً:</i>")
    
    try:
        # إرسال الصورة مع النص الترحيبي
        bot.send_photo(user_id, PHOTO_URL, caption=welcome, parse_mode="HTML", reply_markup=m)
    except Exception as e:
        # لو الصورة فيها مشكلة يرسل نص فقط عشان البوت ما يقفش
        bot.send_message(user_id, welcome, parse_mode="HTML", reply_markup=m)

@bot.callback_query_handler(func=lambda call: True)
def handle_calls(call):
    uid = str(call.message.chat.id)
    
    if call.data == "check_sub_again":
        if check_sub(uid):
            bot.delete_message(uid, call.message.message_id)
            start(call.message)
        else:
            bot.answer_callback_query(call.id, "❌ لم تشترك بعد في القناة!", show_alert=True)

    elif call.data == "backup_db" and uid == ADMIN_ID:
        with open("hacker_pro.db", "rb") as db_file:
            bot.send_document(ADMIN_ID, db_file, caption="<b>✅ نسخة احتياطية للقاعدة</b>")

    elif call.data == "req_script":
        msg = bot.send_message(uid, "<b>📥 اكتب اسم السكريبت الذي تريده بالتفصيل:</b>", parse_mode="HTML")
        bot.register_next_step_handler(msg, send_req_to_admin)

    elif call.data.startswith("reply_"):
        target_id = call.data.split("_")[1]
        msg = bot.send_message(ADMIN_ID, "<b>✍️ اكتب ردك للمستخدم:</b>", parse_mode="HTML")
        bot.register_next_step_handler(msg, lambda m: bot.send_message(target_id, f"<b>👨‍💻 رد من المطور محمد ثروت:\n\n{m.text}</b>", parse_mode="HTML"))

    elif call.data == "my_account":
        m, p, r, req = main_menu(uid)
        bot.send_message(uid, f"<b>─── 💠 PROFILE 💠 ───\n\n👤 الاسم: {call.from_user.first_name}\n🆔 ID: <code>{uid}</code>\n💰 النقاط: {p}\n🥇 الرتبة: {r}\n📊 طلباتك: {req}</b>", parse_mode="HTML")

    elif call.data == "my_link":
        link = f"https://t.me/{bot.get_me().username}?start={uid}"
        bot.send_message(uid, f"<b>🔗 رابط دعوتك الخاص:\n\n<code>{link}</code>\n\nشارك الرابط واحصل على 5 نقاط عن كل شخص!</b>", parse_mode="HTML")

    elif call.data.startswith("v_"):
        cat = call.data[2:]
        files = db_query("SELECT file_id, title FROM files WHERE cat=?", (cat,), fetch=True)
        if not files: return bot.answer_callback_query(call.id, "القسم فارغ!")
        for f in files: bot.send_document(uid, f[0], caption=f"<b>📄 {f[1]}</b>", parse_mode="HTML")

def send_req_to_admin(message):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("📩 رد عليه", callback_data=f"reply_{message.chat.id}"))
    bot.send_message(ADMIN_ID, f"<b>📥 طلب جديد من:</b> <code>{message.chat.id}</code>\n\n<b>الطلب:</b> {message.text}", parse_mode="HTML", reply_markup=markup)
    db_query("UPDATE users SET requests_made = requests_made + 1 WHERE user_id=?", (str(message.chat.id),))
    bot.send_message(message.chat.id, "<b>✅ تم إرسال طلبك، سيتم الرد عليك قريباً.</b>", parse_mode="HTML")

if __name__ == "__main__":
    init_db()
    print("M.Tharwat Store V15 is LIVE!")
    bot.polling(none_stop=True)








pip3 install --user pyTelegramBotAPI
