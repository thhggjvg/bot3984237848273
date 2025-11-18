import asyncio
import random
import sqlite3
import re
from aiogram import Bot, Dispatcher, F
from aiogram.client.bot import DefaultBotProperties
from aiogram.filters import Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, PreCheckoutQuery, LabeledPrice
from aiogram.enums import ParseMode

API_TOKEN = '8127604404:AAG0-8HEQD0gI5MhViOBVYDyUl8GZUkT_-c'
GROUP_ID = -4756277227
OWNER_ID = 7210276147
CHANNEL_ID = -1002812432791

conn = sqlite3.connect('botnet.db', check_same_thread=False)
cursor = conn.cursor()
cursor.execute('''CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    referrer_id INTEGER,
    ref_points INTEGER DEFAULT 0,
    code TEXT,
    ref_code TEXT UNIQUE,
    ref_message_id INTEGER
)''')
try:
    cursor.execute('ALTER TABLE users ADD COLUMN ref_message_id INTEGER')
    conn.commit()
except sqlite3.OperationalError:
    pass
cursor.execute('CREATE TABLE IF NOT EXISTS ref_history (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, action TEXT, amount INTEGER, reason TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)')
cursor.execute('CREATE TABLE IF NOT EXISTS purchases (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, type TEXT, amount INTEGER, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)')
conn.commit()

bot = Bot(token=API_TOKEN, default=DefaultBotProperties(parse_mode='HTML'))
dp = Dispatcher()

BOT_USERNAME = None
BOT_ID = None

users_waiting_message = set()
users_waiting_sticker = set()
users_waiting_free_sticker = set()
users_waiting_sticker_example = set()
users_waiting_review = set()
pending_messages = {}
pending_confirmation = set()
code_to_user = {}
blocked_users = set()
code_entry = {}
pending_sticker = {}

commands_list = ['/start', '/nn', '/nc', '/list', '.rp', '/check', '/stats']

def get_ref_points(user_id):
    cursor.execute('SELECT ref_points FROM users WHERE user_id = ?', (user_id,))
    row = cursor.fetchone()
    if row is not None:
        return row[0] or 0
    cursor.execute('INSERT INTO users (user_id, ref_points) VALUES (?, 0)', (user_id,))
    conn.commit()
    return 0

def update_ref_points(user_id, delta):
    cursor.execute('UPDATE users SET ref_points = ref_points + ? WHERE user_id = ?', (delta, user_id))
    if cursor.rowcount == 0:
        cursor.execute('INSERT INTO users (user_id, ref_points) VALUES (?, ?)', (user_id, delta))
    conn.commit()

def get_referrer(user_id):
    cursor.execute('SELECT referrer_id FROM users WHERE user_id = ?', (user_id,))
    row = cursor.fetchone()
    return row[0] if row else None

def set_referrer(user_id, ref_id):
    cursor.execute('UPDATE users SET referrer_id = ? WHERE user_id = ?', (ref_id, user_id))
    if cursor.rowcount == 0:
        cursor.execute('INSERT INTO users (user_id, referrer_id) VALUES (?, ?)', (user_id, ref_id))
    conn.commit()

def count_refs(user_id):
    cursor.execute('SELECT COUNT(*) FROM users WHERE referrer_id = ?', (user_id,))
    return cursor.fetchone()[0]

def add_history(user_id, action, amount, reason):
    cursor.execute('INSERT INTO ref_history (user_id, action, amount, reason) VALUES (?, ?, ?, ?)', (user_id, action, amount, reason))
    conn.commit()

def insert_purchase(user_id, typ, amt):
    cursor.execute('INSERT INTO purchases (user_id, type, amount) VALUES (?, ?, ?)', (user_id, typ, amt))
    conn.commit()

def get_user_code(user_id):
    cursor.execute('SELECT code FROM users WHERE user_id = ?', (user_id,))
    row = cursor.fetchone()
    code = row[0] if row else None
    if code is None:
        code = str(random.randint(1000, 9999))
        cursor.execute('UPDATE users SET code = ? WHERE user_id = ?', (code, user_id))
        if cursor.rowcount == 0:
            cursor.execute('INSERT INTO users (user_id, code) VALUES (?, ?)', (user_id, code))
        conn.commit()
    return code

def get_ref_code(user_id):
    cursor.execute('SELECT ref_code FROM users WHERE user_id = ?', (user_id,))
    row = cursor.fetchone()
    code = row[0] if row else None
    if code is None:
        code = str(random.randint(100000, 999999))
        while True:
            cursor.execute('SELECT user_id FROM users WHERE ref_code = ?', (code,))
            if not cursor.fetchone():
                break
            code = str(random.randint(100000, 999999))
        cursor.execute('UPDATE users SET ref_code = ? WHERE user_id = ?', (code, user_id))
        if cursor.rowcount == 0:
            cursor.execute('INSERT INTO users (user_id, ref_code) VALUES (?, ?)', (user_id, code))
        conn.commit()
    return code

def find_user_by_ref_code(ref_code):
    cursor.execute('SELECT user_id FROM users WHERE ref_code = ?', (ref_code,))
    row = cursor.fetchone()
    return row[0] if row else None

def make_start_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Написать сообщение", callback_data="write_msg")],
        [InlineKeyboardButton(text="Стикер пак", callback_data="signal")]
    ])

def make_confirmation_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Да", callback_data="confirm_yes"),
            InlineKeyboardButton(text="Нет", callback_data="confirm_no")
        ]
    ])

