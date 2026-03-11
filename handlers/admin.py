import json
from io import BytesIO
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, BufferedInputFile, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from config import ADMIN_IDS
from database.db import *
from utils.keyboards import *
from utils.helpers import format_leaderboard
from utils.excel_handler import parse_excel_questions, create_sample_excel

router = Router()

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

# ========== FSM STATES ==========
class AddQuiz(StatesGroup):
    title = State()
    description = State()
    questions_per_user = State()
    time_limit = State()
    per_question_time = State()
    adding_questions = State()
    q_text = State()
    q_a = State()
    q_b = State()
    q_c = State()
    q_d = State()
    q_correct = State()

class EditQuizSettings(StatesGroup):
    choose_field = State()
    questions_per_user = State()
    time_limit = State()
    per_question_time = State()

class Broadcast(StatesGroup):
    writing = State()

class ExcelUpload(StatesGroup):
    waiting_title = State()
    waiting_file = State()

# ========== ADMIN PANEL ==========
@router.message(Command("admin"))
async def admin_panel(message: Message):
    if not is_admin(message.from_user.id):
        return
    await message.answer("🔐 <b>Admin Panel</b>", reply_markup=admin_menu(), parse_mode="HTML")

@router.message(F.text == "🔙 Foydalanuvchi Panel")
async def back_to_user(message: Message):
    if not is_admin(message.from_user.id):
        return
    await message.answer("👤 Foydalanuvchi paneli:", reply_markup=main_menu())

# ========== STATISTICS ==========
@router.message(F.text == "📊 Statistika")
async def show_stats(message: Message):
    if not is_admin(message.from_user.id):
        return
    s = await get_stats()
    quizzes = await get_all_quizzes()
    active = next((q for q in quizzes if q['is_active']), None)
    active_text = f"✅ {active['title']}" if active else "Yo'q"
    quiz_lines = ""
    for q in quizzes[:5]:
        cnt = await count_quiz_questions(q['id'])
        status = "🟢" if q['is_active'] else "⚫"
        quiz_lines += f"  {status} {q['title']} — {cnt} ta savol\n"
    await message.answer(
        f"📊 <b>Bot Statistikasi</b>\n\n"
        f"👥 Jami foydalanuvchilar: <b>{s['total_users']}</b>\n"
        f"✅ Ro'yxatdan o'tganlar: <b>{s['registered']}</b>\n"
        f"📝 Jami testlar: <b>{s['total_quizzes']}</b>\n"
        f"🏆 Jami natijalar: <b>{s['total_results']}</b>\n"
        f"🟢 Faol test: <b>{active_text}</b>\n\n"
        f"<b>Testlar:</b>\n{quiz_lines}",
        parse_mode="HTML"
    )

# ========== USERS ==========
@router.message(F.text == "👥 Foydalanuvchilar")
async def list_users(message: Message):
    if not is_admin(message.from_user.id):
        return
    users = await get_all_users()
    if not users:
        await message.answer("Hali foydalanuvchilar yo'q.")
        return
    text = f"👥 <b>Foydalanuvchilar ({len(users)} ta):</b>\n\n"
    for i, u in enumerate(users[:20], 1):
        name = u['full_name'] or u['username'] or "Noma'lum"
        reg = "✅" if u['is_registered'] else "⭕"
        text += f"{i}. {reg} {name} | Ref: {u['referral_count']}\n"
    if len(users) > 20:
        text += f"\n...va yana {len(users) - 20} ta"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📥 Excel Export", callback_data="export_users")]
    ])
    await message.answer(text, parse_mode="HTML", reply_markup=kb)

