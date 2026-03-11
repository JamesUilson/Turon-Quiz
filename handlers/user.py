import json
import asyncio
from datetime import datetime, timezone
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from config import WELCOME_TEXT, QUIZ_REFERRAL_REQUIRED
from database.db import (
    get_user, create_user, update_user_profile, get_user_by_referral_code,
    get_active_quizzes, get_quiz_by_id, get_random_questions, has_user_completed_quiz,
    save_result, get_quiz_leaderboard, count_quiz_questions,
    get_user_all_results, get_user_rank_in_quiz
)
from utils.keyboards import main_menu, subscription_keyboard, answer_keyboard
from utils.helpers import check_subscription, can_take_quiz, fmt_duration
from utils.photo_sender import send_photo_or_text, edit_or_resend

router = Router()

class Registration(StatesGroup):
    full_name = State()
    phone = State()

class QuizSession(StatesGroup):
    answering = State()

# ========== TIMER ANIMATSIYA ==========
def build_timer_bar(remaining: int, total: int) -> str:
    ratio = remaining / total if total > 0 else 0
    bar_len = 10
    filled = round(ratio * bar_len)

    if ratio > 0.6:
        fill_char, clock = "🟩", "🟢"
    elif ratio > 0.3:
        fill_char, clock = "🟨", "🟡"
    else:
        fill_char, clock = "🟥", "🔴"

    bar = fill_char * filled + "⬜" * (bar_len - filled)
    mins, secs = divmod(remaining, 60)
    time_str = f"{mins}:{secs:02d}" if mins > 0 else f"{secs}s"
    return f"{clock} {bar} <b>{time_str}</b>"

def build_question_text(q: dict, q_index: int, total: int,
                         remaining: int = 0, per_q: int = 0) -> str:
    bar = "▓" * (q_index + 1) + "░" * (total - q_index - 1)
    text = (
        f"<b>{bar}</b>  {q_index+1}/{total}\n\n"
        f"❓ <b>{q['question_text']}</b>\n\n"
        f"🅐 {q['option_a']}\n"
        f"🅑 {q['option_b']}\n"
        f"🅒 {q['option_c']}\n"
        f"🅓 {q['option_d']}"
    )
    if per_q > 0:
        text += f"\n\n{build_timer_bar(remaining, per_q)}"
    return text

# ========== START ==========
@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, bot: Bot):
    await state.clear()
    user_id = message.from_user.id
    args = message.text.split()
    referred_by = None

    if len(args) > 1:
        referrer = await get_user_by_referral_code(args[1])
        if referrer and referrer['telegram_id'] != user_id:
            referred_by = referrer['telegram_id']

    existing = await get_user(user_id)
    if not existing:
        await create_user(user_id, message.from_user.username, referred_by)
        if referred_by:
            try:
                await bot.send_message(
                    referred_by,
                    f"🎉 Yangi referal!\n"
                    f"👤 {message.from_user.full_name} sizning havolangiz orqali qo'shildi!\n"
                    f"💰 Balansingiz +1 ball oshdi.",
                )
            except Exception:
                pass

    subscribed = await check_subscription(bot, user_id)
    if not subscribed:
        await message.answer(
            "Botdan foydalanish uchun avval kanallarga obuna bo'ling:",
            reply_markup=subscription_keyboard()
        )
        return

    user = await get_user(user_id)
    if not user['is_registered']:
        await send_photo_or_text(
            message, "welcome",
            f"{WELCOME_TEXT}\n\n"
            "📝 Davom etish uchun ro'yxatdan o'ting.\n"
            "👤 Ism va familiyangizni kiriting:"
        )
        await state.set_state(Registration.full_name)
        return

    await send_photo_or_text(
        message, "welcome",
        f"👋 Xush kelibsiz, <b>{user['full_name']}</b>!\n\n"
        "Quyidagi menyudan foydalaning:",
        reply_markup=main_menu()
    )

@router.callback_query(F.data == "check_sub")
async def check_sub_callback(call: CallbackQuery, state: FSMContext, bot: Bot):
    subscribed = await check_subscription(bot, call.from_user.id)
    if not subscribed:
        await call.answer("Siz hali barcha kanallarga obuna bo'lmadingiz!", show_alert=True)
        return
    await call.message.delete()
    user = await get_user(call.from_user.id)
    if not user or not user['is_registered']:
        await bot.send_message(
            call.from_user.id,
            f"{WELCOME_TEXT}\n\nIsm va familiyangizni kiriting:",
            parse_mode="HTML"
        )
        await state.set_state(Registration.full_name)
    else:
        await send_photo_or_text(
            (bot, call.from_user.id), "welcome",
            f"👋 Xush kelibsiz, <b>{user['full_name']}</b>!\n\n"
            "Quyidagi menyudan foydalaning:",
            reply_markup=main_menu()
        )

