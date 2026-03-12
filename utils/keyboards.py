from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from config import REQUIRED_CHANNELS

def subscription_keyboard():
    buttons = []
    for ch in REQUIRED_CHANNELS:
        buttons.append([InlineKeyboardButton(text=f"📢 {ch['name']}", url=ch['url'])])
    buttons.append([InlineKeyboardButton(text="✅ Tekshirish", callback_data="check_sub")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            # Referal tizimi HOZIRCHA O'CHIRILGAN — shuning uchun menyudan olib tashlandi.
            # [KeyboardButton(text="📝 Test Yechish"), KeyboardButton(text="💰 Balans")],
            # [KeyboardButton(text="👥 Referal"), KeyboardButton(text="📊 Mening Natijam")],
            [KeyboardButton(text="📝 Test Yechish"), KeyboardButton(text="📊 Mening Natijam")],
            [KeyboardButton(text="ℹ️ Ma'lumot")]
        ],
        resize_keyboard=True
    )

def admin_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📊 Statistika"), KeyboardButton(text="👥 Foydalanuvchilar")],
            [KeyboardButton(text="📝 Test Boshqaruvi"), KeyboardButton(text="🏆 Natijalar")],
            [KeyboardButton(text="📢 Xabar Yuborish"), KeyboardButton(text="🎉 Sovrindorlar")],
            [KeyboardButton(text="🔙 Foydalanuvchi Panel")]
        ],
        resize_keyboard=True
    )

def quiz_upload_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Qo'lda Kiritish", callback_data="quiz_manual")],
        [InlineKeyboardButton(text="📊 Excel Yuklash", callback_data="quiz_excel")]
    ])

def quiz_list_keyboard(quizzes, action="manage"):
    buttons = []
    for q in quizzes:
        status = "✅" if q['is_active'] else "⭕"
        buttons.append([InlineKeyboardButton(
            text=f"{status} {q['title']} (#{q['id']})",
            callback_data=f"quiz_{action}_{q['id']}"
        )])
    buttons.append([InlineKeyboardButton(text="🔙 Ortga", callback_data="admin_back")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def quiz_manage_keyboard(quiz_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Faollashtirish", callback_data=f"activate_{quiz_id}")],
        [InlineKeyboardButton(text="⚙️ Sozlamalarni O'zgartirish", callback_data=f"edit_settings_{quiz_id}")],
        [InlineKeyboardButton(text="🗑 O'chirish", callback_data=f"delete_quiz_{quiz_id}")],
        [InlineKeyboardButton(text="🔙 Ortga", callback_data="manage_quizzes")]
    ])

def answer_keyboard(question_num, total):
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🅐 A", callback_data=f"ans_{question_num}_A"),
            InlineKeyboardButton(text="🅑 B", callback_data=f"ans_{question_num}_B"),
            InlineKeyboardButton(text="🅒 C", callback_data=f"ans_{question_num}_C"),
            InlineKeyboardButton(text="🅓 D", callback_data=f"ans_{question_num}_D"),
        ]
    ])

def confirm_keyboard(action, data=""):
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Ha", callback_data=f"confirm_{action}_{data}"),
            InlineKeyboardButton(text="❌ Yo'q", callback_data="cancel")
        ]
    ])

def leaderboard_keyboard(quizzes):
    buttons = []
    for q in quizzes:
        buttons.append([InlineKeyboardButton(
            text=f"🏆 {q['title']}", callback_data=f"leaderboard_{q['id']}"
        )])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def announce_winners_keyboard(quiz_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 G'oliblarni E'lon Qilish", callback_data=f"announce_{quiz_id}")],
        [InlineKeyboardButton(text="🔙 Ortga", callback_data="admin_results")]
    ])