@router.callback_query(F.data == "export_users")
async def export_users(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    users = await get_all_users()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Foydalanuvchilar"
    headers = ["#", "Telegram ID", "Username", "Ism Familiya", "Telefon", "Referallar", "Balans", "Royxatdan", "Sana"]
    ws.append(headers)
    fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = fill
    for i, u in enumerate(users, 1):
        ws.append([i, u['telegram_id'], u['username'], u['full_name'],
                   u['phone'], u['referral_count'], u['balance'],
                   "Ha" if u['is_registered'] else "Yoq", str(u['joined_at'])])
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = 18
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    await call.message.answer_document(
        BufferedInputFile(buf.getvalue(), "foydalanuvchilar.xlsx"),
        caption="📥 Foydalanuvchilar royxati"
    )
    await call.answer()

# ========== TEST BOSHQARUVI ==========
@router.message(F.text == "📝 Test Boshqaruvi")
async def quiz_manage(message: Message):
    if not is_admin(message.from_user.id):
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Yangi Test Qoshish", callback_data="add_quiz")],
        [InlineKeyboardButton(text="📋 Testlar Royxati", callback_data="manage_quizzes")],
        [InlineKeyboardButton(text="✅ Testni Faollashtirish", callback_data="activate_quiz_menu")],
        [InlineKeyboardButton(text="⏹ Barcha Testni Toxtatish", callback_data="deactivate_all")],
    ])
    await message.answer("📝 <b>Test Boshqaruvi</b>", reply_markup=kb, parse_mode="HTML")