# ========== REGISTRATION ==========
@router.message(Registration.full_name)
async def get_full_name(message: Message, state: FSMContext):
    name = message.text.strip()
    if len(name) < 3:
        await message.answer("Ism familiya kamida 3 ta harf bo'lishi kerak:")
        return
    await state.update_data(full_name=name)
    await message.answer(
        f"✅ Ism: <b>{name}</b>\n\n"
        "📱 Telefon raqamingizni kiriting (+998901234567):",
        parse_mode="HTML"
    )
    await state.set_state(Registration.phone)

@router.message(Registration.phone)
async def get_phone(message: Message, state: FSMContext):
    phone = message.text.strip()
    if not (phone.startswith('+') and len(phone) >= 10):
        await message.answer("Noto'g'ri format. Masalan: +998901234567")
        return
    data = await state.get_data()
    await update_user_profile(message.from_user.id, data['full_name'], phone)
    await state.clear()
    await send_photo_or_text(
        message, "welcome",
        f"✅ <b>Ro'yxatdan muvaffaqiyatli o'tdingiz!</b>\n\n"
        f"👤 Ism: {data['full_name']}\n"
        f"📱 Telefon: {phone}\n\n"
        "Endi botdan foydalanishingiz mumkin!",
        reply_markup=main_menu()
    )