def make_digit_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="1", callback_data="digit_1"),
            InlineKeyboardButton(text="2", callback_data="digit_2"),
            InlineKeyboardButton(text="3", callback_data="digit_3")
        ],
        [
            InlineKeyboardButton(text="4", callback_data="digit_4"),
            InlineKeyboardButton(text="5", callback_data="digit_5"),
            InlineKeyboardButton(text="6", callback_data="digit_6")
        ],
        [
            InlineKeyboardButton(text="7", callback_data="digit_7"),
            InlineKeyboardButton(text="8", callback_data="digit_8"),
            InlineKeyboardButton(text="9", callback_data="digit_9")
        ],
        [
            InlineKeyboardButton(text="0", callback_data="digit_0")
        ]
    ])

def make_signal_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Как заказать", callback_data="how_to_order")],
        [InlineKeyboardButton(text="Посмотреть набор стикеров", url="https://t.me/addstickers/pokupka_4134f_by_TgEmodziBot")],
        [InlineKeyboardButton(text="Реферальная система", callback_data="referral_system")],
        [InlineKeyboardButton(text="Отзывы", callback_data="reviews")],
        [InlineKeyboardButton(text="Прочее", callback_data="other")],
        [InlineKeyboardButton(text="Назад", callback_data="back_to_menu")]
    ])

def make_write_msg_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Назад", callback_data="back_from_write_msg")]
    ])

def make_after_balance_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Баланс", callback_data="show_profile")],
        [InlineKeyboardButton(text="История", callback_data="show_history")],
        [InlineKeyboardButton(text="Главное меню", callback_data="back_to_menu")]
    ])

def make_other_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Профиль", callback_data="show_profile")],
        [InlineKeyboardButton(text="История", callback_data="show_history")],
        [InlineKeyboardButton(text="Назад", callback_data="back_to_menu")]
    ])

def make_reviews_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Посмотреть отзывы", url="https://t.me/otzivizamewrez")],
        [InlineKeyboardButton(text="Написать отзыв", callback_data="write_review")],
        [InlineKeyboardButton(text="Назад", callback_data="back_to_signal")]
    ])

def make_understand_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Понятно", callback_data="understand")]
    ])

async def send_group_message(text):
    try:
        await bot.send_message(GROUP_ID, text)
    except Exception as e:
        print(f"Не удалось отправить сообщение: {e}")

async def send_main_menu(chat_id, send_sticker=False):
    if send_sticker:
        await bot.send_sticker(chat_id=chat_id, sticker="CAACAgIAAxkBAhs1QWh0uRrITcz99GulPJU00KDuYfTFAAIHhAAC5ISgS47REfX0ldRQNgQ")
    await bot.send_message(chat_id=chat_id, text="Здравствуйте! Выберите действие:", reply_markup=make_start_keyboard())

@dp.message(lambda m: m.from_user.id in blocked_users)
async def blocked_message(message: Message):
    await message.answer("Вас заблокировали, у вас нет прав на использование бота")

@dp.callback_query(lambda c: c.from_user.id in blocked_users)
async def blocked_callback(call: CallbackQuery):
    await call.answer("Вас заблокировали, у вас нет прав на использование бота", show_alert=True)

@dp.message(Command(commands=['start']))
async def cmd_start(message: Message):
    uid = message.from_user.id
    cursor.execute('SELECT user_id FROM users WHERE user_id = ?', (uid,))
    is_new = cursor.fetchone() is None
    if is_new:
        user_name = message.from_user.full_name
        user_username = message.from_user.username or ''
        await send_group_message(f"Первый раз нажал /start: {user_name} @{user_username} ID: {uid}")
        cursor.execute('INSERT INTO users (user_id, ref_points) VALUES (?, 0)', (uid,))
        conn.commit()
    parts = message.text.split()
    if len(parts) > 1:
        payload = parts[1]
        referrer_id = find_user_by_ref_code(payload)
        if referrer_id:
            current_ref = get_referrer(uid)
            if current_ref is None:
                set_referrer(uid, referrer_id)
                try:
                    referrer_chat = await bot.get_chat(referrer_id)
                    referrer_name = referrer_chat.full_name
                except Exception:
                    referrer_name = str(referrer_id)
                await message.answer(f"Вы теперь реферал: {referrer_name}")
                user_name = message.from_user.full_name
                await bot.send_message(referrer_id, f"У вас +1 реферал {user_name}")
                user_username = message.from_user.username or ''
                await send_group_message(f"ID: {uid} Username: @{user_username} {user_name} зашел по рефке {referrer_name}\nвсего рефов {count_refs(referrer_id)}\nСсылка: https://t.me/{BOT_USERNAME}?start={get_ref_code(referrer_id)}")
    users_waiting_message.discard(uid)
    users_waiting_sticker.discard(uid)
    users_waiting_free_sticker.discard(uid)
    users_waiting_sticker_example.discard(uid)
    users_waiting_review.discard(uid)
    pending_confirmation.discard(uid)
    pending_messages.pop(uid, None)
    code_entry.pop(uid, None)
    await send_main_menu(message.chat.id, send_sticker=is_new)

@dp.message(Command(commands=['nn']))
async def cmd_block(message: Message):
    if message.from_user.id != OWNER_ID:
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) == 2 and parts[1].isdigit():
        uid = int(parts[1])
        blocked_users.add(uid)
        await message.reply(f"Пользователь {uid} заблокирован")

