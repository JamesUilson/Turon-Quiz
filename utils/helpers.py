from aiogram import Bot
from config import REQUIRED_CHANNELS
from database.db import get_user

async def check_subscription(bot: Bot, user_id: int) -> bool:
    for ch in REQUIRED_CHANNELS:
        try:
            member = await bot.get_chat_member(ch['id'], user_id)
            if member.status in ('left', 'kicked', 'banned'):
                return False
        except Exception:
            return False
    return True

async def can_take_quiz(user_id: int) -> tuple:
    user = await get_user(user_id)
    if not user:
        return False, 0
    # Referal talabi HOZIRCHA O'CHIRILGAN — testni hamma yecha oladi.
    # ref_count = user['referral_count']
    # return ref_count >= QUIZ_REFERRAL_REQUIRED, ref_count
    ref_count = user['referral_count']
    return True, ref_count

def fmt_duration(seconds: int) -> str:
    m, s = divmod(int(seconds), 60)
    if m > 0:
        return f"{m} min {s} sek"
    return f"{s} sek"

def format_leaderboard(results: list, quiz_title: str = "") -> str:
    if not results:
        return "Hali natijalar yoq."
    medals = ["🥇", "🥈", "🥉"]
    title = f"Test: <b>{quiz_title}</b>\n\n" if quiz_title else ""
    text = f"🏆 <b>Natijalar Reytingi</b>\n{title}"
    text += f"Jami ishtirokchilar: <b>{len(results)}</b> ta\n\n"
    for i, r in enumerate(results[:15]):
        medal = medals[i] if i < 3 else f"{i+1}."
        name = r['full_name'] or r['username'] or "Noma'lum"
        pct = round((r['score'] / r['total_questions']) * 100) if r['total_questions'] else 0
        dur = fmt_duration(r['duration_seconds'])
        timeout = " (vaqt)" if r.get('is_timeout') else ""
        text += f"{medal} <b>{name}</b> — {r['score']}/{r['total_questions']} ({pct}%) | {dur}{timeout}\n"
    return text