# A+ PROJECT 2027 — Telegram bot

Python 3.13 + aiogram 3 + PostgreSQL. Render.com Background Worker uchun tayyorlangan.

## Imkoniyatlar

- Telegram kanaliga majburiy obuna tekshiruvi (`@Ishtixonkimyo`).
- O'quvchi ro'yxatdan o'tishi: ism-familiya, telefon, maktab, sinf, hudud.
- Darslar: matn, video, PDF/fayl yoki rasm.
- Har bir dars uchun CSV orqali test savollari va izohlar.
- Dars testining birinchi urinishigina ballga qo'shiladi.
- Yakuniy sinov: 40 savol, har bir o'quvchiga savollar bankidan tasodifiy tanlanadi, bir urinish.
- Avtomatik 1000 ballik reyting: darslar 200 ballgacha (20%), yakuniy sinov 800 ballgacha (80%).
- Yakuniy sinovdan so'ng PDF ichki loyiha sertifikati.
- Admin panel: dars qo'shish, test yuklash, darsni e'lon qilish/yashirish/o'chirish, o'quvchilar, statistika, e'lon va CSV eksport.

## Muhim izohlar

1. Sertifikat — A+ PROJECT 2027 loyihasining ichki sertifikati. U rasmiy Milliy sertifikat o'rnini bosmaydi.
2. Yakuniy sinovga kirish uchun savollar bankida kamida 40 ta yaroqli savol bo'lishi shart.
3. Darslar balli: barcha e'lon qilingan dars testlari foizlarining o'rtachasi olinadi. Har bir darsning birinchi topshirilgan natijasi hisoblanadi. Topshirilmagan dars 0 hisoblanadi.
4. Yakuniy sinovda foydalanuvchiga 40 ta savol tasodifiy tanlanadi. Bir urinish DB darajasida cheklanadi.
5. Telegram kanalida botni administrator qiling. Aks holda `getChatMember` obuna tekshiruvi ishlamasligi mumkin.
6. Admin panel xavfsizligi `ADMIN_IDS` dagi Telegram raqamli ID orqali tekshiriladi. Hech qachon bot tokenini GitHub'ga joylamang.

## 1. Bot yaratish

- Telegram'da `@BotFather` orqali bot yarating.
- Tokenni oling.
- `@Ishtixonkimyo` kanaliga botni administrator qilib qo'shing.

## 2. GitHub'ga joylash

1. Ushbu ZIP arxivni oching.
2. Fayllarni yangi GitHub repository'ga yuklang.
3. `.env.example` ni `.env` deb nusxalang (lokal test uchun).
4. `.env` ichiga `BOT_TOKEN`, `DATABASE_URL`, `ADMIN_IDS` ni kiriting.
5. Lokal ishga tushirish:

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## 3. Render.com

1. Render'da yangi Blueprint yoki Background Worker yarating.
2. GitHub repository'ni ulang.
3. `render.yaml` dagi PostgreSQL bazasi va Worker sozlamalarini tekshiring.
4. Environment Variables bo'limida `BOT_TOKEN` va `ADMIN_IDS` qiymatlarini kiriting.
5. Deploy qiling. Worker `python main.py` buyrug'i bilan ishlaydi.

Agar Render'da mavjud PostgreSQL bazangiz bo'lsa, `DATABASE_URL` ni o'sha bazaning Internal Database URL qiymatiga o'rnating.

## 4. Admin paneldan foydalanish

Admin ID `.env` dagi `ADMIN_IDS` ga kiritiladi. Bir nechta admin bo'lsa, vergul bilan ajrating:

```env
ADMIN_IDS=111111111,222222222
```

Botda `/admin` yoki `⚙️ Admin panel` tugmasini bosing.

### Dars qo'shish
- `Dars qo'shish` → sarlavha → kun (1–15) → dars matni/muhim savollar → video/PDF/rasm yoki `/skip`.
- Yangi dars avval yashirin holatda yaratiladi.
- Bot qaytargan ID bo'yicha `/publish ID` buyrug'i bilan e'lon qiling.

### Dars testlarini yuklash
Admin panel → `Dars testlarini CSV yuklash` → dars ID → CSV fayl.

### Yakuniy sinov savollarini yuklash
Admin panel → `Yakuniy sinov savollarini yuklash` → CSV fayl. Faylda kamida 40 ta yaroqli savol bo'lishi kerak. Avvalgi savollar banki yangisiga almashtiriladi.

### CSV formati

UTF-8 CSV, birinchi qator sarlavha:

```csv
question,A,B,C,D,correct,explanation
Suvning formulasi?,H2O,CO2,NaCl,O2,A,Suv molekulasi ikki vodorod va bir kislorod atomidan tuzilgan.
```

`correct` ustunida faqat A, B, C yoki D bo'lishi kerak. Matn ichida vergul ishlatilsa, CSV dasturi uni qo'shtirnoqqa olishi kerak.

### Boshqa admin buyruqlari

- `/publish ID` — darsni e'lon qilish.
- `/hide ID` — darsni yashirish.
- `/delete_lesson ID` — darsni o'chirish.
- `/broadcast MATN` — barcha ro'yxatdan o'tgan o'quvchilarga xabar.
- `/export_users` — o'quvchilar CSV ro'yxati.

## 5. Ball hisoblash

Umumiy natija 1000 ball:

- Darslar: 200 ballgacha. Barcha e'lon qilingan dars testlarining o'rtacha foizi × 2.
- Yakuniy sinov: 800 ballgacha. 40 savoldagi to'g'ri javob foizi × 8.
- Yakuniy ball = darslar balli + yakuniy sinov balli.

Misol: darslar bo'yicha 85% = 170/200; yakuniy sinov 75% = 600/800; jami 770/1000.

## 6. Eslatma / ishlab chiqarish muhiti

Ushbu kod ishga tushadigan MVP hisoblanadi. Ishga tushirishdan oldin test savollari, dars materiallari, sertifikat matni va admin ID'larini o'zingizning rasmiy ma'lumotlaringiz bilan to'ldiring. Botni ommaviy ishga tushirishdan oldin test Telegram guruhida ro'yxatdan o'tish, kanal obunasi, dars testlari, yakuniy sinov, qayta ishga tushgandan keyingi holatlar va sertifikatni sinab ko'ring.
