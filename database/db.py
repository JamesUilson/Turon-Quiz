import aiosqlite
import os
from config import DB_PATH

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                telegram_id INTEGER UNIQUE NOT NULL,
                username TEXT,
                full_name TEXT,
                phone TEXT,
                referral_code TEXT UNIQUE,
                referred_by INTEGER,
                referral_count INTEGER DEFAULT 0,
                balance INTEGER DEFAULT 0,
                is_registered INTEGER DEFAULT 0,
                joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS quizzes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                is_active INTEGER DEFAULT 0,
                questions_per_user INTEGER DEFAULT 10,
                time_limit_minutes INTEGER DEFAULT 0,
                per_question_seconds INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_id INTEGER NOT NULL,
                question_text TEXT NOT NULL,
                option_a TEXT NOT NULL,
                option_b TEXT NOT NULL,
                option_c TEXT NOT NULL,
                option_d TEXT NOT NULL,
                correct_answer TEXT NOT NULL,
                order_num INTEGER DEFAULT 0,
                FOREIGN KEY (quiz_id) REFERENCES quizzes(id)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS quiz_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                quiz_id INTEGER NOT NULL,
                score INTEGER DEFAULT 0,
                total_questions INTEGER DEFAULT 0,
                answers TEXT DEFAULT '{}',
                question_ids TEXT DEFAULT '[]',
                started_at TIMESTAMP,
                completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                duration_seconds INTEGER DEFAULT 0,
                is_timeout INTEGER DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(telegram_id),
                FOREIGN KEY (quiz_id) REFERENCES quizzes(id)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS announcements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()

# ========== USER FUNCTIONS ==========
async def get_user(telegram_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE telegram_id=?", (telegram_id,)) as cur:
            return await cur.fetchone()

async def create_user(telegram_id: int, username: str, referred_by: int = None):
    import random, string
    code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT OR IGNORE INTO users (telegram_id, username, referral_code, referred_by)
            VALUES (?, ?, ?, ?)
        """, (telegram_id, username, code, referred_by))
        await db.commit()
    # Referal tizimi HOZIRCHA O'CHIRILGAN.
    # if referred_by:
    #     await increment_referral(referred_by)

async def update_user_profile(telegram_id: int, full_name: str, phone: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            UPDATE users SET full_name=?, phone=?, is_registered=1 WHERE telegram_id=?
        """, (full_name, phone, telegram_id))
        await db.commit()

async def increment_referral(referrer_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            UPDATE users SET referral_count = referral_count + 1, balance = balance + 1
            WHERE telegram_id=?
        """, (referrer_id,))
        await db.commit()

async def get_user_by_referral_code(code: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE referral_code=?", (code,)) as cur:
            return await cur.fetchone()

async def get_all_users():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users ORDER BY joined_at DESC") as cur:
            return await cur.fetchall()

async def get_stats():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM users") as cur:
            total_users = (await cur.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM users WHERE is_registered=1") as cur:
            registered = (await cur.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM quiz_results") as cur:
            total_results = (await cur.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM quizzes") as cur:
            total_quizzes = (await cur.fetchone())[0]
    return {"total_users": total_users, "registered": registered,
            "total_results": total_results, "total_quizzes": total_quizzes}

# ========== QUIZ FUNCTIONS ==========
async def get_active_quiz():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM quizzes WHERE is_active=1 LIMIT 1") as cur:
            return await cur.fetchone()

async def get_all_quizzes():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM quizzes ORDER BY created_at DESC") as cur:
            return await cur.fetchall()

async def get_quiz_by_id(quiz_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM quizzes WHERE id=?", (quiz_id,)) as cur:
            return await cur.fetchone()

async def get_quiz_questions(quiz_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM questions WHERE quiz_id=? ORDER BY order_num", (quiz_id,)
        ) as cur:
            return await cur.fetchall()

async def get_random_questions(quiz_id: int, count: int):
    """Get N random questions from quiz — each user gets different order"""
    import random
    all_q = await get_quiz_questions(quiz_id)
    all_q = [dict(q) for q in all_q]
    random.shuffle(all_q)
    return all_q[:count]

async def create_quiz(title: str, description: str = "", questions_per_user: int = 10,
                      time_limit_minutes: int = 0, per_question_seconds: int = 0):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("""
            INSERT INTO quizzes (title, description, questions_per_user, time_limit_minutes, per_question_seconds)
            VALUES (?, ?, ?, ?, ?)
        """, (title, description, questions_per_user, time_limit_minutes, per_question_seconds))
        await db.commit()
        return cur.lastrowid

async def update_quiz_settings(quiz_id: int, questions_per_user: int,
                                time_limit_minutes: int, per_question_seconds: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            UPDATE quizzes SET questions_per_user=?, time_limit_minutes=?, per_question_seconds=?
            WHERE id=?
        """, (questions_per_user, time_limit_minutes, per_question_seconds, quiz_id))
        await db.commit()