@router.callback_query(F.data == "deactivate_all")
async def cb_deactivate_all(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    await deactivate_all_quizzes()
    await call.answer("⏹ Barcha testlar toxtatildi!", show_alert=True)
    await call.message.edit_text("⏹ Barcha testlar nofa'ol qilindi.")

@router.callback_query(F.data == "manage_quizzes")
async def cb_manage_quizzes(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    quizzes = await get_all_quizzes()
    if not quizzes:
        await call.message.edit_text("Testlar yoq.")
        return
    kb = quiz_list_keyboard(quizzes, action="manage")
    await call.message.edit_text("📋 <b>Testlar:</b>", reply_markup=kb, parse_mode="HTML")

@router.callback_query(F.data.startswith("quiz_manage_"))
async def cb_quiz_detail(call: CallbackQuery):
    quiz_id = int(call.data.split("_")[2])
    quiz = await get_quiz_by_id(quiz_id)
    if not quiz:
        await call.answer("Test topilmadi")
        return
    questions = await get_quiz_questions(quiz_id)
    status = "✅ Faol" if quiz['is_active'] else "Nofaol"
    tl = quiz['time_limit_minutes']
    pq = quiz['per_question_seconds']
    qpu = quiz['questions_per_user']
    tl_text = f"{tl} daqiqa" if tl > 0 else "Cheksiz"
    pq_text = f"{pq} sekund" if pq > 0 else "Yoq"
    desc = quiz['description'] or "Yoq"
    await call.message.edit_text(
        f"📝 <b>{quiz['title']}</b>\n\n"
        f"📄 Tavsif: {desc}\n"
        f"❓ Jami savollar: <b>{len(questions)}</b> ta\n"
        f"🎯 Foydalanuvchiga: <b>{qpu}</b> ta\n"
        f"⏱ Umumiy vaqt: <b>{tl_text}</b>\n"
        f"⏳ Har savol vaqti: <b>{pq_text}</b>\n"
        f"🟢 Holat: <b>{status}</b>",
        reply_markup=quiz_manage_keyboard(quiz_id),
        parse_mode="HTML"
    )

@router.callback_query(F.data.startswith("activate_"))
async def cb_activate_quiz(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    # callback: "activate_123"
    parts = call.data.split("_")
    quiz_id = int(parts[1])
    new_state = await toggle_quiz_active(quiz_id)
    status_word = "faollashtirildi" if new_state == 1 else "o'chirildi"
    await call.answer(f"Test {status_word}!", show_alert=True)
    # quiz_manage_ formatida call.data ni almashtirish
    call.data = f"quiz_manage_{quiz_id}"
    await cb_quiz_detail(call)

@router.callback_query(F.data.startswith("delete_quiz_"))
async def cb_delete_quiz(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    quiz_id = int(call.data.split("_")[2])
    await call.message.edit_text(
        "Testni ochirmoqchimisiz? Barcha savollar ham ochib ketadi!",
        reply_markup=confirm_keyboard("deletequiz", str(quiz_id)),
        parse_mode="HTML"
    )

@router.callback_query(F.data.startswith("confirm_deletequiz_"))
async def confirm_delete(call: CallbackQuery):
    quiz_id = int(call.data.split("_")[2])
    await delete_quiz(quiz_id)
    await call.message.edit_text("✅ Test ochirildi.")

@router.callback_query(F.data == "cancel")
async def cancel_action(call: CallbackQuery):
    await call.message.edit_text("Bekor qilindi.")

# ========== SOZLAMALARNI TAHRIRLASH ==========
@router.callback_query(F.data.startswith("edit_settings_"))
async def edit_quiz_settings(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    quiz_id = int(call.data.split("_")[2])
    quiz = await get_quiz_by_id(quiz_id)
    await state.update_data(quiz_id=quiz_id)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎯 Savollar sonini ozgartirish", callback_data="es_qpu")],
        [InlineKeyboardButton(text="⏱ Umumiy vaqtni ozgartirish", callback_data="es_tl")],
        [InlineKeyboardButton(text="⏳ Savol vaqtini ozgartirish", callback_data="es_pq")],
        [InlineKeyboardButton(text="Ortga", callback_data=f"quiz_manage_{quiz_id}")],
    ])
    await call.message.edit_text(
        f"Qaysi sozlamani ozgartirmoqchisiz?\n\n"
        f"Hozirgi: {quiz['questions_per_user']} ta savol | "
        f"{quiz['time_limit_minutes']} min | {quiz['per_question_seconds']} sek/savol",
        reply_markup=kb
    )
    await state.set_state(EditQuizSettings.choose_field)

@router.callback_query(EditQuizSettings.choose_field, F.data.startswith("es_"))
async def es_choose(call: CallbackQuery, state: FSMContext):
    field = call.data.split("_")[1]
    if field == "qpu":
        await call.message.answer("Nechta savol berilsin? (masalan: 10, 20, 30):")
        await state.set_state(EditQuizSettings.questions_per_user)
    elif field == "tl":
        await call.message.answer("Umumiy vaqt (daqiqada, 0 = cheksiz):")
        await state.set_state(EditQuizSettings.time_limit)
    elif field == "pq":
        await call.message.answer("Har bir savol uchun vaqt (sekundda, 0 = vaqtsiz):")
        await state.set_state(EditQuizSettings.per_question_time)
    await call.answer()

@router.message(EditQuizSettings.questions_per_user)
async def es_qpu_save(message: Message, state: FSMContext):
    try:
        val = int(message.text.strip())
        assert val > 0
    except Exception:
        await message.answer("Musbat son kiriting:")
        return
    data = await state.get_data()
    quiz = await get_quiz_by_id(data['quiz_id'])
    await update_quiz_settings(data['quiz_id'], val, quiz['time_limit_minutes'], quiz['per_question_seconds'])
    await state.clear()
    await message.answer(f"Savollar soni {val} ta qilib belgilandi.")

@router.message(EditQuizSettings.time_limit)
async def es_tl_save(message: Message, state: FSMContext):
    try:
        val = int(message.text.strip())
        assert val >= 0
    except Exception:
        await message.answer("0 yoki musbat son kiriting:")
        return
    data = await state.get_data()
    quiz = await get_quiz_by_id(data['quiz_id'])
    await update_quiz_settings(data['quiz_id'], quiz['questions_per_user'], val, quiz['per_question_seconds'])
    await state.clear()
    text = f"{val} daqiqa" if val > 0 else "Cheksiz"
    await message.answer(f"Umumiy vaqt: {text} qilib belgilandi.")

@router.message(EditQuizSettings.per_question_time)
async def es_pq_save(message: Message, state: FSMContext):
    try:
        val = int(message.text.strip())
        assert val >= 0
    except Exception:
        await message.answer("0 yoki musbat son kiriting:")
        return
    data = await state.get_data()
    quiz = await get_quiz_by_id(data['quiz_id'])
    await update_quiz_settings(data['quiz_id'], quiz['questions_per_user'], quiz['time_limit_minutes'], val)
    await state.clear()
    text = f"{val} sekund" if val > 0 else "Vaqtsiz"
    await message.answer(f"Har savol vaqti: {text} qilib belgilandi.")

# ========== YANGI TEST QOSHISH ==========
@router.callback_query(F.data == "add_quiz")
async def cb_add_quiz(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    await call.message.answer("📝 Yangi test nomini kiriting:")
    await state.set_state(AddQuiz.title)
    await call.answer()

@router.message(AddQuiz.title)
async def quiz_title(message: Message, state: FSMContext):
    await state.update_data(title=message.text.strip())
    await message.answer("📄 Tavsif kiriting (yoki /skip bosing):")
    await state.set_state(AddQuiz.description)

@router.message(AddQuiz.description)
async def quiz_description(message: Message, state: FSMContext):
    desc = "" if message.text == "/skip" else message.text.strip()
    await state.update_data(description=desc)
    await message.answer(
        "🎯 Har bir foydalanuvchiga nechta savol berilsin?\n\n"
        "<i>Masalan: 10 yoki 30 (yuklangan savollar ichidan tasodifiy tanlanadi)</i>",
        parse_mode="HTML"
    )
    await state.set_state(AddQuiz.questions_per_user)

@router.message(AddQuiz.questions_per_user)
async def quiz_qpu(message: Message, state: FSMContext):
    try:
        val = int(message.text.strip())
        assert val > 0
    except Exception:
        await message.answer("Musbat son kiriting (masalan: 10):")
        return
    await state.update_data(questions_per_user=val)
    await message.answer(
        "⏱ Umumiy vaqt reglamenti (daqiqada):\n\n"
        "<i>0 kiriting = vaqt cheklanmagan\n"
        "Masalan: 30 = 30 daqiqa vaqt beriladi</i>",
        parse_mode="HTML"
    )
    await state.set_state(AddQuiz.time_limit)

@router.message(AddQuiz.time_limit)
async def quiz_timelimit(message: Message, state: FSMContext):
    try:
        val = int(message.text.strip())
        assert val >= 0
    except Exception:
        await message.answer("0 yoki musbat son kiriting:")
        return
    await state.update_data(time_limit_minutes=val)
    await message.answer(
        "⏳ Har bir savolga alohida vaqt berilsinmi?\n\n"
        "<i>0 kiriting = savolga vaqt yoq\n"
        "Masalan: 30 = har savol uchun 30 sekund\n"
        "Vaqt tugasa savol xato hisoblanadi</i>",
        parse_mode="HTML"
    )
    await state.set_state(AddQuiz.per_question_time)

@router.message(AddQuiz.per_question_time)
async def quiz_pqtime(message: Message, state: FSMContext):
    try:
        val = int(message.text.strip())
        assert val >= 0
    except Exception:
        await message.answer("0 yoki musbat son kiriting:")
        return
    data = await state.get_data()
    await state.update_data(per_question_seconds=val)
    quiz_id = await create_quiz(
        data['title'], data.get('description', ''),
        data['questions_per_user'], data['time_limit_minutes'], val
    )
    await state.update_data(quiz_id=quiz_id, q_count=0)

    tl = data['time_limit_minutes']
    tl_text = f"{tl} daqiqa" if tl > 0 else "Cheksiz"
    pq_text = f"{val} sekund" if val > 0 else "Yoq"
    await message.answer(
        f"Test yaratildi!\n\n"
        f"Nom: <b>{data['title']}</b>\n"
        f"Foydalanuvchiga: <b>{data['questions_per_user']}</b> ta savol\n"
        f"Umumiy vaqt: <b>{tl_text}</b>\n"
        f"Savol vaqti: <b>{pq_text}</b>\n\n"
        f"Endi savollarni qoshing:",
        reply_markup=quiz_upload_keyboard(),
        parse_mode="HTML"
    )
    await state.set_state(AddQuiz.adding_questions)

@router.callback_query(AddQuiz.adding_questions, F.data == "quiz_manual")
async def manual_add(call: CallbackQuery, state: FSMContext):
    await call.message.answer("Savol matnini kiriting:")
    await state.set_state(AddQuiz.q_text)
    await call.answer()

@router.message(AddQuiz.q_text)
async def q_text(message: Message, state: FSMContext):
    await state.update_data(q_text=message.text)
    await message.answer("A variant:")
    await state.set_state(AddQuiz.q_a)

@router.message(AddQuiz.q_a)
async def q_a(message: Message, state: FSMContext):
    await state.update_data(q_a=message.text)
    await message.answer("B variant:")
    await state.set_state(AddQuiz.q_b)

@router.message(AddQuiz.q_b)
async def q_b(message: Message, state: FSMContext):
    await state.update_data(q_b=message.text)
    await message.answer("C variant:")
    await state.set_state(AddQuiz.q_c)

@router.message(AddQuiz.q_c)
async def q_c(message: Message, state: FSMContext):
    await state.update_data(q_c=message.text)
    await message.answer("D variant:")
    await state.set_state(AddQuiz.q_d)

@router.message(AddQuiz.q_d)
async def q_d(message: Message, state: FSMContext):
    await state.update_data(q_d=message.text)
    await message.answer("To'g'ri javob (A, B, C yoki D):")
    await state.set_state(AddQuiz.q_correct)

@router.message(AddQuiz.q_correct)
async def q_correct(message: Message, state: FSMContext):
    correct = message.text.strip().upper()
    if correct not in ('A', 'B', 'C', 'D'):
        await message.answer("Faqat A, B, C yoki D kiriting:")
        return
    data = await state.get_data()
    q_count = data.get('q_count', 0) + 1
    await add_question(data['quiz_id'], data['q_text'], data['q_a'],
                       data['q_b'], data['q_c'], data['q_d'], correct, q_count)
    await state.update_data(q_count=q_count)
    total_needed = data['questions_per_user']
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Yana savol qoshish", callback_data="quiz_manual")],
        [InlineKeyboardButton(text="Tugatish", callback_data="finish_quiz")]
    ])
    await message.answer(
        f"Savol {q_count} qoshildi! (Kerakli: {total_needed}+ ta)",
        reply_markup=kb
    )
    await state.set_state(AddQuiz.adding_questions)

@router.callback_query(F.data == "finish_quiz")
async def finish_quiz(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    quiz_id = data.get('quiz_id')
    qpu = data.get('questions_per_user', 10)
    q_count = data.get('q_count', 0)
    await state.clear()
    if q_count < qpu:
        await call.message.answer(
            f"Jami {q_count} ta savol qoshildi.\n"
            f"Eslatma: foydalanuvchiga {qpu} ta berilishi kerak, lekin {q_count} ta yuklangan.\n"
            f"Bot mavjud savollar ichidan {min(q_count, qpu)} ta beradi.",
            reply_markup=admin_menu()
        )
    else:
        await call.message.answer(
            f"Test tayyor! {q_count} ta savol qoshildi.\n"
            f"Faollashtirish uchun: Test Boshqaruvi > Faollashtirish",
            reply_markup=admin_menu()
        )

# ========== EXCEL YUKLASH ==========
@router.callback_query(AddQuiz.adding_questions, F.data == "quiz_excel")
async def excel_upload_start(call: CallbackQuery, state: FSMContext):
    sample = create_sample_excel()
    await call.message.answer_document(
        BufferedInputFile(sample, "namuna_test.xlsx"),
        caption=(
            "Namunaviy Excel fayl yuborildi.\n\n"
            "Formatda toldirib yuboring:\n"
            "1. Savol | 2. A | 3. B | 4. C | 5. D | 6. Togri javob (A/B/C/D)"
        )
    )
    await state.set_state(ExcelUpload.waiting_file)
    await call.answer()

@router.callback_query(F.data == "quiz_excel")
async def excel_upload_start_global(call: CallbackQuery, state: FSMContext):
    """Excel yuklash agar AddQuiz holatida bo'lmasa"""
    await call.message.answer(
        "Avval test nomini kiriting (Excel uchun):"
    )
    await state.set_state(ExcelUpload.waiting_title)
    await call.answer()

@router.message(ExcelUpload.waiting_title)
async def excel_get_title(message: Message, state: FSMContext):
    await state.update_data(excel_title=message.text.strip())
    sample = create_sample_excel()
    await message.answer_document(
        BufferedInputFile(sample, "namuna_test.xlsx"),
        caption="Namunaviy fayl. Toldirib yuboring."
    )
    await state.set_state(ExcelUpload.waiting_file)

@router.message(ExcelUpload.waiting_file, F.document)
async def receive_excel(message: Message, state: FSMContext, bot: Bot):
    doc = message.document
    if not (doc.file_name.endswith('.xlsx') or doc.file_name.endswith('.xls')):
        await message.answer("Faqat .xlsx fayl yuboring!")
        return
    data = await state.get_data()
    quiz_id = data.get('quiz_id')
    # Agar quiz_id yo'q bo'lsa yangi quiz yarat
    if not quiz_id:
        title = data.get('excel_title', 'Excel Test')
        quiz_id = await create_quiz(title, "", 10, 0, 0)
        await message.answer(
            f"Test yaratildi: <b>{title}</b>\n"
            f"Sozlamalarni keyinroq Test Boshqaruvi > ozgartirish orqali o'zgartiring.",
            parse_mode="HTML"
        )

    file = await bot.get_file(doc.file_id)
    file_bytes = await bot.download_file(file.file_path)
    content = file_bytes.read()
    count, errors = await parse_excel_questions(content, quiz_id)
    await state.clear()
    text = f"{count} ta savol muvaffaqiyatli yuklandi!"
    if errors:
        text += f"\n\nXatolar ({len(errors)} ta):\n" + "\n".join(errors[:5])
    await message.answer(text, reply_markup=admin_menu())

# ========== FAOLLASHTIRISH ==========
@router.callback_query(F.data == "activate_quiz_menu")
async def activate_quiz_menu(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    quizzes = await get_all_quizzes()
    if not quizzes:
        await call.message.edit_text("Testlar yoq.")
        return
    buttons = []
    for q in quizzes:
        cnt = await count_quiz_questions(q['id'])
        status = "✅" if q['is_active'] else "⭕"
        buttons.append([InlineKeyboardButton(
            text=f"{status} {q['title']} ({cnt} savol)",
            callback_data=f"quiz_activate_{q['id']}"
        )])
    buttons.append([InlineKeyboardButton(text="Ortga", callback_data="admin_back")])
    await call.message.edit_text(
        "Testlarni bosing — yoqish/o'chirish (✅=faol, ⭕=nofaol):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )

@router.callback_query(F.data.startswith("quiz_activate_"))
async def cb_activate(call: CallbackQuery):
    quiz_id = int(call.data.split("_")[2])
    quiz = await get_quiz_by_id(quiz_id)
    cnt = await count_quiz_questions(quiz_id)
    qpu = quiz['questions_per_user']
    new_state = await toggle_quiz_active(quiz_id)
    if new_state == 1 and cnt < qpu:
        await call.answer(
            f"Faollashtirildi! Lekin {cnt} ta savol bor, {qpu} ta kerak.",
            show_alert=True
        )
    else:
        word = "✅ Faollashtirildi" if new_state == 1 else "⏹ O'chirildi"
        await call.answer(f"{word}: {quiz['title']}", show_alert=True)
    await activate_quiz_menu(call)

@router.callback_query(F.data == "admin_back")
async def admin_back(call: CallbackQuery):
    await call.message.edit_text("Test boshqaruvi")

# ========== BROADCAST ==========
@router.message(F.text == "📢 Xabar Yuborish")
async def broadcast_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Bekor qilish", callback_data="cancel_broadcast")]
    ])
    await message.answer(
        "Barcha foydalanuvchilarga yuborilajak xabarni kiriting:",
        reply_markup=kb
    )
    await state.set_state(Broadcast.writing)

@router.callback_query(F.data == "cancel_broadcast")
async def cancel_broadcast(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await call.message.edit_text("Bekor qilindi.")

@router.message(Broadcast.writing)
async def send_broadcast(message: Message, state: FSMContext, bot: Bot):
    await state.clear()
    users = await get_all_users()
    sent, failed = 0, 0
    await message.answer(f"{len(users)} ta foydalanuvchiga yuborilmoqda...")
    for user in users:
        try:
            await bot.send_message(user['telegram_id'], message.text, parse_mode="HTML")
            sent += 1
        except Exception:
            failed += 1
    await message.answer(
        f"Xabar yuborildi!\n\nMuvaffaqiyatli: {sent}\nYuborilmadi: {failed}"
    )

# ========== NATIJALAR ==========
@router.message(F.text == "🏆 Natijalar")
async def show_results(message: Message):
    if not is_admin(message.from_user.id):
        return
    quizzes = await get_all_quizzes()
    if not quizzes:
        await message.answer("Testlar yoq.")
        return
    await message.answer(
        "Qaysi test natijalarini kormoqchisiz?",
        reply_markup=leaderboard_keyboard(quizzes),
        parse_mode="HTML"
    )

@router.callback_query(F.data.startswith("leaderboard_"))
async def show_leaderboard(call: CallbackQuery):
    quiz_id = int(call.data.split("_")[1])
    results = await get_quiz_leaderboard(quiz_id)
    quiz = await get_quiz_by_id(quiz_id)
    text = format_leaderboard(results, quiz['title'] if quiz else "")
    await call.message.edit_text(
        text,
        reply_markup=announce_winners_keyboard(quiz_id),
        parse_mode="HTML"
    )

# ========== SOVRINDORLAR ==========
@router.message(F.text == "🎉 Sovrindorlar")
async def announce_menu(message: Message):
    if not is_admin(message.from_user.id):
        return
    quizzes = await get_all_quizzes()
    if not quizzes:
        await message.answer("Testlar yoq.")
        return
    await message.answer(
        "G'oliblarni elon qilish uchun test tanlang:",
        reply_markup=leaderboard_keyboard(quizzes)
    )

@router.callback_query(F.data.startswith("announce_"))
async def announce_winners(call: CallbackQuery, bot: Bot):
    if not is_admin(call.from_user.id):
        return
    quiz_id = int(call.data.split("_")[1])
    results = await get_quiz_leaderboard(quiz_id)
    quiz = await get_quiz_by_id(quiz_id)
    if not results:
        await call.answer("Natijalar yoq!", show_alert=True)
        return

    medals = ["🥇", "🥈", "🥉"]
    announce_text = "VIKTORINA NATIJALARI ELON QILINDI!\n\n"
    announce_text += f"Test: <b>{quiz['title']}</b>\n\n"
    announce_text += "GOLIBLAR:\n\n"
    for i, r in enumerate(results[:3]):
        medal = medals[i] if i < 3 else f"{i+1}."
        name = r['full_name'] or r['username'] or "Noma'lum"
        pct = round((r['score'] / r['total_questions']) * 100) if r['total_questions'] else 0
        mins = r['duration_seconds'] // 60
        secs = r['duration_seconds'] % 60
        announce_text += (
            f"{medal} <b>{name}</b>\n"
            f"   To'g'ri: {r['score']}/{r['total_questions']} ({pct}%)\n"
            f"   Vaqt: {mins} min {secs} sek\n\n"
        )
    announce_text += f"Jami ishtirokchilar: <b>{len(results)}</b> ta\n\n"
    announce_text += "Goliblarga tabriklar! Sovrinlar yaqin orada topshiriladi!\nBarcha ishtirokchilar uchun rahmat!"

    users = await get_all_users()
    sent = 0
    for user in users:
        try:
            await bot.send_message(user['telegram_id'], announce_text, parse_mode="HTML")
            sent += 1
        except Exception:
            pass

    for i, r in enumerate(results[:3]):
        medal = medals[i]
        try:
            await bot.send_message(
                r['user_id'],
                f"Tabriklaymiz! Siz {medal} {i+1}-o'rindi egallladingiz!\n\n"
                f"Tez orada siz bilan boglanamiz.",
                parse_mode="HTML"
            )
        except Exception:
            pass

    await call.message.edit_text(
        f"Elon yuborildi! {sent} ta foydalanuvchiga xabar jonatildi.",
        parse_mode="HTML"
    )