@dp.message(Command(commands=['nc']))
async def cmd_unblock(message: Message):
    if message.from_user.id != OWNER_ID:
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) == 2 and parts[1].isdigit():
        uid = int(parts[1])
        blocked_users.discard(uid)
        await message.reply(f"Пользователь {uid} разблокирован")

@dp.message(Command(commands=['list']))
async def cmd_list(message: Message):
    if message.from_user.id != OWNER_ID:
        return
    total = len(commands_list)
    blocked = len(blocked_users)
    await message.reply(f"Всего команд: {total}\nЗаблокировано пользователей: {blocked}")

@dp.message(Command(commands=['give']))
async def cmd_give(message: Message):
    if message.from_user.id != OWNER_ID:
        return
    parts = message.text.split()
    if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
        target = int(parts[1])
        num = int(parts[2])
        update_ref_points(target, num)
        add_history(target, 'начисление', num, 'админом за покупки рефералов')
        await bot.send_message(target, f"Вам начислили {num} монет за покупки ваших рефералов", reply_markup=make_understand_keyboard())
        await message.reply(f"Начислено {num} монет пользователю {target}")
    else:
        await message.reply("Формат: /give &lt;ид&gt; &lt;количество&gt;")

@dp.message(Command(commands=['ung']))
async def cmd_ung(message: Message):
    if message.from_user.id != OWNER_ID:
        return
    parts = message.text.split()
    if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
        target = int(parts[1])
        num = int(parts[2])
        update_ref_points(target, -num)
        add_history(target, 'списание', -num, 'админом')
        await bot.send_message(target, f"Админ снял {num} монет", reply_markup=make_understand_keyboard())
        await message.reply(f"Снято {num} монет с пользователя {target}")
    else:
        await message.reply("Формат: /ung &lt;ид&gt; &lt;количество&gt;")

@dp.message(Command(commands=['find']))
async def cmd_find(message: Message):
    if message.from_user.id != OWNER_ID:
        return
    parts = message.text.split()
    if len(parts) == 2 and parts[1].isdigit():
        target = int(parts[1])
        ref_points = get_ref_points(target)
        num_refs = count_refs(target)
        cursor.execute('SELECT COUNT(*) FROM purchases WHERE user_id IN (SELECT user_id FROM users WHERE referrer_id = ?)', (target,))
        purch_count = cursor.fetchone()[0]
        link = f"https://t.me/{BOT_USERNAME}?start={get_ref_code(target)}"
        text = f"ИД пользователя: {target}\nСсылка: {link}\nРефералов: {num_refs}\nПокупок рефералов: {purch_count}\nМонет: {ref_points}"
        await message.reply(text)
    else:
        await message.reply("Формат: /find &lt;ид&gt;")

@dp.message(Command(commands=['refgive']))
async def cmd_refgive(message: Message):
    if message.from_user.id != OWNER_ID:
        return
    parts = message.text.split()
    if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
        target = int(parts[1])
        ref_uid = int(parts[2])
        set_referrer(ref_uid, target)
        await message.reply(f"Установлен реферер {target} для {ref_uid}")
    else:
        await message.reply("Формат: /refgive &lt;ид_реферера&gt; &lt;ид_пользователя&gt;")

@dp.message(Command(commands=['refungive']))
async def cmd_refungive(message: Message):
    if message.from_user.id != OWNER_ID:
        return
    parts = message.text.split()
    if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
        ref_id = int(parts[1])
        ref_uid = int(parts[2])
        set_referrer(ref_uid, None)
        await message.reply(f"Удален реферер для {ref_uid}")
    else:
        await message.reply("Формат: /refungive &lt;ид_реферера&gt; &lt;ид_пользователя&gt;")

@dp.message(Command(commands=['ref']))
async def cmd_ref(message: Message):
    if message.from_user.id != OWNER_ID:
        return
    parts = message.text.split()
    if len(parts) == 2 and parts[1].isdigit():
        target = int(parts[1])
        cursor.execute('SELECT ref_message_id FROM users WHERE user_id = ?', (target,))
        row = cursor.fetchone()
        old_msg_id = row[0] if row else None
        if old_msg_id:
            try:
                await bot.delete_message(target, old_msg_id)
            except Exception:
                pass
        try:
            await bot.unpin_all_chat_messages(target)
        except Exception:
            pass
        new_code = str(random.randint(100000, 999999))
        while True:
            cursor.execute('SELECT user_id FROM users WHERE ref_code = ?', (new_code,))
            if not cursor.fetchone():
                break
            new_code = str(random.randint(100000, 999999))
        cursor.execute('UPDATE users SET ref_code = ?, ref_message_id = NULL WHERE user_id = ?', (new_code, target))
        conn.commit()
        link = f"https://t.me/{BOT_USERNAME}?start={new_code}"
        sent = await bot.send_message(target, f"Ваша новая реферальная ссылка: <code>{link}</code>", parse_mode=ParseMode.HTML)
        try:
            await bot.pin_chat_message(target, sent.message_id)
        except Exception:
            pass
        cursor.execute('UPDATE users SET ref_message_id = ? WHERE user_id = ?', (sent.message_id, target))
        conn.commit()
        await message.reply(f"Новая реферальная ссылка для {target}: {link}")
    else:
        await message.reply("Формат: /ref &lt;ид&gt;")

@dp.message(Command(commands=['res']))
async def cmd_res(message: Message):
    if message.from_user.id != OWNER_ID:
        return
    if message.chat.id != GROUP_ID:
        return
    parts = message.text.split()
    if len(parts) == 2 and parts[1].isdigit():
        target = int(parts[1])
        set_referrer(target, None)
        await message.reply(f"Реферер сброшен для {target}")
    else:
        await message.reply("Формат: /res &lt;ид&gt;")