# ========== TEST YECHISH ==========
@router.message(F.text == "📝 Test Yechish")
async def quiz_menu(message: Message, state: FSMContext):
    user_id = message.from_user.id
    user = await get_user(user_id)
    if not user or not user['is_registered']:
        await message.answer("Avval ro'yxatdan o'ting!")
        return

    can, ref_count = await can_take_quiz(user_id)
    if not can:
        bot_me = await message.bot.get_me()
        ref_link = f"https://t.me/{bot_me.username}?start={user['referral_code']}"
        remaining = QUIZ_REFERRAL_REQUIRED - ref_count
        filled = min(ref_count, QUIZ_REFERRAL_REQUIRED)
        bar = "🟩" * filled + "⬜" * (QUIZ_REFERRAL_REQUIRED - filled)
        share_text = (
            "🎯 Viktorinada ishtirok eting va sovrin yutib oling!\n\n"
            "📝 Bilim va ziyrakligingizni sinab ko'ring!\n"
            "👇 Ro'yxatdan o'ting:\n" + ref_link
        )
        share_enc = share_text.replace(" ", "%20").replace("\n", "%0A")
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📤 Do'stlarga Ulashish",
                url=f"https://t.me/share/url?url={ref_link}&text={share_enc}")],
            [InlineKeyboardButton(text="📋 Havolani Nusxalash",
                callback_data=f"copy_ref_{user['referral_code']}")]
        ])
        await send_photo_or_text(
            message, "referral",
            f"🔒 <b>Test yechish uchun do'stlar taklif qiling!</b>\n\n"
            f"{bar}\n"
            f"Taklif qilganlar: <b>{ref_count}/{QUIZ_REFERRAL_REQUIRED}</b> ta\n"
            f"Qolgan: <b>{remaining}</b> ta\n\n"
            f"Sizning havola:\n<code>{ref_link}</code>",
            reply_markup=kb
        )
        return

    active_quizzes = await get_active_quizzes()
    if not active_quizzes:
        await message.answer("⚠️ Hozircha faol test yo'q. Kuting!")
        return

    available = []
    for q in active_quizzes:
        done = await has_user_completed_quiz(user_id, q['id'])
        if not done:
            available.append(q)

    if not available:
        await message.answer(
            "✅ Siz barcha faol testlarni yechib bo'lgansiz!\n\n"
            "📊 Natijalarni ko'rish uchun: <b>Mening Natijam</b>",
            parse_mode="HTML"
        )
        return

    if len(available) == 1:
        await _start_quiz(message, state, available[0])
        return

    buttons = []
    for q in available:
        tl = q['time_limit_minutes']
        pq = q['per_question_seconds']
        hints = []
        if tl > 0:
            hints.append(f"⏱{tl}min")
        if pq > 0:
            hints.append(f"⏳{pq}sek/savol")
        hint_str = "  " + " ".join(hints) if hints else ""
        buttons.append([InlineKeyboardButton(
            text=f"📝 {q['title']} ({q['questions_per_user']} savol){hint_str}",
            callback_data=f"choose_quiz_{q['id']}"
        )])

    await send_photo_or_text(
        message, "quiz",
        "📚 <b>Qaysi testni yechmoqchisiz?</b>\n\nBirini tanlang:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )

@router.callback_query(F.data.startswith("choose_quiz_"))
async def cb_choose_quiz(call: CallbackQuery, state: FSMContext):
    quiz_id = int(call.data.split("_")[2])
    quiz = await get_quiz_by_id(quiz_id)
    if not quiz:
        await call.answer("Test topilmadi!", show_alert=True)
        return
    done = await has_user_completed_quiz(call.from_user.id, quiz_id)
    if done:
        await call.answer("Siz bu testni allaqachon yechgansiz!", show_alert=True)
        return
    try:
        await call.message.delete()
    except Exception:
        pass
    await _start_quiz(call.message, state, quiz,
                      user_id=call.from_user.id, bot=call.bot)

async def _start_quiz(message: Message, state: FSMContext, quiz,
                      user_id: int = None, bot: Bot = None):
    if user_id is None:
        user_id = message.from_user.id
    if bot is None:
        bot = message.bot

    questions = await get_random_questions(quiz['id'], quiz['questions_per_user'])
    if not questions:
        await bot.send_message(user_id, "Testda savollar yo'q.")
        return

    q_ids = [q['id'] for q in questions]
    started_at = datetime.now(timezone.utc).isoformat()
    await state.set_state(QuizSession.answering)
    await state.update_data(
        quiz_id=quiz['id'],
        questions=questions,
        current=0,
        answers={},
        q_ids=q_ids,
        started_at=started_at,
        time_limit=quiz['time_limit_minutes'],
        per_q_seconds=quiz['per_question_seconds'],
    )

    tl = quiz['time_limit_minutes']
    pq = quiz['per_question_seconds']
    info_parts = []
    if tl > 0:
        info_parts.append(f"⏱ Umumiy vaqt: <b>{tl} daqiqa</b>")
    if pq > 0:
        info_parts.append(f"⏳ Har savol: <b>{pq} sekund</b>")
    info_text = "\n".join(info_parts) if info_parts else "⏱ Vaqt cheklanmagan"

    await bot.send_message(
        user_id,
        f"🧪 <b>{quiz['title']}</b>\n\n"
        f"Savollar: <b>{len(questions)}</b> ta\n"
        f"{info_text}\n\n"
        f"Omad! Test boshlanmoqda... 🚀",
        parse_mode="HTML"
    )

    if tl > 0:
        asyncio.create_task(
            _global_timeout(user_id, quiz['id'], tl * 60, state, bot)
        )

    class _Fake:
        from_user = type('U', (), {'id': user_id})()
        pass
    fake = _Fake()
    fake.bot = bot
    await _send_question(fake, state, 0)

# ========== SAVOL YUBORISH + TIMER ==========
async def _send_question(ctx, state: FSMContext, q_index: int):
    data = await state.get_data()
    questions = data.get('questions', [])
    if q_index >= len(questions):
        await _finish_quiz(ctx, state)
        return

    q = questions[q_index]
    per_q = data.get('per_q_seconds', 0)
    total = len(questions)
    user_id = ctx.from_user.id
    bot = ctx.bot

    text = build_question_text(q, q_index, total, per_q, per_q)
    kb = answer_keyboard(q_index + 1, total)
    sent = await bot.send_message(user_id, text, reply_markup=kb, parse_mode="HTML")

    if per_q > 0:
        asyncio.create_task(
            _countdown(user_id, q_index, per_q, sent.message_id, state, bot, q, total)
        )

async def _countdown(user_id: int, q_index: int, seconds: int,
                     msg_id: int, state: FSMContext, bot: Bot, q: dict, total: int):
    interval = 3
    elapsed = 0

    while elapsed < seconds:
        await asyncio.sleep(interval)
        elapsed += interval
        remaining = max(0, seconds - elapsed)

        cur_state = await state.get_state()
        if cur_state != QuizSession.answering:
            return
        data = await state.get_data()
        if data.get('current', 0) != q_index:
            return

        try:
            new_text = build_question_text(q, q_index, total, remaining, seconds)
            await bot.edit_message_text(
                new_text, user_id, msg_id,
                reply_markup=answer_keyboard(q_index + 1, total),
                parse_mode="HTML"
            )
        except Exception:
            pass

        if remaining <= 0:
            break

    # Vaqt tugadi — hali javob bermagan bo'lsa
    cur_state = await state.get_state()
    if cur_state != QuizSession.answering:
        return
    data = await state.get_data()
    if data.get('current', 0) != q_index:
        return

    answers = data.get('answers', {})
    answers[str(q_index + 1)] = "TIMEOUT"
    next_q = q_index + 1
    await state.update_data(answers=answers, current=next_q)

    try:
        timeout_text = (
            build_question_text(q, q_index, total, 0, seconds)
            + "\n\n⌛ <b>Vaqt tugadi! Xato hisoblanadi.</b>"
        )
        await bot.edit_message_text(
            timeout_text, user_id, msg_id,
            reply_markup=None, parse_mode="HTML"
        )
    except Exception:
        pass

    await asyncio.sleep(1.5)

    class _F:
        from_user = type('U', (), {'id': user_id})()
        pass
    fake = _F()
    fake.bot = bot

    data2 = await state.get_data()
    if next_q >= len(data2.get('questions', [])):
        await _finish_quiz(fake, state)
    else:
        await _send_question(fake, state, next_q)

async def _global_timeout(user_id: int, quiz_id: int, seconds: int,
                           state: FSMContext, bot: Bot):
    await asyncio.sleep(seconds)
    cur_state = await state.get_state()
    if cur_state != QuizSession.answering:
        return
    data = await state.get_data()
    if data.get('quiz_id') != quiz_id:
        return
    try:
        await bot.send_message(user_id, "⌛ Umumiy vaqt tugadi! Test yakunlanmoqda...")
    except Exception:
        pass

    class _F:
        from_user = type('U', (), {'id': user_id})()
        pass
    fake = _F()
    fake.bot = bot
    await _finish_quiz(fake, state, is_timeout=True)

@router.callback_query(QuizSession.answering, F.data.startswith("ans_"))
async def handle_answer(call: CallbackQuery, state: FSMContext):
    parts = call.data.split("_")
    q_num = int(parts[1])
    answer = parts[2]

    data = await state.get_data()
    if data.get('current', 0) + 1 != q_num:
        await call.answer("Bu savol endi emas!")
        return

    answers = data.get('answers', {})
    answers[str(q_num)] = answer
    next_q = q_num
    await state.update_data(answers=answers, current=next_q)

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.answer()

    questions = data.get('questions', [])
    if next_q >= len(questions):
        await _finish_quiz(call, state)
    else:
        await _send_question(call, state, next_q)

async def _finish_quiz(ctx, state: FSMContext, is_timeout: bool = False):
    data = await state.get_data()
    await state.clear()

    questions = data.get('questions', [])
    answers   = data.get('answers', {})
    q_ids     = data.get('q_ids', [])
    quiz_id   = data.get('quiz_id')
    started_at = data.get('started_at', datetime.now(timezone.utc).isoformat())

    try:
        start = datetime.fromisoformat(started_at)
        duration = int((datetime.now(timezone.utc) - start).total_seconds())
    except Exception:
        duration = 0

    score = sum(
        1 for i, q in enumerate(questions)
        if answers.get(str(i + 1)) == q['correct_answer']
    )

    user_id = ctx.from_user.id
    bot = ctx.bot

    await save_result(
        user_id, quiz_id, score, len(questions),
        json.dumps(answers), json.dumps(q_ids),
        started_at, duration, 1 if is_timeout else 0
    )

    pct   = round((score / len(questions)) * 100) if questions else 0
    grade = "🏆 Ajoyib!" if pct >= 80 else "👍 Yaxshi!" if pct >= 60 else "💪 Harakat qiling!"
    timeout_note = "\n⌛ <i>(Vaqt tugab yakunlandi)</i>" if is_timeout else ""

    result_text = (
        f"✅ <b>Test yakunlandi!</b>{timeout_note}\n\n"
        f"📝 To'g'ri javoblar: <b>{score}/{len(questions)}</b>\n"
        f"📈 Foiz: <b>{pct}%</b>\n"
        f"⏱ Yechish vaqti: <b>{fmt_duration(duration)}</b>\n"
        f"🎯 Baho: {grade}\n\n"
        f"🕐 Natijalar tez orada e'lon qilinadi!\n"
        f"Ishtirokingiz uchun <b>rahmat!</b> 🙏"
    )

    try:
        await send_photo_or_text(
            (bot, user_id), "results",
            result_text, reply_markup=main_menu()
        )
    except Exception:
        await bot.send_message(user_id, result_text, parse_mode="HTML",
                               reply_markup=main_menu())

# ========== BALANS ==========
@router.message(F.text == "💰 Balans")
async def show_balance(message: Message):
    user = await get_user(message.from_user.id)
    if not user:
        return
    bot_me = await message.bot.get_me()
    ref_link = f"https://t.me/{bot_me.username}?start={user['referral_code']}"
    remaining = max(0, QUIZ_REFERRAL_REQUIRED - user['referral_count'])
    filled = min(user['referral_count'], QUIZ_REFERRAL_REQUIRED)
    bar = "🟩" * filled + "⬜" * (QUIZ_REFERRAL_REQUIRED - filled)

    await send_photo_or_text(
        message, "balance",
        f"💰 <b>Balans</b>\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"💎 Balans: <b>{user['balance']} ball</b>\n"
        f"👥 Referallar: <b>{user['referral_count']}</b> ta\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"Test uchun progress:\n{bar}\n"
        f"<b>{user['referral_count']}/{QUIZ_REFERRAL_REQUIRED}</b> ta "
        f"({'✅ Test yechish mumkin!' if remaining == 0 else f'Yana {remaining} ta kerak'})\n\n"
        f"🔗 Referal havola:\n<code>{ref_link}</code>"
    )

# ========== REFERAL ==========
@router.message(F.text == "👥 Referal")
async def show_referral(message: Message):
    user = await get_user(message.from_user.id)
    if not user:
        return
    bot_me = await message.bot.get_me()
    ref_link = f"https://t.me/{bot_me.username}?start={user['referral_code']}"
    ref_count = user['referral_count']
    remaining = max(0, QUIZ_REFERRAL_REQUIRED - ref_count)
    filled = min(ref_count, QUIZ_REFERRAL_REQUIRED)
    bar = "🟩" * filled + "⬜" * (QUIZ_REFERRAL_REQUIRED - filled)
    status_emoji = "✅" if ref_count >= QUIZ_REFERRAL_REQUIRED else "⏳"
    status_text  = "Test yechish mumkin!" if ref_count >= QUIZ_REFERRAL_REQUIRED else f"Yana {remaining} ta kerak"

    share_text = (
        "🎯 Viktorinada ishtirok eting va sovrin yutib oling!\n\n"
        "📝 Bilim va ziyrakligingizni sinab ko'ring!\n"
        "🏆 G'oliblar qimmatli sovrinlar bilan taqdirlanadi!\n\n"
        "👇 Ro'yxatdan o'ting:\n" + ref_link
    )
    share_enc = share_text.replace(" ", "%20").replace("\n", "%0A")

    caption = (
        f"👥 <b>Referal Dasturi</b>\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"{bar}\n"
        f"Taklif qilganlar: <b>{ref_count}/{QUIZ_REFERRAL_REQUIRED}</b> ta\n"
        f"{status_emoji} Holat: <b>{status_text}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"💰 Har bir do'st uchun: <b>+1 ball</b>\n"
        f"🎯 5 ta do'st = Test yechish huquqi\n\n"
        f"🔗 Sizning havola:\n<code>{ref_link}</code>"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📤 Do'stlarga Ulashish",
            url=f"https://t.me/share/url?url={ref_link}&text={share_enc}")],
        [InlineKeyboardButton(text="📋 Havolani Nusxalash",
            callback_data=f"copy_ref_{user['referral_code']}")],
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="refresh_referral")]
    ])
    await send_photo_or_text(message, "referral", caption, reply_markup=kb)

