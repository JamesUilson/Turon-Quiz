from dotenv import load_dotenv
import os

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
ADMIN_IDS = list(map(int, os.getenv("ADMIN_IDS", "123456789").split(",")))

# Majburiy kanallar
REQUIRED_CHANNELS = [
    {"id": "@turonbankuz", "name": "Kanal 1", "url": "https://t.me/turonbankuz"},
    {"id": "@Uzbek_limoni", "name": "Kanal 1", "url": "https://t.me/Uzbek_limoni"},
    {"id": "@turonbankmatbuotkotib", "name": "Kanal 2", "url": "https://t.me/turonbankmatbuotkotib"},
    {"id": "@kuchkarov_blog", "name": "Kanal 3", "url": "https://t.me/kuchkarov_blog"},
    {"id": "@Uzbeklimoni", "name": "Kanal 4", "url": "https://t.me/Uzbeklimoni"},
     {"id": "@BaxaTech2025", "name": "Kanal 4", "url": "https://t.me/BaxaTech2025"},
]

# Referal sozlamalari
REFERRAL_BONUS = 1           # Har bir referal uchun ball
QUIZ_REFERRAL_REQUIRED = 5   # Test yechish uchun kerak referallar
DB_PATH = "data/viktorina.db"

WELCOME_TEXT = """
🎯 <b>Viktorinaga Xush Kelibsiz!</b>

📋 <b>Viktorina haqida:</b>
Bu yerda siz bilim va ziyrakligingizni sinab ko'rishingiz hamda sovrinlar yutib olishingiz mumkin!

🏆 <b>Qanday ishtirok etish mumkin?</b>
1️⃣ Barcha majburiy kanallarga obuna bo'ling
2️⃣ Ism-familiya va telefon raqamingizni kiriting
3️⃣ Do'stlaringizni taklif qiling (5 ta)
4️⃣ Testni boshlang va eng yuqori ball to'plang!

🎁 <b>Sovrinlar:</b>
• 1-o'rin: Maxsus sovrin
• 2-o'rin: Qimmatli hadya
• 3-o'rin: Esdalik sovrin

📊 <b>Qoidalar:</b>
• Har bir to'g'ri javob uchun ball beriladi
• Natijalar elon qilinganida g'oliblar tabriklandi
• Ishtirok etish BEPUL!

👇 Boshlash uchun /start ni bosing!
"""

# =============================================
# RASMLAR — file_id yoki URL
# Ishlatish: Botga rasm yuboring, /get_file_id
# buyrug'i bilan file_id ni oling va shu yerga qo'ying
# URL ham ishlaydi, lekin file_id tezroq va ishonchli
# =============================================
PHOTOS = {
    "welcome": "AgACAgIAAxkBAAIHQmmw1FcC8CdKfIraoWP5LqaSFOwQAAJcFmsbEcaISUX2Wk8IHDm_AQADAgADeQADOgQ",   # /start va Ma'lumot uchun rasm
    "results":  "AgACAgIAAxkBAAIHPGmw0tdaHRneHxH3d42tB-4gGJkEAAJYFmsbEcaISaQcXH-5xRIcAQADAgADeQADOgQ",   # Natijalar uchun rasm
    "referral": "AgACAgIAAxkBAAIHOGmw0pF9HC9T-hkk9T3DPAABzqYZ5wACVhZrGxHGiEk65V9RUaFqBwEAAwIAA3kAAzoE",   # Referal uchun rasm
    "balance":  "AgACAgIAAxkBAAIHPmmw0uoC3v4el3t4eI8IE-4uHp_bAAJZFmsbEcaISdGcG4o1aH6gAQADAgADeQADOgQ",   # Balans uchun rasm
    "quiz":     "AgACAgIAAxkBAAIHQGmw0-HcIgfAa7LZuM-FL19f1n4OAAJbFmsbEcaISeKfadzUWJnRAQADAgADeQADOgQ",   # Test boshlanganda rasm
}
# None bo'lsa — rasmsiz, faqat matn yuboriladi