@dp.message(Command(commands=['profile']))
async def cmd_profile(message: Message):
    uid = message.from_user.id
    points = get_ref_points(uid)
    refs = count_refs(uid)
    text = f"Профиль:\nМонеты: {points}\nРефералов: {refs}"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Магазин", callback_data="shop")],
        [InlineKeyboardButton(text="Назад", callback_data="back_to_menu")]
    ])
    await message.answer(text, reply_markup=keyboard)

@dp.message(Command(commands=['history']))
async def cmd_history(message: Message):
    uid = message.from_user.id
    cursor.execute('SELECT action, amount, reason, timestamp FROM ref_history WHERE user_id = ? ORDER BY timestamp DESC LIMIT 10', (uid,))
    rows = cursor.fetchall()
    if not rows:
        text = "Нет истории."
    else:
        text = "История:\n"
        action_trans = {'начисление': 'начисление', 'списание': 'списание'}
        reason_trans = {
            'админом за покупки рефералов': 'админом за покупки рефералов',
            'админом': 'админом',
            'покупка бесплатного стикера': 'покупка бесплатного стикера',
            'за покупку реферала': 'за покупку реферала'
        }
        for row in rows:
            action, amt, reason, ts = row
            act = action_trans.get(action, action)
            res = reason_trans.get(reason, reason)
            text += f"<code>{ts}</code>: {act} {amt} {res}\n"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Назад", callback_data="back_to_menu")]
    ])
    await message.answer(text, reply_markup=keyboard)

@dp.message(Command(commands=['shop']))
async def cmd_shop(message: Message):
    text = "Магазин:\nКупить бесплатный стикер за 2 монеты"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Купить", callback_data="buy_free_sticker")],
        [InlineKeyboardButton(text="Назад", callback_data="back_to_menu")]
    ])
    await message.answer(text, reply_markup=keyboard)

@dp.message(Command(commands=['check']))
async def cmd_check(message: Message):
    if message.from_user.id != OWNER_ID:
        return
    parts = message.text.split()
    if len(parts) == 2 and parts[1].isdigit():
        target = int(parts[1])
        referrer_id = get_referrer(target)
        if referrer_id:
            try:
                referrer_chat = await bot.get_chat(referrer_id)
                referrer_name = referrer_chat.full_name
            except Exception:
                referrer_name = str(referrer_id)
        else:
            referrer_name = "Не реферал"
        ref_points = get_ref_points(target)
        num_refs = count_refs(target)
        link = f"https://t.me/{BOT_USERNAME}?start={get_ref_code(target)}"
        cursor.execute('SELECT COUNT(*) FROM users')
        total = cursor.fetchone()[0]
        text = f"ИД: {target}\nРеферер: {referrer_name}\nМонеты: {ref_points}\nРефералов: {num_refs}\nСсылка: {link}\nВсего в боте: {total}"
        await message.reply(text)
    else:
        await message.reply("Формат: /check &lt;ид&gt;")

@dp.message(Command(commands=['stats']))
async def cmd_stats(message: Message):
    if message.chat.id != GROUP_ID:
        return
    cursor.execute('SELECT COUNT(*) FROM users')
    total = cursor.fetchone()[0]
    await message.reply(f"Всего уникальных пользователей: {total}")

@dp.message(Command(commands=['kl']))
async def cmd_kl(message: Message):
    if message.from_user.id != OWNER_ID:
        return
    if message.chat.id != GROUP_ID:
        return
    parts = message.text.split()
    if len(parts) == 2 and parts[1].isdigit():
        target_id = int(parts[1])
        try:
            link = f"tg://user?id={target_id}"
            keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Перейти", url=link)]])
            await message.reply("Вот аккаунт:", reply_markup=keyboard)
        except:
            await message.reply("Не удалось получить информацию")
    else:
        await message.reply("Формат: /kl &lt;ид&gt;")

@dp.callback_query(F.data == "write_msg")
async def on_write_msg(call: CallbackQuery):
    await call.answer()
    await call.message.edit_text("Напишите сообщение:", reply_markup=make_write_msg_keyboard())
    users_waiting_message.add(call.from_user.id)

@dp.callback_query(F.data == "back_from_write_msg")
async def on_back_from_write_msg(call: CallbackQuery):
    uid = call.from_user.id
    users_waiting_message.discard(uid)
    users_waiting_sticker.discard(uid)
    users_waiting_free_sticker.discard(uid)
    users_waiting_sticker_example.discard(uid)
    users_waiting_review.discard(uid)
    await call.answer()
    await send_main_menu(call.message.chat.id)

@dp.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery):
    await query.answer(ok=True)

@dp.message(F.successful_payment)
async def on_successful_payment(message: Message):
    uid = message.from_user.id
    data = pending_sticker.pop(uid, None)
    if data:
        nick = data['nick']
        sticker_id = data['sticker_id']
        user = message.from_user
        username = f"@{user.username}" if user.username else "(нет юзернейма)"
        code = get_user_code(uid)
        code_to_user[code] = uid
        await bot.send_message(
            chat_id=GROUP_ID,
            text=f"{user.full_name}\nИД: <code>{user.id}</code>\nЮзернейм: {username}\nкод: <code>{code}</code>\n\nЗаказ стикера: {nick}",
            parse_mode=ParseMode.HTML
        )
        await bot.send_sticker(GROUP_ID, sticker=sticker_id)
        await message.answer("Ваш заказ стикера отправлен.", reply_markup=make_understand_keyboard())
        insert_purchase(uid, 'sticker', 50)
        referrer = get_referrer(uid)
        if referrer:
            update_ref_points(referrer, 1)
            add_history(referrer, 'начисление', 1, 'за покупку реферала')
            await bot.send_message(referrer, "Ваш реферал купил стикер, вам +1 монета", reply_markup=make_understand_keyboard())
        await send_main_menu(message.chat.id)