@router.callback_query(F.data == "refresh_referral")
async def refresh_referral(call: CallbackQuery):
    user = await get_user(call.from_user.id)
    if not user:
        return
    bot_me = await call.bot.get_me()
    ref_link = f"https://t.me/{bot_me.username}?start={user['referral_code']}"
    ref_count = user['referral_count']
    remaining = max(0, QUIZ_REFERRAL_REQUIRED - ref_count)
    filled = min(ref_count, QUIZ_REFERRAL_REQUIRED)
    bar = "🟩" * filled + "⬜" * (QUIZ_REFERRAL_REQUIRED - filled)
    status_emoji = "✅" if ref_count >= QUIZ_REFERRAL_REQUIRED else "⏳"
    status_text  = "Test yechish mumkin!" if ref_count >= QUIZ_REFERRAL_REQUIRED else f"Yana {remaining} ta kerak"
    share_text = (
        "🎯 Viktorinada ishtirok eting va sovrin yutib oling!\n\n"
        "📝 Bilim va ziyrakligingizni sinab ko'ring!\n"
        "👇 Ro'yxatdan o'ting:\n" + ref_link
    )
    share_enc = share_text.replace(" ", "%20").replace("\n", "%0A")
    caption = (
        f"👥 <b>Referal Dasturi</b>\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"{bar}\n"
        f"Taklif qilganlar: <b>{ref_count}/{QUIZ_REFERRAL_REQUIRED}</b> ta\n"
        f"{status_emoji} Holat: <b>{status_text}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"💰 Har bir do'st uchun: <b>+1 ball</b>\n"
        f"🎯 5 ta do'st = Test yechish huquqi\n\n"
        f"🔗 Sizning havola:\n<code>{ref_link}</code>"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📤 Do'stlarga Ulashish",
            url=f"https://t.me/share/url?url={ref_link}&text={share_enc}")],
        [InlineKeyboardButton(text="📋 Havolani Nusxalash",
            callback_data=f"copy_ref_{user['referral_code']}")],
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="refresh_referral")]
    ])
    await edit_or_resend(call, "referral", caption, reply_markup=kb)
    await call.answer("✅ Yangilandi!")

