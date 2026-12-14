import asyncio, csv, io, json, random, secrets, string
from datetime import datetime
from decimal import Decimal
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import (Message, CallbackQuery, BufferedInputFile,
                           InlineKeyboardMarkup, InlineKeyboardButton,
                           ReplyKeyboardMarkup, KeyboardButton)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from app.config import config, validate_config
from app.db import init_db, close_db, get_pool
from app.states import Registration, AddLesson, UploadQuestions, UploadExam
from app.keyboards import main_menu, subscribe_kb, lesson_kb, question_kb, admin_kb
from app.certificates import make_certificate

bot = Bot(config.bot_token)
dp = Dispatcher(storage=MemoryStorage())

MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}

# ---------------------------------------------------------------------------
# 👨‍🏫 USTOZ BO'LIMI
# ---------------------------------------------------------------------------
TEACHER_SECTIONS = {
    "about":    ("👨‍🏫", "Ustoz haqida"),
    "results":  ("🏅", "Ustoz natijalari"),
    "students": ("🎓", "O'quvchilar natijalari"),
    "attest":   ("📜", "Attestatsiya natijalari"),
}
TEACHER_BUTTON = "👨‍🏫 Ustoz haqida"


class TeacherEdit(StatesGroup):
    body = State()
    media = State()