@dp.message()
async def handle_message(message: Message):
    if message.from_user.is_bot:
        return
    uid = message.from_user.id
    if uid in users_waiting_message:
        if message.text:
            text = message.text
            pending_messages[uid] = {'type': 'text', 'text': text}
            users_waiting_message.remove(uid)
            pending_confirmation.add(uid)
            await message.answer(f"Ваше сообщение:\n<code>{text}</code>\nВы уверены?", reply_markup=make_confirmation_keyboard(), parse_mode=ParseMode.HTML)
        elif message.photo:
            photo_id = message.photo[-1].file_id
            caption = message.caption or ''
            pending_messages[uid] = {'type': 'photo', 'photo_id': photo_id, 'caption': caption}
            users_waiting_message.remove(uid)
            pending_confirmation.add(uid)
            await bot.send_photo(uid, photo=photo_id, caption=f"Ваше сообщение:\n{caption}\nВы уверены?", reply_markup=make_confirmation_keyboard(), parse_mode=ParseMode.HTML)
        elif message.video:
            video_id = message.video.file_id
            caption = message.caption or ''
            pending_messages[uid] = {'type': 'video', 'video_id': video_id, 'caption': caption}
            users_waiting_message.remove(uid)
            pending_confirmation.add(uid)
            await bot.send_video(uid, video=video_id, caption=f"Ваше сообщение:\n{caption}\nВы уверены?", reply_markup=make_confirmation_keyboard(), parse_mode=ParseMode.HTML)
        elif message.animation:
            anim_id = message.animation.file_id
            caption = message.caption or ''
            pending_messages[uid] = {'type': 'animation', 'anim_id': anim_id, 'caption': caption}
            users_waiting_message.remove(uid)
            pending_confirmation.add(uid)
            await bot.send_animation(uid, animation=anim_id, caption=f"Ваше сообщение:\n{caption}\nВы уверены?", reply_markup=make_confirmation_keyboard(), parse_mode=ParseMode.HTML)
        elif message.voice:
            voice_id = message.voice.file_id
            caption = message.caption or ''
            pending_messages[uid] = {'type': 'voice', 'voice_id': voice_id, 'caption': caption}
            users_waiting_message.remove(uid)
            pending_confirmation.add(uid)
            await bot.send_voice(uid, voice=voice_id, caption=f"Ваше сообщение:\n{caption}\nВы уверены?", reply_markup=make_confirmation_keyboard(), parse_mode=ParseMode.HTML)
        elif message.document:
            doc_id = message.document.file_id
            caption = message.caption or ''
            pending_messages[uid] = {'type': 'document', 'doc_id': doc_id, 'caption': caption}
            users_waiting_message.remove(uid)
            pending_confirmation.add(uid)
            await bot.send_document(uid, document=doc_id, caption=f"Ваше сообщение:\n{caption}\nВы уверены?", reply_markup=make_confirmation_keyboard(), parse_mode=ParseMode.HTML)
    elif uid in users_waiting_sticker and message.text:
        nick = message.text
        pending_messages[uid] = {'nick': nick, 'is_free': False}
        users_waiting_sticker.remove(uid)
        users_waiting_sticker_example.add(uid)
        await message.answer("Теперь скиньте стикер который хотели бы увидеть:")
    elif uid in users_waiting_free_sticker and message.text:
        nick = message.text
        pending_messages[uid] = {'nick': nick, 'is_free': True}
        users_waiting_free_sticker.remove(uid)
        users_waiting_sticker_example.add(uid)
        await message.answer("Теперь скиньте стикер который хотели бы увидеть:")
    elif uid in users_waiting_sticker_example and message.sticker:
        sticker_id = message.sticker.file_id
        data = pending_messages.pop(uid, None)
        if data:
            nick = data['nick']
            is_free = data['is_free']
            users_waiting_sticker_example.remove(uid)
            user = message.from_user
            username = f"@{user.username}" if user.username else "(нет юзернейма)"
            code = get_user_code(uid)
            code_to_user[code] = uid
            if is_free:
                update_ref_points(uid, -2)
                add_history(uid, 'списание', -2, 'покупка бесплатного стикера')
                await bot.send_message(
                    chat_id=GROUP_ID,
                    text=f"{user.full_name}\nИД: <code>{user.id}</code>\nЮзернейм: {username}\nкод: <code>{code}</code>\n\nЗаказ стикера (бесплатный): {nick}",
                    parse_mode=ParseMode.HTML
                )
                await bot.send_sticker(GROUP_ID, sticker=sticker_id)
                await message.answer("Ваш заказ стикера отправлен.", reply_markup=make_understand_keyboard())
                await send_main_menu(message.chat.id)
            else:
                pending_sticker[uid] = {'nick': nick, 'sticker_id': sticker_id}
                await bot.send_invoice(
                    chat_id=uid,
                    title="Уникальный стикер",
                    description="Заказ уникального стикера",
                    payload="buy_sticker",
                    provider_token="",
                    currency="XTR",
                    prices=[LabeledPrice(label="Стикер", amount=50)]
                )
    elif uid in users_waiting_review and message.text:
        review_text = message.text
        users_waiting_review.remove(uid)
        user = message.from_user
        await bot.send_message(
            GROUP_ID,
            f"{user.full_name}\nИД: <code>{user.id}</code>\n<code>{review_text}</code>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="Принять", callback_data=f"accept_review_{uid}"),
                    InlineKeyboardButton(text="Отказать", callback_data=f"reject_review_{uid}")
                ]
            ])
        )
        await message.answer("Ваш отзыв отправлен на модерацию. Спасибо!", reply_markup=make_understand_keyboard())
        await send_main_menu(message.chat.id)
    elif message.chat.id == GROUP_ID and message.text and message.text.startswith(".rp "):
        parts = message.text.split(maxsplit=2)
        if len(parts) >= 3:
            code, reply = parts[1], parts[2]
            user_id = code_to_user.get(code)
            if user_id:
                try:
                    await bot.send_message(user_id, f"Ответ:\n{reply}", parse_mode=ParseMode.HTML)
                    await message.reply(f"Ответ отправлен пользователю с кодом {code}.")
                except Exception as e:
                    await message.reply(f"Не удалось отправить сообщение: {e}")
                    print(f"Ошибка отправки сообщения: {e}")
            else:
                await message.reply("Код не найден.")
        else:
            await message.reply("Формат: .rp <код> <сообщение>")
    elif message.chat.id == GROUP_ID and message.reply_to_message:
        replied_text = message.reply_to_message.text
        if replied_text and 'код: <code>' in replied_text:
            start = replied_text.find('код: <code>') + len('код: <code>')
            end = replied_text.find('</code>', start)
            code = replied_text[start:end]
            user_id = code_to_user.get(code)
            if user_id:
                caption = message.caption or ''
                if message.photo:
                    photo_id = message.photo[-1].file_id
                    await bot.send_photo(user_id, photo=photo_id, caption=f"Ответ:\n{caption}", parse_mode=ParseMode.HTML)
                elif message.video:
                    video_id = message.video.file_id
                    await bot.send_video(user_id, video=video_id, caption=f"Ответ:\n{caption}", parse_mode=ParseMode.HTML)
                elif message.animation:
                    anim_id = message.animation.file_id
                    await bot.send_animation(user_id, animation=anim_id, caption=f"Ответ:\n{caption}", parse_mode=ParseMode.HTML)
                elif message.voice:
                    voice_id = message.voice.file_id
                    await bot.send_voice(user_id, voice=voice_id, caption=f"Ответ:\n{caption}", parse_mode=ParseMode.HTML)
                elif message.document:
                    doc_id = message.document.file_id
                    await bot.send_document(user_id, document=doc_id, caption=f"Ответ:\n{caption}", parse_mode=ParseMode.HTML)
                await message.reply(f"Медиа отправлено пользователю с кодом {code}.")
            else:
                await message.reply("Код не найден.")
    elif message.chat.id == GROUP_ID and message.text and message.text.startswith("/help"):
        if message.from_user.id == OWNER_ID:
            help_text = "/nn <ид> - заблокировать\n/nc <ид> - разблокировать\n/list - список\n/give <ид> <количество> - начислить монеты\n/ung <ид> <количество> - снять монеты\n/find <ид> - информация\n/refgive <ид_реферера> <ид_пользователя> - установить реферера\n/refungive <ид_реферера> <ид_пользователя> - удалить реферера\n/ref <ид> - перегенировать реферальную ссылку"
            await message.reply(help_text)
    else:
        await message.answer("не понял ваш запрос, используйте команды бота")