@router.callback_query(F.data.startswith("copy_ref_"))
async def copy_ref_link(call: CallbackQuery):
    code = call.data.replace("copy_ref_", "")
    bot_me = await call.bot.get_me()
    ref_link = f"https://t.me/{bot_me.username}?start={code}"
    await call.answer(f"Havola: {ref_link}", show_alert=True)

# ========== MENING NATIJAM — BARCHA TESTLAR ==========
@router.message(F.text == "📊 Mening Natijam")
async def my_results(message: Message):
    user_id = message.from_user.id
    results = await get_user_all_results(user_id)

    if not results:
        await send_photo_or_text(
            message, "results",
            "📊 <b>Mening Natijalarim</b>\n\n"
            "Siz hali hech qanday test yechmagansiz.\n\n"
            "📝 Test yechish uchun: <b>Test Yechish</b> tugmasini bosing."
        )
        return

    medals = ["🥇", "🥈", "🥉"]
    text = "📊 <b>Mening Barcha Natijalarim</b>\n\n"

    for r in results:
        pct   = round((r['score'] / r['total_questions']) * 100) if r['total_questions'] else 0
        dur   = fmt_duration(r['duration_seconds'])
        timeout_tag = " ⌛" if r['is_timeout'] else ""

        rank, total_participants = await get_user_rank_in_quiz(user_id, r['quiz_id'])
        medal = medals[rank - 1] if rank <= 3 else f"{rank}."

        text += (
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"📝 <b>{r['quiz_title']}</b>\n"
            f"✔️ Natija: <b>{r['score']}/{r['total_questions']}</b> ({pct}%){timeout_tag}\n"
            f"⏱ Vaqt: <b>{dur}</b>\n"
            f"🏅 O'rin: {medal} <b>{rank}-o'rin</b> ({total_participants} ishtirokchi)\n"
            f"📅 Sana: {str(r['completed_at'])[:16]}\n"
        )

    text += "━━━━━━━━━━━━━━━━━━━━"

    await send_photo_or_text(message, "results", text)

# ========== MA'LUMOT ==========
@router.message(F.text == "ℹ️ Ma'lumot")
async def info_cmd(message: Message):
    await send_photo_or_text(message, "welcome", WELCOME_TEXT)

# ========== FILE_ID OLISH (admin uchun) ==========
@router.message(F.photo)
async def get_photo_file_id(message: Message):
    """Admin rasmni yuborganda file_id ni ko'rsatadi"""
    from config import ADMIN_IDS
    if message.from_user.id not in ADMIN_IDS:
        return
    file_id = message.photo[-1].file_id
    await message.reply(
        f"📸 <b>Rasm file_id:</b>\n\n"
        f"<code>{file_id}</code>\n\n"
        f"Bu ID ni <b>config.py</b> dagi <b>PHOTOS</b> ga qo'ying:\n"
        f"<code>\"welcome\": \"{file_id}\"</code>",
        parse_mode="HTML"
    )