def teacher_kb() -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=f"{icon} {title}", callback_data=f"t:{key}")]
            for key, (icon, title) in TEACHER_SECTIONS.items()]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def teacher_admin_kb() -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=f"✏️ {icon} {title}", callback_data=f"te:{key}")]
            for key, (icon, title) in TEACHER_SECTIONS.items()]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def init_teacher_table():
    async with get_pool().acquire() as c:
        await c.execute("""
            CREATE TABLE IF NOT EXISTS teacher_sections(
                section TEXT PRIMARY KEY,
                body TEXT NOT NULL DEFAULT '',
                media TEXT NOT NULL DEFAULT '[]',
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)


def progress_bar(pct: float, length: int = 10) -> str:
    filled = int(round(pct / 100 * length))
    return "🟩" * filled + "⬜" * (length - filled)


def result_emoji(pct: float) -> str:
    if pct >= 90:
        return "🏆🔥 Ajoyib natija! A+ darajasi!"
    if pct >= 70:
        return "🎉👏 Juda yaxshi! Davom eting!"
    if pct >= 50:
        return "💪🙂 Yomon emas, yana bir oz harakat!"
    return "📖🌱 Hech qisi yo'q, takrorlash bilan yaxshilanadi!"


def is_admin(uid: int) -> bool:
    return uid in config.admin_ids


async def is_subscribed(uid: int) -> bool:
    try:
        member = await bot.get_chat_member(config.channel_username, uid)
        return member.status in ("member", "administrator", "creator")
    except Exception:
        return False


async def get_user(uid):
    async with get_pool().acquire() as c:
        return await c.fetchrow("SELECT * FROM users WHERE id=$1", uid)


async def require_user(message: Message) -> bool:
    user = await get_user(message.from_user.id)
    if not user:
        await message.answer("🔐 Avval /start orqali ro'yxatdan o'ting.")
        return False
    return True


async def ensure_member_message(message: Message):
    if not await is_subscribed(message.from_user.id):
        await message.answer(
            "📢 Botdan foydalanish uchun avval @Ishtixonkimyo kanaliga obuna bo'ling.",
            reply_markup=subscribe_kb(config.channel_url)
        )
        return False
    return True


async def ensure_member_callback(call: CallbackQuery):
    if not await is_subscribed(call.from_user.id):
        await call.answer("📢 Avval kanalga obuna bo'ling.", show_alert=True)
        await call.message.answer(
            "📢 Kanalga obuna bo'ling va qayta tekshiring. ✅",
            reply_markup=subscribe_kb(config.channel_url)
        )
        return False
    return True


@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    if not await is_subscribed(message.from_user.id):
        await message.answer(
            f"👋 Assalomu alaykum! {config.project_name} botiga xush kelibsiz! 🎓✨\n\n"
            "📝 Ro'yxatdan o'tishdan oldin <b>natijalar e'lon qilinadigan va A+ olish yo'lidagi "
            "xatolarni tuzatish o'rgatiladigan</b> kanalga obuna bo'ling 👇",
            reply_markup=subscribe_kb(config.channel_url),
            parse_mode="HTML",
        )
        return
    user = await get_user(message.from_user.id)
    if user:
        await message.answer(
            f"👋 Xush kelibsiz, {user['full_name']}! 🌟\n"
            "🚀 A+ GURUHIDA O'QISH SIZGA HAM NASIB ETSIN. Omad! 💪",
            reply_markup=main_menu(is_admin(message.from_user.id))
        )
        return
    await state.set_state(Registration.full_name)
    await message.answer("📋 Ro'yxatdan o'tish.\n👤 Ism-familiyangizni to'liq kiriting:")


@dp.callback_query(F.data == "check_sub")
async def check_sub(call: CallbackQuery, state: FSMContext):
    if not await is_subscribed(call.from_user.id):
        await call.answer("❌ Obuna aniqlanmadi. Kanalga qo'shiling.", show_alert=True)
        return
    await call.answer("✅ Obuna tasdiqlandi!")
    user = await get_user(call.from_user.id)
    if user:
        await call.message.answer(
            "✅ Obuna tasdiqlandi. 🏠 Asosiy menyu:",
            reply_markup=main_menu(is_admin(call.from_user.id))
        )
    else:
        await state.set_state(Registration.full_name)
        await call.message.answer("📋 Ro'yxatdan o'tish.\n👤 Ism-familiyangizni to'liq kiriting:")


@dp.message(Registration.full_name)
async def reg_name(message: Message, state: FSMContext):
    if not message.text or len(message.text.strip()) < 5:
        await message.answer("⚠️ Iltimos, ism-familiyangizni to'liq kiriting.")
        return
    await state.update_data(full_name=message.text.strip())
    await state.set_state(Registration.phone)
    await message.answer(
        "📞 Telefon raqamingizni yuboring:",
        reply_markup=ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True)]],
            resize_keyboard=True, one_time_keyboard=True
        )
    )


@dp.message(Registration.phone)
async def reg_phone(message: Message, state: FSMContext):
    phone = message.contact.phone_number if message.contact else (message.text or "").strip()
    if len(phone) < 7:
        await message.answer("⚠️ Telefon raqamini yuboring yoki yozing.")
        return
    await state.update_data(phone=phone)
    await state.set_state(Registration.school)
    await message.answer("🏫 Maktabingiz yoki ta'lim muassasangiz nomini yozing:")


@dp.message(Registration.school)
async def reg_school(message: Message, state: FSMContext):
    if not message.text or not message.text.strip():
        await message.answer("⚠️ Maktabingiz nomini matn ko'rinishida kiriting.")
        return
    await state.update_data(school=message.text.strip())
    await state.set_state(Registration.grade)
    await message.answer(
        "🎒 Sinfingizni tanlang:",
        reply_markup=ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="9-sinf"), KeyboardButton(text="10-sinf"),
                       KeyboardButton(text="11-sinf")]],
            resize_keyboard=True, one_time_keyboard=True
        )
    )


@dp.message(Registration.grade)
async def reg_grade(message: Message, state: FSMContext):
    if message.text not in ("9-sinf", "10-sinf", "11-sinf"):
        await message.answer("⚠️ 9-sinf, 10-sinf yoki 11-sinfni tanlang.")
        return
    await state.update_data(grade=message.text)
    await state.set_state(Registration.district)
    await message.answer("📍 Tuman / hududingizni yozing:")


@dp.message(Registration.district)
async def reg_district(message: Message, state: FSMContext):
    if not message.text or not message.text.strip():
        await message.answer("⚠️ Tuman / hududingizni matn ko'rinishida kiriting.")
        return
    data = await state.get_data()
    async with get_pool().acquire() as c:
        await c.execute("""
            INSERT INTO users(id,full_name,phone,school,grade,district)
            VALUES($1,$2,$3,$4,$5,$6)
            ON CONFLICT(id) DO UPDATE SET full_name=EXCLUDED.full_name,
            phone=EXCLUDED.phone,school=EXCLUDED.school,grade=EXCLUDED.grade,
            district=EXCLUDED.district,is_active=TRUE
        """, message.from_user.id, data["full_name"], data["phone"],
             data["school"], data["grade"], message.text.strip())
    await state.clear()
    await message.answer(
        "🎉✅ Ro'yxatdan o'tish yakunlandi! Xush kelibsiz! 🥳\n\n"
        "📊 Ballar quyidagicha hisoblanadi:\n"
        "📚 Dars testlari — 20%\n"
        "📝 Yakuniy sinov — 80%\n\n"
        "🚀 Muvaffaqiyatlar tilaymiz!",
        reply_markup=main_menu(is_admin(message.from_user.id))
    )


@dp.message(F.text == "📚 Darslar")
async def lessons(message: Message):
    if not await ensure_member_message(message) or not await require_user(message): return
    async with get_pool().acquire() as c:
        rows = await c.fetch("SELECT id,title,day_number FROM lessons WHERE is_published=TRUE ORDER BY day_number,id")
    if not rows:
        await message.answer("⏳ Hozircha darslar joylanmagan. Tez orada e'lon qilinadi! 🔔")
        return
    await message.answer("📚 Darsni tanlang 👇", reply_markup=lesson_kb(rows))


@dp.callback_query(F.data.startswith("lesson:"))
async def open_lesson(call: CallbackQuery):
    if not await ensure_member_callback(call): return
    if not await get_user(call.from_user.id):
        await call.answer("🔐 Avval /start orqali ro'yxatdan o'ting.", show_alert=True); return
    lid = int(call.data.split(":")[1])
    async with get_pool().acquire() as c:
        lesson = await c.fetchrow("SELECT * FROM lessons WHERE id=$1 AND is_published=TRUE", lid)
        count = await c.fetchval("SELECT COUNT(*) FROM lesson_questions WHERE lesson_id=$1", lid)
    if not lesson:
        await call.answer("❌ Dars topilmadi.", show_alert=True); return
    text = f"📘 {lesson['day_number']}-kun: {lesson['title']}\n\n{lesson['body']}"
    await call.message.answer(text)
    if lesson["media_type"] == "video" and lesson["media_file_id"]:
        await call.message.answer_video(lesson["media_file_id"], caption="🎬 Dars videosi")
    elif lesson["media_type"] == "document" and lesson["media_file_id"]:
        await call.message.answer_document(lesson["media_file_id"], caption="📄 Dars materiali")
    elif lesson["media_type"] == "photo" and lesson["media_file_id"]:
        await call.message.answer_photo(lesson["media_file_id"], caption="🖼 Dars rasmi")
    if count:
        await call.message.answer(
            f"🧠 Ushbu dars bo'yicha {count} ta test mavjud. Bilimingizni sinab ko'ring! 💡",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(
                    text="🧪 Dars testini boshlash", callback_data=f"ltstart:{lid}"
                )]]
            )
        )
    await call.answer()


@dp.message(F.text == "🧪 Testlar")
async def test_menu(message: Message):
    if not await ensure_member_message(message) or not await require_user(message): return
    async with get_pool().acquire() as c:
        rows = await c.fetch("""
            SELECT l.id,l.title,l.day_number,COUNT(q.id) qcount
            FROM lessons l JOIN lesson_questions q ON q.lesson_id=l.id
            WHERE l.is_published=TRUE GROUP BY l.id ORDER BY l.day_number
        """)
    if not rows:
        await message.answer("⏳ Hozircha testlar mavjud emas."); return
    await message.answer("🧪 Test ishlash uchun darsni tanlang 👇", reply_markup=lesson_kb(rows))


@dp.callback_query(F.data.startswith("ltstart:"))
async def lesson_test_start(call: CallbackQuery):
    if not await ensure_member_callback(call): return
    lid = int(call.data.split(":")[1])
    async with get_pool().acquire() as c:
        existing = await c.fetchrow("SELECT * FROM lesson_attempts WHERE user_id=$1 AND lesson_id=$2",
                                    call.from_user.id, lid)
        qs = await c.fetch("SELECT * FROM lesson_questions WHERE lesson_id=$1 ORDER BY id", lid)
    if not qs:
        await call.answer("❌ Bu dars uchun test savollari yo'q.", show_alert=True); return
    if existing:
        await call.message.answer(
            f"ℹ️ Bu dars testini avval ishlagansiz: {existing['correct_count']}/{existing['total_count']} "
            f"({float(existing['percentage']):.1f}%)\n"
            f"{progress_bar(float(existing['percentage']))}\n"
            "🔒 Ball qayta hisoblanmaydi."
        )
        await call.answer()
        return
    await call.message.answer("🚀 Test boshlandi! Omad! 🍀")
    await run_lesson_question(call.message, call.from_user.id, lid, [dict(q) for q in qs], 0, [])
    await call.answer()


async def run_lesson_question(message, uid, lid, qs, idx, answers):
    lesson_sessions[uid] = {"lid": lid, "qs": qs, "idx": idx, "answers": answers}
    q = qs[idx]
    opts = {"A": q["option_a"], "B": q["option_b"], "C": q["option_c"], "D": q["option_d"]}
    await message.answer(
        f"🧪 Savol {idx+1}/{len(qs)}\n{progress_bar((idx)/len(qs)*100)}\n\n❓ {q['question']}",
        reply_markup=question_kb("la", q["id"], opts)
    )


lesson_sessions = {}
exam_sessions = {}


@dp.callback_query(F.data.startswith("la:"))
async def lesson_answer(call: CallbackQuery):
    if not await ensure_member_callback(call): return
    _, qid, answer = call.data.split(":")
    s = lesson_sessions.get(call.from_user.id)
    if not s: await call.answer("⌛ Test sessiyasi tugagan. Qayta boshlang.", show_alert=True); return
    q = s["qs"][s["idx"]]
    if int(qid) != q["id"]: await call.answer("⚠️ Savol mos kelmadi.", show_alert=True); return
    s["answers"].append(answer)
    correct = q["correct"]
    explanation = q["explanation"] or "Izoh kiritilmagan."
    await call.message.edit_reply_markup(reply_markup=None)
    await call.message.answer(
        ("✅ To'g'ri! Barakalla! 🎯" if answer == correct else f"❌ Noto'g'ri. To'g'ri javob: {correct}") +
        f"\n💡 {explanation}"
    )
    s["idx"] += 1
    if s["idx"] < len(s["qs"]):
        await run_lesson_question(call.message, call.from_user.id, s["lid"], s["qs"], s["idx"], s["answers"])
    else:
        total = len(s["qs"])
        score = sum(1 for i, a in enumerate(s["answers"]) if a == s["qs"][i]["correct"])
        pct = round(score / total * 100, 2)
        async with get_pool().acquire() as c:
            await c.execute("""
                INSERT INTO lesson_attempts(user_id,lesson_id,correct_count,total_count,percentage)
                VALUES($1,$2,$3,$4,$5) ON CONFLICT(user_id,lesson_id) DO NOTHING
            """, call.from_user.id, s["lid"], score, total, pct)
        lesson_sessions.pop(call.from_user.id, None)
        await call.message.answer(
            f"🏁 Dars testi yakunlandi!\n"
            f"📊 Natija: {score}/{total} ({pct:.1f}%)\n"
            f"{progress_bar(pct)}\n\n"
            f"{result_emoji(pct)}\n"
            "➕ Natijangiz darslar bo'limidagi umumiy 20% ballga qo'shildi."
        )
    await call.answer()


@dp.message(F.text == "📝 Yakuniy sinov")
async def final_exam(message: Message):
    if not await ensure_member_message(message) or not await require_user(message): return
    uid = message.from_user.id
    async with get_pool().acquire() as c:
        existing = await c.fetchrow("SELECT * FROM exam_attempts WHERE user_id=$1", uid)
        qcount = await c.fetchval("SELECT COUNT(*) FROM exam_questions")
    if existing:
        if existing["is_submitted"]:
            await message.answer(
                f"✅ Yakuniy sinov topshirilgan: {existing['correct_count']}/{existing['total_count']} "
                f"({float(existing['percentage']):.1f}%)\n"
                "🔒 Bir urinish qoidasi amal qiladi.",
                parse_mode="HTML",
            )
        else:
            await message.answer(
                "⏯ Sizda boshlangan yakuniy sinov mavjud. /resume_exam buyrug'i bilan davom ettiring.",
                parse_mode="HTML",
            )
        return
    if qcount < config.final_question_count:
        await message.answer(
            "⏳ Yakuniy sinovga qatnashib pul mukofotiga ega bo'ling va o'z darajangizni aniqlang.\n\n"
            "Sinov 28-dekabr kuni Ishtixon sh. Kelajak markazi binosida bo'lib o'tadi. Mo'ljal Hokimyat\n"
            "<b>Mukofot jamg'armasi grant va pul 2 550 000 so'm</b>",
            parse_mode="HTML",
        )
        return
    async with get_pool().acquire() as c:
        rows = await c.fetch("SELECT * FROM exam_questions ORDER BY random() LIMIT $1", config.final_question_count)
        ids = [r["id"] for r in rows]
        await c.execute("INSERT INTO exam_attempts(user_id,question_ids,total_count) VALUES($1,$2,$3)",
                        uid, ids, len(ids))
    exam_sessions[uid] = {"qs": [dict(r) for r in rows], "idx": 0, "answers": {}}
    await message.answer(
        f"⚠️🔥 Yakuniy sinov boshlandi!\n"
        f"📋 {config.final_question_count} ta savol, bir urinish.\n"
        "👉 Javobni tanlaganingizdan keyin keyingi savol chiqadi.\n"
        "🍀 Omad tilaymiz!"
    )
    await run_exam_question(message, uid)


async def run_exam_question(message, uid):
    s = exam_sessions[uid]
    q = s["qs"][s["idx"]]
    opts = {"A": q["option_a"], "B": q["option_b"], "C": q["option_c"], "D": q["option_d"]}
    await message.answer(
        f"📝 Yakuniy sinov {s['idx']+1}/{len(s['qs'])}\n"
        f"{progress_bar(s['idx']/len(s['qs'])*100)}\n\n❓ {q['question']}",
        reply_markup=question_kb("ea", q["id"], opts)
    )


@dp.message(Command("resume_exam"))
async def resume_exam(message: Message):
    uid = message.from_user.id
    if not await ensure_member_message(message):
        return
    if not await get_user(uid):
        await message.answer("🔐 Avval /start orqali ro'yxatdan o'ting.")
        return
    if uid not in exam_sessions:
        async with get_pool().acquire() as c:
            attempt = await c.fetchrow(
                "SELECT question_ids,answers,is_submitted FROM exam_attempts WHERE user_id=$1", uid
            )
            if not attempt or attempt["is_submitted"]:
                await message.answer("🤷 Davom ettiriladigan yakuniy sinov topilmadi.")
                return
            rows = await c.fetch(
                "SELECT * FROM exam_questions WHERE id=ANY($1::bigint[])", attempt["question_ids"]
            )
        by_id = {r["id"]: dict(r) for r in rows}
        ordered = [by_id[qid] for qid in attempt["question_ids"] if qid in by_id]
        saved = attempt["answers"] or {}
        if isinstance(saved, str):
            saved = json.loads(saved)
        next_idx = 0
        while next_idx < len(ordered) and str(ordered[next_idx]["id"]) in saved:
            next_idx += 1
        if len(ordered) != config.final_question_count:
            await message.answer("⚠️ Sinov savollari bazada to'liq topilmadi. Admin bilan bog'laning.")
            return
        if next_idx >= len(ordered):
            exam_sessions[uid] = {"qs": ordered, "idx": len(ordered), "answers": saved}
            await finish_exam(message, uid)
            return
        exam_sessions[uid] = {"qs": ordered, "idx": next_idx, "answers": saved}
    await message.answer("▶️ Yakuniy sinov davom ettirilmoqda. Omad! 🍀")
    await run_exam_question(message, uid)


@dp.callback_query(F.data.startswith("ea:"))
async def exam_answer(call: CallbackQuery):
    if not await ensure_member_callback(call): return
    _, qid, answer = call.data.split(":")
    s = exam_sessions.get(call.from_user.id)
    if not s: await call.answer("⌛ Sinov sessiyasi topilmadi.", show_alert=True); return
    q = s["qs"][s["idx"]]
    if int(qid) != q["id"]: await call.answer("⚠️ Savol mos kelmadi.", show_alert=True); return
    s["answers"][str(q["id"])] = answer
    async with get_pool().acquire() as c:
        await c.execute("UPDATE exam_attempts SET answers=$2::jsonb WHERE user_id=$1 AND is_submitted=FALSE",
                        call.from_user.id, json.dumps(s["answers"]))
    await call.message.edit_reply_markup(reply_markup=None)
    s["idx"] += 1
    if s["idx"] < len(s["qs"]):
        await run_exam_question(call.message, call.from_user.id)
    else:
        await finish_exam(call.message, call.from_user.id)
    await call.answer()


async def finish_exam(message, uid):
    s = exam_sessions.pop(uid)
    correct = sum(1 for q in s["qs"] if s["answers"].get(str(q["id"])) == q["correct"])
    total = len(s["qs"])
    pct = round(correct / total * 100, 2)
    async with get_pool().acquire() as c:
        await c.execute("""
            UPDATE exam_attempts SET answers=$2::jsonb,correct_count=$3,percentage=$4,
            is_submitted=TRUE,submitted_at=NOW() WHERE user_id=$1
        """, uid, json.dumps(s["answers"]), correct, pct)
    await message.answer(
        f"🏁🎊 Yakuniy sinov yakunlandi!\n"
        f"📊 Natija: {correct}/{total} ({pct:.1f}%)\n"
        f"{progress_bar(pct)}\n\n"
        f"{result_emoji(pct)}\n"
        "➕ Yakuniy umumiy ball reytingga qo'shiladi."
    )
    await send_result_and_certificate(uid, message)


async def calculate_scores(conn, uid):
    lesson_pct = await conn.fetchval("""
        SELECT COALESCE(AVG(x.pct),0) FROM (
          SELECT CASE WHEN COUNT(q.id)=0 THEN 0
            WHEN a.user_id IS NULL THEN 0 ELSE a.percentage END AS pct
          FROM lessons l LEFT JOIN lesson_attempts a ON a.lesson_id=l.id AND a.user_id=$1
          LEFT JOIN lesson_questions q ON q.lesson_id=l.id
          WHERE l.is_published=TRUE GROUP BY l.id,a.user_id,a.percentage
        ) x
    """, uid)
    exam_pct = await conn.fetchval("SELECT percentage FROM exam_attempts WHERE user_id=$1 AND is_submitted=TRUE", uid)
    lesson_score = float(lesson_pct or 0) * config.lesson_weight / 100
    exam_score = float(exam_pct or 0) * config.exam_weight / 100
    return round(lesson_score + exam_score, 2), round(lesson_score, 2), round(exam_score, 2)


async def send_result_and_certificate(uid, message=None):
    async with get_pool().acquire() as c:
        user = await c.fetchrow("SELECT * FROM users WHERE id=$1", uid)
        exam = await c.fetchrow("SELECT * FROM exam_attempts WHERE user_id=$1 AND is_submitted=TRUE", uid)
        if not exam: return
        total_score, lesson_score, exam_score = await calculate_scores(c, uid)
        rank = await c.fetchval("""
          SELECT 1 + COUNT(*) FROM (
            SELECT u.id,
              (
                COALESCE(
                  (SELECT SUM(a.percentage) /
                    GREATEST((SELECT COUNT(*) FROM lessons WHERE is_published=TRUE),1)
                   FROM lesson_attempts a
                   JOIN lessons l ON l.id=a.lesson_id AND l.is_published=TRUE
                   WHERE a.user_id=u.id), 0
                ) * $2/100
                + COALESCE(
                  (SELECT e.percentage FROM exam_attempts e
                   WHERE e.user_id=u.id AND e.is_submitted=TRUE), 0
                ) * $3/100
              ) AS score
            FROM users u
          ) z WHERE z.score > $1
        """, total_score, config.lesson_weight, config.exam_weight)
        code = "AP27-" + "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(8))
        row = await c.fetchrow("SELECT certificate_code FROM certificates WHERE user_id=$1", uid)
        if row:
            code = row["certificate_code"]
        else:
            await c.execute("INSERT INTO certificates(user_id,certificate_code,total_score) VALUES($1,$2,$3)",
                            uid, code, total_score)
        await c.execute("UPDATE certificates SET total_score=$2 WHERE user_id=$1", uid, total_score)
    pdf = make_certificate(user["full_name"], code, total_score * 10, int(rank or 1))
    target = message or await bot.send_message(uid, "📬 Natijangiz tayyor.")
    rank_icon = MEDALS.get(int(rank or 1), "🏅")
    await target.answer_document(
        BufferedInputFile(pdf.getvalue(), filename=f"{code}.pdf"),
        caption=f"🎓✨ Sertifikatingiz tayyor!\n\n"
                f"🎯 Umumiy natija: {total_score*10:.2f}/1000\n"
                f"📚 Darslar: {lesson_score*10:.2f}/200\n"
                f"📝 Yakuniy sinov: {exam_score*10:.2f}/800\n"
                f"{rank_icon} Reyting: {rank}-o'rin\n"
                f"🔑 Kod: {code}\n\n"
                "ℹ️ Bu A+ PROJECT 2027 ichki loyiha sertifikati; rasmiy Milliy sertifikat emas."
    )


@dp.message(F.text == "📊 Mening natijam")
async def my_result(message: Message):
    if not await require_user(message): return
    async with get_pool().acquire() as c:
        total, lesson, exam_score = await calculate_scores(c, message.from_user.id)
        lesson_done = await c.fetchval("SELECT COUNT(*) FROM lesson_attempts WHERE user_id=$1", message.from_user.id)
        exam = await c.fetchrow("SELECT correct_count,total_count,percentage,is_submitted FROM exam_attempts WHERE user_id=$1", message.from_user.id)
    exam_txt = "⏳ Hali topshirilmagan"
    if exam and exam["is_submitted"]:
        exam_txt = f"{exam['correct_count']}/{exam['total_count']} ({float(exam['percentage']):.1f}%)"
    await message.answer(
        f"📊 Sizning natijalaringiz\n\n"
        f"🧪 Dars testlari: {lesson_done} ta yakunlangan\n"
        f"📚 Darslar hissasi: {lesson*10:.2f}/200\n"
        f"📝 Yakuniy sinov: {exam_txt}\n"
        f"🎯 Yakuniy sinov hissasi: {exam_score*10:.2f}/800\n"
        f"🏆 Umumiy ball: {total*10:.2f}/1000\n"
        f"{progress_bar(total)}"
    )


@dp.message(F.text == "🏆 Reyting")
async def leaderboard(message: Message):
    if not await ensure_member_message(message): return
    async with get_pool().acquire() as c:
        rows = await c.fetch("""
          SELECT u.full_name,
            (
              COALESCE(
                (SELECT SUM(a.percentage) /
                  GREATEST((SELECT COUNT(*) FROM lessons WHERE is_published=TRUE),1)
                 FROM lesson_attempts a
                 JOIN lessons l ON l.id=a.lesson_id AND l.is_published=TRUE
                 WHERE a.user_id=u.id), 0
              ) * $1/10
              + COALESCE(
                (SELECT e.percentage FROM exam_attempts e
                 WHERE e.user_id=u.id AND e.is_submitted=TRUE), 0
              ) * $2/10
            ) score
          FROM users u ORDER BY score DESC,u.joined_at LIMIT 20
        """, config.lesson_weight, config.exam_weight)
    if not rows:
        await message.answer("🤷 Reyting hozircha bo'sh."); return
    lines = ["🏆🔥 A+ PROJECT 2027 TOP-20 🔥🏆\n"]
    for i, r in enumerate(rows, 1):
        icon = MEDALS.get(i, f"{i}.")
        lines.append(f"{icon} {r['full_name']} — ⭐ {float(r['score']):.1f}/1000")
    lines.append("\n💪 Siz ham TOP-20 ga kirishingiz mumkin!")
    await message.answer("\n".join(lines))


@dp.message(F.text == "🎓 Sertifikat")
async def certificate(message: Message):
    if not await require_user(message): return
    async with get_pool().acquire() as c:
        exam = await c.fetchrow("SELECT is_submitted FROM exam_attempts WHERE user_id=$1", message.from_user.id)
    if not exam or not exam["is_submitted"]:
        await message.answer("🔒 Sertifikat yakuniy sinovga qatnashgan ishtirokchilarga beriladi. 📝"); return
    await send_result_and_certificate(message.from_user.id, message)


@dp.message(F.text == "👤 Profil")
async def profile(message: Message):
    user = await get_user(message.from_user.id)
    if not user: await message.answer("🔐 Avval /start orqali ro'yxatdan o'ting."); return
    await message.answer(
        f"👤 {user['full_name']}\n\n📞 Telefon: {user['phone'] or '-'}\n"
        f"🏫 Maktab: {user['school'] or '-'}\n🎒 Sinf: {user['grade'] or '-'}\n"
        f"📍 Hudud: {user['district'] or '-'}"
    )


@dp.message(F.text == "ℹ️ Loyiha haqida")
async def about(message: Message):
    await message.answer(
        f"🎯 {config.project_name}\n\n"
        f"📅 Qabul davomiyligi: {config.project_days} kun\n"
        f"⚖️ Ball taqsimoti: 📚 {config.lesson_weight}% darslar + 📝 {config.exam_weight}% yakuniy sinov\n"
        f"📝 Yakuniy sinov: Kelajak markazida {config.final_question_count} savol, 100 daqiqa\n"
        "🏆 Natijalar 1000 ballik ichki reytingga o'tkaziladi.\n"
        "🎓 A+ GURUHIGA faqat 20 ta eng yuqori natija olganlar qabul qilinadi.\n"
        "Har oy yangi kuchli o'quvchi qabul qilinishi mumkin. Bir o'quvchi ketadi o'rniga bir kuchli o'quvchi olinadi.\n"
        "Ikkita o'quvchi bepul o'qish uchun grant yutishi mumkin 3 oy imkoniyat bor\n\n"
        "🚀 Maqsad — A+ olish!"
    )


# ---------------------------------------------------------------------------
# 👨‍🏫 USTOZ BO'LIMI — o'quvchilar uchun
# ---------------------------------------------------------------------------
@dp.message(F.text == TEACHER_BUTTON)
@dp.message(Command("ustoz"))
async def teacher_menu(message: Message):
    if not await ensure_member_message(message) or not await require_user(message): return
    await message.answer(
        "👨‍🏫 <b>USTOZ BO'LIMI</b>\n\nQuyidagi bo'limlardan birini tanlang 👇",
        reply_markup=teacher_kb(),
        parse_mode="HTML",
    )


@dp.callback_query(F.data.startswith("t:"))
async def teacher_section(call: CallbackQuery):
    if not await ensure_member_callback(call): return
    key = call.data.split(":", 1)[1]
    if key not in TEACHER_SECTIONS:
        await call.answer("❌ Bo'lim topilmadi.", show_alert=True); return
    icon, title = TEACHER_SECTIONS[key]
    async with get_pool().acquire() as c:
        row = await c.fetchrow("SELECT body, media FROM teacher_sections WHERE section=$1", key)
    media = json.loads(row["media"]) if row and row["media"] else []
    if not row or (not row["body"].strip() and not media):
        await call.message.answer(
            f"{icon} {title}\n\n⏳ Bu bo'lim tez orada to'ldiriladi. 🔔",
            reply_markup=teacher_kb()
        )
        await call.answer()
        return
    await call.message.answer(f"{icon} {title}\n\n{row['body']}".strip())
    for mtype, fid in media:
        try:
            if mtype == "video":
                await call.message.answer_video(fid)
            elif mtype == "document":
                await call.message.answer_document(fid)
            elif mtype == "photo":
                await call.message.answer_photo(fid)
        except Exception:
            pass
    await call.message.answer("👇 Boshqa bo'limlar:", reply_markup=teacher_kb())
    await call.answer()


# ---------------------------------------------------------------------------
# ⚙️ USTOZ BO'LIMI — admin uchun (matn va media kiritish)
# ---------------------------------------------------------------------------
@dp.message(Command("teacher_admin"))
async def teacher_admin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Ruxsat yo'q."); return
    await message.answer("✏️ Qaysi bo'limni tahrirlaysiz?", reply_markup=teacher_admin_kb())


@dp.callback_query(F.data.startswith("te:"))
async def teacher_edit_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        await call.answer("⛔ Ruxsat yo'q.", show_alert=True); return
    key = call.data.split(":", 1)[1]
    if key not in TEACHER_SECTIONS:
        await call.answer("❌ Bo'lim topilmadi.", show_alert=True); return
    icon, title = TEACHER_SECTIONS[key]
    await state.set_state(TeacherEdit.body)
    await state.update_data(section=key, media=[])
    await call.message.answer(f"✏️ {icon} {title}\n\n📝 Bo'lim matnini yuboring (eski matn almashtiriladi):")
    await call.answer()


@dp.message(TeacherEdit.body)
async def teacher_edit_body(message: Message, state: FSMContext):
    body = message.text or message.caption or ""
    await state.update_data(body=body)
    await state.set_state(TeacherEdit.media)
    await message.answer(
        "🖼 Rasm, video yoki fayl yuboring (bir nechta bo'lishi mumkin).\n"
        "✅ Tugatgach /done, media bo'lmasa /skip deb yozing."
    )


async def save_teacher_section(message: Message, state: FSMContext):
    data = await state.get_data()
    async with get_pool().acquire() as c:
        await c.execute("""
            INSERT INTO teacher_sections(section, body, media, updated_at)
            VALUES($1,$2,$3,NOW())
            ON CONFLICT(section) DO UPDATE SET body=EXCLUDED.body,
            media=EXCLUDED.media, updated_at=NOW()
        """, data["section"], data.get("body", ""), json.dumps(data.get("media", [])))
    icon, title = TEACHER_SECTIONS[data["section"]]
    await state.clear()
    await message.answer(
        f"✅ {icon} {title} saqlandi! "
        f"({len(data.get('media', []))} ta media)\n"
        "Natijani ko'rish: 👨‍🏫 Ustoz haqida"
    )


@dp.message(TeacherEdit.media)
async def teacher_edit_media(message: Message, state: FSMContext):
    if message.text in ("/skip", "/done"):
        await save_teacher_section(message, state); return
    item = None
    if message.video:
        item = ["video", message.video.file_id]
    elif message.document:
        item = ["document", message.document.file_id]
    elif message.photo:
        item = ["photo", message.photo[-1].file_id]
    else:
        await message.answer("⚠️ Rasm, video yoki fayl yuboring. Tugatish uchun /done yozing."); return
    data = await state.get_data()
    media = data.get("media", [])
    media.append(item)
    await state.update_data(media=media)
    await message.answer(f"📎 Qabul qilindi ({len(media)} ta). Yana yuboring yoki /done yozing.")


@dp.message(F.text == "⚙️ Admin panel")
async def admin_panel(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Ruxsat yo'q."); return
    await message.answer("⚙️ Admin panel", reply_markup=admin_kb())


@dp.callback_query(F.data.startswith("admin:"))
async def admin_callbacks(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        await call.answer("⛔ Ruxsat yo'q.", show_alert=True); return
    action = call.data.split(":")[1]
    if action == "add_lesson":
        await state.set_state(AddLesson.title)
        await call.message.answer("📝 Dars sarlavhasini yuboring:")
    elif action == "lesson_csv":
        await state.set_state(UploadQuestions.lesson_id)
        await call.message.answer("🔢 Test savollari qo'shiladigan dars ID raqamini yuboring:")
    elif action == "exam_csv":
        await state.set_state(UploadExam.csv_file)
        await call.message.answer(
            f"📥 Yakuniy sinov savollarini CSV fayl sifatida yuboring. Kamida {config.final_question_count} savol bo'lishi kerak.\n"
            "📑 Ustunlar: question, A, B, C, D, correct, explanation. CSV UTF-8 formatida, sarlavha qatori bilan."
        )
    elif action == "teacher":
        await call.message.answer("✏️ Qaysi bo'limni tahrirlaysiz?", reply_markup=teacher_admin_kb())
    elif action == "lessons":
        async with get_pool().acquire() as c:
            rows = await c.fetch("SELECT id,day_number,title,is_published FROM lessons ORDER BY day_number")
        if not rows:
            await call.message.answer("📭 Darslar yo'q.")
        else:
            await call.message.answer(
                "\n".join([f"🆔 {r['id']} | 📅 {r['day_number']}-kun | "
                           f"{'🟢' if r['is_published'] else '⚪'} {r['title']}" for r in rows]) +
                "\n\n📢 Darsni e'lon qilish: /publish ID\n🙈 Yashirish: /hide ID\n🗑 O'chirish: /delete_lesson ID"
            )
    elif action == "users":
        async with get_pool().acquire() as c:
            rows = await c.fetch("SELECT full_name,phone,grade,district FROM users ORDER BY joined_at DESC LIMIT 50")
        await call.message.answer(
            "👥 Oxirgi 50 o'quvchi:\n" +
            ("\n".join(f"👤 {r['full_name']} | 🎒 {r['grade']} | 📍 {r['district']} | 📞 {r['phone']}" for r in rows) or "Hozircha yo'q")
        )
    elif action == "stats":
        async with get_pool().acquire() as c:
            users = await c.fetchval("SELECT COUNT(*) FROM users")
            lessons_n = await c.fetchval("SELECT COUNT(*) FROM lessons")
            attempts = await c.fetchval("SELECT COUNT(*) FROM exam_attempts WHERE is_submitted=TRUE")
            qn = await c.fetchval("SELECT COUNT(*) FROM exam_questions")
        await call.message.answer(
            f"📈 Statistika\n\n👥 O'quvchilar: {users}\n📚 Darslar: {lessons_n}\n"
            f"✅ Yakuniy sinov topshirganlar: {attempts}\n🗂 Yakuniy savollar banki: {qn}"
        )
    elif action == "broadcast":
        await call.message.answer("📣 E'lon matnini /broadcast MATN ko'rinishida yuboring.")
    await call.answer()


@dp.message(AddLesson.title)
async def add_lesson_title(message: Message, state: FSMContext):
    if not message.text or not message.text.strip():
        await message.answer("⚠️ Dars sarlavhasini matn ko'rinishida kiriting."); return
    await state.update_data(title=message.text.strip())
    await state.set_state(AddLesson.day)
    await message.answer("📅 Loyiha kunini kiriting (1–15):")


@dp.message(AddLesson.day)
async def add_lesson_day(message: Message, state: FSMContext):
    try:
        day = int(message.text)
    except Exception:
        await message.answer("🔢 Kun raqamini son bilan kiriting."); return
    if not 1 <= day <= config.project_days:
        await message.answer(f"⚠️ Kun 1 dan {config.project_days} gacha bo'lishi kerak."); return
    await state.update_data(day=day)
    await state.set_state(AddLesson.body)
    await message.answer("✍️ Dars matni va muhim savollar izohini yuboring:")


@dp.message(AddLesson.body)
async def add_lesson_body(message: Message, state: FSMContext):
    await state.update_data(body=message.text or message.caption or "")
    await state.set_state(AddLesson.media)
    await message.answer("🎬 Dars videosi yoki PDF hujjatini yuboring. Media bo'lmasa /skip deb yozing.")


@dp.message(AddLesson.media)
async def add_lesson_media(message: Message, state: FSMContext):
    media_type = None
    file_id = None
    if message.text == "/skip":
        pass
    elif message.video:
        media_type, file_id = "video", message.video.file_id
    elif message.document:
        media_type, file_id = "document", message.document.file_id
    elif message.photo:
        media_type, file_id = "photo", message.photo[-1].file_id
    else:
        await message.answer("⚠️ Video, PDF/fayl, rasm yuboring yoki /skip yozing."); return
    data = await state.get_data()
    async with get_pool().acquire() as c:
        lid = await c.fetchval("""
          INSERT INTO lessons(title,body,day_number,media_type,media_file_id)
          VALUES($1,$2,$3,$4,$5) RETURNING id
        """, data["title"], data["body"], data["day"], media_type, file_id)
    await state.clear()
    await message.answer(
        f"✅ Dars yaratildi. 🆔 ID: {lid}\n📢 E'lon qilish: /publish {lid}\n"
        f"🧪 Test yuklash: Admin panel → dars testlarini CSV yuklash."
    )


@dp.message(UploadQuestions.lesson_id)
async def lesson_csv_id(message: Message, state: FSMContext):
    try:
        lid = int(message.text)
    except Exception:
        await message.answer("🔢 Dars ID raqamini son bilan yuboring."); return
    async with get_pool().acquire() as c:
        exists = await c.fetchval("SELECT 1 FROM lessons WHERE id=$1", lid)
    if not exists: await message.answer("❌ Bunday dars topilmadi."); return
    await state.update_data(lesson_id=lid)
    await state.set_state(UploadQuestions.csv_file)
    await message.answer("📥 CSV faylni yuboring. Ustunlar: question,A,B,C,D,correct,explanation")


def parse_csv_bytes(data: bytes):
    text = data.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    required = {"question", "A", "B", "C", "D", "correct"}
    if not required.issubset(set(reader.fieldnames or [])):
        raise ValueError("CSV ustunlari noto'g'ri. Kerakli ustunlar: question,A,B,C,D,correct,explanation")
    result = []
    for row in reader:
        correct = (row.get("correct") or "").strip().upper()
        if correct not in ("A", "B", "C", "D"): continue
        if not all((row.get(k) or "").strip() for k in ("question", "A", "B", "C", "D")): continue
        result.append((
            row["question"].strip(), row["A"].strip(), row["B"].strip(),
            row["C"].strip(), row["D"].strip(), correct,
            (row.get("explanation") or "").strip()
        ))
    return result


@dp.message(UploadQuestions.csv_file, F.document)
async def lesson_csv_upload(message: Message, state: FSMContext):
    file = await bot.get_file(message.document.file_id)
    buf = io.BytesIO()
    await bot.download_file(file.file_path, destination=buf)
    try:
        questions = parse_csv_bytes(buf.getvalue())
    except Exception as e:
        await message.answer(f"❌ CSV xatosi: {e}"); return
    data = await state.get_data()
    lid = data["lesson_id"]
    async with get_pool().acquire() as c:
        async with c.transaction():
            await c.execute("DELETE FROM lesson_questions WHERE lesson_id=$1", lid)
            for q in questions:
                await c.execute("""
                  INSERT INTO lesson_questions(lesson_id,question,option_a,option_b,option_c,option_d,correct,explanation)
                  VALUES($1,$2,$3,$4,$5,$6,$7,$8)
                """, lid, *q)
    await state.clear()
    await message.answer(f"✅ {len(questions)} ta savol {lid}-darsga yuklandi. 🎉")


@dp.message(UploadExam.csv_file, F.document)
async def exam_csv_upload(message: Message, state: FSMContext):
    file = await bot.get_file(message.document.file_id)
    buf = io.BytesIO()
    await bot.download_file(file.file_path, destination=buf)
    try:
        questions = parse_csv_bytes(buf.getvalue())
    except Exception as e:
        await message.answer(f"❌ CSV xatosi: {e}"); return
    if len(questions) < config.final_question_count:
        await message.answer(f"⚠️ Kamida {config.final_question_count} ta yaroqli savol kerak. Hozir: {len(questions)}"); return
    async with get_pool().acquire() as c:
        async with c.transaction():
            await c.execute("DELETE FROM exam_questions")
            for q in questions:
                await c.execute("""
                  INSERT INTO exam_questions(question,option_a,option_b,option_c,option_d,correct,explanation)
                  VALUES($1,$2,$3,$4,$5,$6,$7)
                """, *q)
    await state.clear()
    await message.answer(f"✅ Yakuniy sinov bankiga {len(questions)} ta savol yuklandi. 🎲 Har bir o'quvchiga tasodifiy 40 tasi beriladi.")


@dp.message(Command("publish"))
async def publish_lesson(message: Message):
    if not is_admin(message.from_user.id): return
    try:
        lid = int(message.text.split()[1])
    except Exception:
        await message.answer("ℹ️ Foydalanish: /publish ID"); return
    async with get_pool().acquire() as c:
        result = await c.execute("UPDATE lessons SET is_published=TRUE WHERE id=$1", lid)
    await message.answer("📢✅ Dars e'lon qilindi." if result.endswith("1") else "❌ Dars ID topilmadi.")


@dp.message(Command("hide"))
async def hide_lesson(message: Message):
    if not is_admin(message.from_user.id): return
    try:
        lid = int(message.text.split()[1])
    except Exception:
        await message.answer("ℹ️ Foydalanish: /hide ID"); return
    async with get_pool().acquire() as c:
        await c.execute("UPDATE lessons SET is_published=FALSE WHERE id=$1", lid)
    await message.answer("🙈 Dars yashirildi.")


@dp.message(Command("delete_lesson"))
async def delete_lesson(message: Message):
    if not is_admin(message.from_user.id): return
    try:
        lid = int(message.text.split()[1])
    except Exception:
        await message.answer("ℹ️ Foydalanish: /delete_lesson ID"); return
    async with get_pool().acquire() as c:
        await c.execute("DELETE FROM lessons WHERE id=$1", lid)
    await message.answer("🗑 Dars o'chirildi.")


@dp.message(Command("broadcast"))
async def broadcast(message: Message):
    if not is_admin(message.from_user.id): return
    text = message.text.partition(" ")[2].strip()
    if not text: await message.answer("ℹ️ Foydalanish: /broadcast E'lon matni"); return
    async with get_pool().acquire() as c:
        ids = await c.fetch("SELECT id FROM users WHERE is_active=TRUE")
    sent = 0
    for row in ids:
        try:
            await bot.send_message(row["id"], text)
            sent += 1
        except Exception:
            pass
    await message.answer(f"📣 E'lon yuborildi: {sent}/{len(ids)} ✅")


@dp.message(Command("export_users"))
async def export_users(message: Message):
    if not is_admin(message.from_user.id): return
    async with get_pool().acquire() as c:
        rows = await c.fetch("SELECT id,full_name,phone,school,grade,district,joined_at FROM users ORDER BY joined_at")
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["telegram_id", "full_name", "phone", "school", "grade", "district", "joined_at"])
    for r in rows:
        w.writerow([r["id"], r["full_name"], r["phone"], r["school"], r["grade"], r["district"], r["joined_at"]])
    await message.answer_document(
        BufferedInputFile(out.getvalue().encode("utf-8-sig"), "a_plus_students.csv"),
        caption="📤 O'quvchilar ro'yxati"
    )


@dp.message(Command("admin"))
async def admin_command(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Ruxsat yo'q."); return
    await message.answer("⚙️ Admin panel:", reply_markup=admin_kb())


async def main():
    validate_config()
    await init_db()
    await init_teacher_table()
    try:
        await dp.start_polling(bot)
    finally:
        await close_db()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