@dp.callback_query(F.data == "confirm_yes")
async def on_confirm_yes(call: CallbackQuery):
    uid = call.from_user.id
    await call.answer()
    if uid in pending_confirmation:
        msg_data = pending_messages.pop(uid)
        pending_confirmation.discard(uid)
        user = call.from_user
        username = f"@{user.username}" if user.username else "(нет юзернейма)"
        code = get_user_code(uid)
        code_to_user[code] = uid
        if msg_data['type'] == 'text':
            text = msg_data['text']
            await bot.send_message(
                chat_id=GROUP_ID,
                text=f"{user.full_name}\nИД: <code>{user.id}</code>\nЮзернейм: {username}\nкод: <code>{code}</code>\n\n{text}",
                parse_mode=ParseMode.HTML
            )
        elif msg_data['type'] == 'photo':
            await bot.send_photo(
                GROUP_ID,
                photo=msg_data['photo_id'],
                caption=f"{user.full_name}\nИД: <code>{user.id}</code>\nЮзернейм: {username}\nкод: <code>{code}</code>\n\n{msg_data['caption']}",
                parse_mode=ParseMode.HTML
            )
        elif msg_data['type'] == 'video':
            await bot.send_video(
                GROUP_ID,
                video=msg_data['video_id'],
                caption=f"{user.full_name}\nИД: <code>{user.id}</code>\nЮзернейм: {username}\nкод: <code>{code}</code>\n\n{msg_data['caption']}",
                parse_mode=ParseMode.HTML
            )
        elif msg_data['type'] == 'animation':
            await bot.send_animation(
                GROUP_ID,
                animation=msg_data['anim_id'],
                caption=f"{user.full_name}\nИД: <code>{user.id}</code>\nЮзернейм: {username}\nкод: <code>{code}</code>\n\n{msg_data['caption']}",
                parse_mode=ParseMode.HTML
            )
        elif msg_data['type'] == 'voice':
            await bot.send_voice(
                GROUP_ID,
                voice=msg_data['voice_id'],
                caption=f"{user.full_name}\nИД: <code>{user.id}</code>\nЮзернейм: {username}\nкод: <code>{code}</code>\n\n{msg_data['caption']}",
                parse_mode=ParseMode.HTML
            )
        elif msg_data['type'] == 'document':
            await bot.send_document(
                GROUP_ID,
                document=msg_data['doc_id'],
                caption=f"{user.full_name}\nИД: <code>{user.id}</code>\nЮзернейм: {username}\nкод: <code>{code}</code>\n\n{msg_data['caption']}",
                parse_mode=ParseMode.HTML
            )
        await bot.send_message(uid, "Ваше сообщение отправлено.")
        await send_main_menu(uid)
    else:
        await send_main_menu(uid)


