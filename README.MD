# 🎯 Viktorina Bot

Professional Telegram Viktorina Bot — aiogram 3.x, SQLite, Excel

## 🚀 O'rnatish

```bash
cd viktorina_bot
pip install -r requirements.txt
cp .env.example .env
# .env faylini tahrirlang
python bot.py
```

## ⚙️ Sozlash

**.env fayl:**
```
BOT_TOKEN=your_token
ADMIN_IDS=123456789
```

**config.py — Kanallarni sozlash:**
```python
REQUIRED_CHANNELS = [
    {"id": "@kanal1", "name": "Kanal 1", "url": "https://t.me/kanal1"},
    {"id": "@kanal2", "name": "Kanal 2", "url": "https://t.me/kanal2"},
]
# QUIZ_REFERRAL_REQUIRED = 5  # Test uchun kerak referallar (HOZIRCHA O'CHIRILGAN)
# REFERRAL_BONUS = 1          # Har referalga ball (HOZIRCHA O'CHIRILGAN)
```

## 👤 Foydalanuvchi Paneli
- `/start` — Botni boshlash, obuna tekshirish, ro'yxat
- 📝 Test Yechish — Faol testni yechish
- 💰 Balans — Ball va referallar
- 👥 Referal — (HOZIRCHA O'CHIRILGAN)
- 📊 Mening Natijam — Shaxsiy natija

## 🔐 Admin Panel (`/admin`)
- 📊 Statistika
- 👥 Foydalanuvchilar + Excel export
- 📝 Test Boshqaruvi (qo'l + Excel)
- 🏆 Natijalar va Reyting
- 📢 Xabar Yuborish (broadcast)
- 🎉 Sovrindorlarni e'lon qilish

## 📊 Excel Format
| Savol | A | B | C | D | To'g'ri javob |
|-------|---|---|---|---|---------------|