async def add_question(quiz_id, question, a, b, c, d, correct, order_num=0):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO questions (quiz_id, question_text, option_a, option_b, option_c, option_d, correct_answer, order_num)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (quiz_id, question, a, b, c, d, correct.upper(), order_num))
        await db.commit()

async def set_active_quiz(quiz_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE quizzes SET is_active=0")
        await db.execute("UPDATE quizzes SET is_active=1 WHERE id=?", (quiz_id,))
        await db.commit()

async def deactivate_all_quizzes():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE quizzes SET is_active=0")
        await db.commit()

async def delete_quiz(quiz_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM questions WHERE quiz_id=?", (quiz_id,))
        await db.execute("DELETE FROM quizzes WHERE id=?", (quiz_id,))
        await db.commit()

async def has_user_completed_quiz(user_id: int, quiz_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT id FROM quiz_results WHERE user_id=? AND quiz_id=?", (user_id, quiz_id)
        ) as cur:
            return await cur.fetchone() is not None

async def save_result(user_id: int, quiz_id: int, score: int, total: int,
                      answers: str, question_ids: str, started_at: str,
                      duration_seconds: int, is_timeout: int = 0):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO quiz_results
              (user_id, quiz_id, score, total_questions, answers, question_ids,
               started_at, duration_seconds, is_timeout)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, quiz_id, score, total, answers, question_ids,
              started_at, duration_seconds, is_timeout))
        await db.commit()

async def get_quiz_leaderboard(quiz_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT qr.*, u.full_name, u.phone, u.username
            FROM quiz_results qr
            JOIN users u ON qr.user_id = u.telegram_id
            WHERE qr.quiz_id=?
            ORDER BY qr.score DESC, qr.duration_seconds ASC, qr.completed_at ASC
        """, (quiz_id,)) as cur:
            return await cur.fetchall()

async def get_all_results():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT qr.*, u.full_name, u.phone, u.username, q.title as quiz_title
            FROM quiz_results qr
            JOIN users u ON qr.user_id = u.telegram_id
            JOIN quizzes q ON qr.quiz_id = q.id
            ORDER BY qr.completed_at DESC
        """) as cur:
            return await cur.fetchall()

async def count_quiz_questions(quiz_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT COUNT(*) FROM questions WHERE quiz_id=?", (quiz_id,)
        ) as cur:
            return (await cur.fetchone())[0]

async def toggle_quiz_active(quiz_id: int) -> int:
    """Faollashtirish/o'chirish toggle — bir vaqtda bir nechta faol bo'lishi mumkin"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT is_active FROM quizzes WHERE id=?", (quiz_id,)) as cur:
            row = await cur.fetchone()
        if row:
            new_state = 0 if row[0] == 1 else 1
            await db.execute("UPDATE quizzes SET is_active=? WHERE id=?", (new_state, quiz_id))
            await db.commit()
            return new_state
    return 0

async def get_active_quizzes():
    """Barcha faol testlar ro'yxati"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM quizzes WHERE is_active=1 ORDER BY created_at DESC"
        ) as cur:
            return await cur.fetchall()

async def get_user_all_results(user_id: int):
    """Foydalanuvchining barcha testlardagi natijalari"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT qr.*, q.title as quiz_title, q.questions_per_user
            FROM quiz_results qr
            JOIN quizzes q ON qr.quiz_id = q.id
            WHERE qr.user_id = ?
            ORDER BY qr.completed_at DESC
        """, (user_id,)) as cur:
            return await cur.fetchall()

async def get_user_rank_in_quiz(user_id: int, quiz_id: int) -> tuple:
    """Foydalanuvchining o'rni va jami ishtirokchilar soni"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT COUNT(*) FROM quiz_results
            WHERE quiz_id=? AND (
                score > (SELECT score FROM quiz_results WHERE user_id=? AND quiz_id=?)
                OR (score = (SELECT score FROM quiz_results WHERE user_id=? AND quiz_id=?)
                    AND duration_seconds < (SELECT duration_seconds FROM quiz_results WHERE user_id=? AND quiz_id=?))
            )
        """, (quiz_id, user_id, quiz_id, user_id, quiz_id, user_id, quiz_id)) as cur:
            rank = (await cur.fetchone())[0] + 1
        async with db.execute(
            "SELECT COUNT(*) FROM quiz_results WHERE quiz_id=?", (quiz_id,)
        ) as cur:
            total = (await cur.fetchone())[0]
    return rank, total