@dp.callback_query(F.data == "confirm_no")
async def on_confirm_no(call: CallbackQuery):
    uid = call.from_user.id
    await call.answer()
    if uid in pending_confirmation:
        msg_data = pending_messages.get(uid, {})
        pending_confirmation.discard(uid)
        pending_messages.pop(uid, None)
        if msg_data.get('type') in ['text', 'photo', 'video', 'animation', 'voice', 'document']:
            await bot.send_message(uid, "Напишите сообщение вновь:")
            users_waiting_message.add(uid)
    else:
        await send_main_menu(uid)

@dp.callback_query(F.data == "signal")
async def on_signal(call: CallbackQuery):
    await call.answer()
    signal_text = 'Нажмите на кнопку чтобы посмотреть набор стикеров, которые я могу подфармотировать под ваш ник. Стоимость 1-го эмоджи 25 звезд.'
    await call.message.edit_text(signal_text, reply_markup=make_signal_keyboard())

@dp.callback_query(F.data == "referral_system")
async def on_referral_system(call: CallbackQuery):
    await call.answer()
    text = "Пригласите своих друзей по своей реферальной ссылке и получите возможность получить ваш уникальный стикер бесплатно (2 покупки друзей с вашей рефки - 1 стикер бесплатно)"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Сгенерировать ссылку", callback_data="generate_link")],
        [InlineKeyboardButton(text="Купить бесплатный стикер (2 монеты)", callback_data="buy_free_sticker")],
        [InlineKeyboardButton(text="Назад", callback_data="back_to_signal")]
    ])
    await call.message.edit_text(text, reply_markup=keyboard)

@dp.callback_query(F.data == "generate_link")
async def on_generate_link(call: CallbackQuery):
    uid = call.from_user.id
    cursor.execute('SELECT ref_message_id FROM users WHERE user_id = ?', (uid,))
    row = cursor.fetchone()
    old_msg_id = row[0] if row else None
    if old_msg_id:
        try:
            await bot.delete_message(call.message.chat.id, old_msg_id)
        except Exception as e:
            print(f"Failed to delete: {e}")
    try:
        await bot.unpin_all_chat_messages(call.message.chat.id)
    except Exception:
        pass
    link = f"https://t.me/{BOT_USERNAME}?start={get_ref_code(uid)}"
    sent = await bot.send_message(call.message.chat.id, f"Ваша ссылка: <code>{link}</code>", parse_mode=ParseMode.HTML)
    try:
        await bot.pin_chat_message(call.message.chat.id, sent.message_id)
    except Exception:
        pass
    cursor.execute('UPDATE users SET ref_message_id = ? WHERE user_id = ?', (sent.message_id, uid))
    conn.commit()
    await call.answer()

@dp.callback_query(F.data == "buy_free_sticker")
async def on_buy_free_sticker(call: CallbackQuery):
    uid = call.from_user.id
    points = get_ref_points(uid)
    if points < 2:
        await call.answer("Не хватает монет", show_alert=True)
        await send_group_message(f"Пользователь {call.from_user.full_name} (ИД: {uid}) пытался купить бесплатный стикер без достаточного количества монет")
    else:
        await call.answer()
        await call.message.edit_text("Напишите ваш ник для стикера:", reply_markup=make_write_msg_keyboard())
        users_waiting_free_sticker.add(uid)

@dp.callback_query(F.data == "back_to_menu")
async def on_back_to_menu(call: CallbackQuery):
    await call.answer()
    await call.message.edit_text("Здравствуйте! Выберите действие:", reply_markup=make_start_keyboard())

@dp.callback_query(F.data == "back_to_signal")
async def on_back_to_signal(call: CallbackQuery):
    await call.answer()
    signal_text = 'Нажмите на кнопку чтобы посмотреть набор стикеров, которые я могу подфармотировать под ваш ник. Стоимость 1-го эмоджи 25 звезд.'
    await call.message.edit_text(signal_text, reply_markup=make_signal_keyboard())

@dp.callback_query(F.data == "shop")
async def on_shop(call: CallbackQuery):
    await call.answer()
    text = "Магазин:\nКупить бесплатный стикер за 2 монеты"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Купить", callback_data="buy_free_sticker")],
        [InlineKeyboardButton(text="Назад", callback_data="back_to_profile")]
    ])
    await call.message.edit_text(text, reply_markup=keyboard)

@dp.callback_query(F.data == "back_to_profile")
async def on_back_to_profile(call: CallbackQuery):
    uid = call.from_user.id
    points = get_ref_points(uid)
    refs = count_refs(uid)
    text = f"Профиль:\nМонеты: {points}\nРефералов: {refs}"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Магазин", callback_data="shop")],
        [InlineKeyboardButton(text="Назад", callback_data="back_to_menu")]
    ])
    await call.message.edit_text(text, reply_markup=keyboard)

