from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
)


def main_menu(is_admin=False):
    rows = [
        [KeyboardButton(text="📚 Darslar"), KeyboardButton(text="🧪 Testlar")],
        [KeyboardButton(text="📊 Mening natijam"), KeyboardButton(text="🏆 Reyting")],
        [KeyboardButton(text="📝 Yakuniy sinov"), KeyboardButton(text="🎓 Sertifikat")],
        [KeyboardButton(text="👤 Profil"), KeyboardButton(text="ℹ️ Loyiha haqida")],
        [KeyboardButton(text="👨‍🏫 Ustoz haqida")],
    ]
    if is_admin:
        rows.append([KeyboardButton(text="⚙️ Admin panel")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def subscribe_kb(url):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Kanalga obuna bo'lish", url=url)],
        [InlineKeyboardButton(text="✅ Obunani tekshirish", callback_data="check_sub")]
    ])


def lesson_kb(lessons):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"📘 {x['day_number']}-kun: {x['title']}", callback_data=f"lesson:{x['id']}")]
        for x in lessons
    ])


def question_kb(prefix, qid, options):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"A) {options['A']}", callback_data=f"{prefix}:{qid}:A")],
        [InlineKeyboardButton(text=f"B) {options['B']}", callback_data=f"{prefix}:{qid}:B")],
        [InlineKeyboardButton(text=f"C) {options['C']}", callback_data=f"{prefix}:{qid}:C")],
        [InlineKeyboardButton(text=f"D) {options['D']}", callback_data=f"{prefix}:{qid}:D")],
    ])


def admin_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Dars qo'shish", callback_data="admin:add_lesson")],
        [InlineKeyboardButton(text="📥 Dars testlarini CSV yuklash", callback_data="admin:lesson_csv")],
        [InlineKeyboardButton(text="📥 Yakuniy sinov savollarini yuklash", callback_data="admin:exam_csv")],
        [InlineKeyboardButton(text="👨‍🏫 Ustoz bo'limi", callback_data="admin:teacher")],
        [InlineKeyboardButton(text="📚 Darslarni boshqarish", callback_data="admin:lessons")],
        [InlineKeyboardButton(text="👥 O'quvchilar", callback_data="admin:users")],
        [InlineKeyboardButton(text="📈 Statistika", callback_data="admin:stats")],
        [InlineKeyboardButton(text="📣 E'lon yuborish", callback_data="admin:broadcast")],
    ])