@dp.callback_query(F.data == "show_profile")
async def on_show_profile(call: CallbackQuery):
    await call.answer()
    uid = call.from_user.id
    points = get_ref_points(uid)
    refs = count_refs(uid)
    text = f"Профиль:\nМонеты: {points}\nРефералов: {refs}"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Магазин", callback_data="shop")],
        [InlineKeyboardButton(text="Назад", callback_data="back_to_menu")]
    ])
    await call.message.edit_text(text, reply_markup=keyboard)

@dp.callback_query(F.data == "show_history")
async def on_show_history(call: CallbackQuery):
    await call.answer()
    uid = call.from_user.id
    cursor.execute('SELECT action, amount, reason, timestamp FROM ref_history WHERE user_id = ? ORDER BY timestamp DESC LIMIT 10', (uid,))
    rows = cursor.fetchall()
    if not rows:
        text = "Нет истории."
    else:
        text = "История:\n"
        action_trans = {'начисление': 'начисление', 'списание': 'списание'}
        reason_trans = {
            'админом за покупки рефералов': 'админом за покупки рефералов',
            'админом': 'админом',
            'покупка бесплатного стикера': 'покупка бесплатного стикера',
            'за покупку реферала': 'за покупку реферала'
        }
        for row in rows:
            action, amt, reason, ts = row
            act = action_trans.get(action, action)
            res = reason_trans.get(reason, reason)
            text += f"<code>{ts}</code>: {act} {amt} {res}\n"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Назад", callback_data="back_to_menu")]
    ])
    await call.message.edit_text(text, reply_markup=keyboard)

@dp.callback_query(F.data == "other")
async def on_other(call: CallbackQuery):
    await call.answer()
    await call.message.edit_text("Прочее:", reply_markup=make_other_keyboard())

@dp.callback_query(F.data == "reviews")
async def on_reviews(call: CallbackQuery):
    await call.answer()
    await call.message.edit_text("Отзывы:", reply_markup=make_reviews_keyboard())

@dp.callback_query(F.data == "write_review")
async def on_write_review(call: CallbackQuery):
    await call.answer()
    await call.message.edit_text("Напишите ваш отзыв:", reply_markup=make_write_msg_keyboard())
    users_waiting_review.add(call.from_user.id)

@dp.callback_query(F.data.startswith("accept_review_"))
async def on_accept_review(call: CallbackQuery):
    if call.from_user.id != OWNER_ID:
        return
    await call.answer()
    uid = int(call.data.split("accept_review_")[1])
    msg_text = call.message.text or call.message.caption or ""
    print("DEBUG accept_review msg_text:", repr(msg_text))
    codes = re.findall(r'<code>(.*?)</code>', msg_text, flags=re.S)
    if len(codes) >= 2:
        id_line = codes[0].strip()
        review_text = codes[1].strip()
    elif len(codes) == 1:
        id_line = codes[0].strip()
        parts = msg_text.splitlines()
        review_text = "\n".join(p for p in parts if p and p != parts[0]).strip()
    else:
        m = re.search(r'ИД[:\s]*([0-9]+)', msg_text)
        if m:
            id_line = m.group(1)
            parts = msg_text.splitlines()
            for i, p in enumerate(parts):
                if 'ИД' in p:
                    review_text = "\n".join(parts[i+1:]).strip()
                    break
            else:
                review_text = ""
        else:
            await call.message.answer('Не удалось распарсить сообщение')
            return
    try:
        await bot.send_message(uid, "Ваш отзыв принят.", reply_markup=make_understand_keyboard())
    except Exception:
        pass
    try:
        await bot.send_message(CHANNEL_ID, f"{(msg_text.splitlines()[0] if msg_text else '')}\nИД: {id_line}\nотзыв:\n <code>{review_text}</code>", parse_mode=ParseMode.HTML)
    except Exception as e:
        print(f"Ошибка отправки в канал: {e}")
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass

@dp.callback_query(F.data.startswith("reject_review_"))
async def on_reject_review(call: CallbackQuery):
    if call.from_user.id != OWNER_ID:
        return
    await call.answer()
    uid = int(call.data.split("reject_review_")[1])
    try:
        await bot.send_message(uid, "Ваш отзыв был отклонен.", reply_markup=make_understand_keyboard())
    except Exception:
        pass
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass

@dp.callback_query(F.data == "how_to_order")
async def on_how_to_order(call: CallbackQuery):
    await call.answer()
    text = "Чтобы заказать нужно перейти в описание бота и написать мне в ЛС"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Перейти в ЛС", url="https://t.me/account_stealer")],
        [InlineKeyboardButton(text="Назад", callback_data="back_to_signal")]
    ])
    await call.message.edit_text(text, reply_markup=keyboard)

@dp.callback_query(F.data == "understand")
async def on_understand(call: CallbackQuery):
    await call.answer()
    await call.message.delete()

async def main():
    print("tt.py: Бот запускается...")
    try:
        global BOT_USERNAME
        global BOT_ID
        me = await bot.get_me()
        BOT_USERNAME = me.username
        BOT_ID = me.id
        print(f"tt.py: Бот запущен как @{me.username} (ИД: {me.id})")
        await dp.start_polling(bot)
    except Exception as e:
        print(f"tt.py: Ошибка запуска: {e}")
        print("Проверьте токен бота в переменной API_TOKEN")

if __name__ == '__main__':
    asyncio.run(main())