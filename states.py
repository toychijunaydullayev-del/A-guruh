from aiogram.fsm.state import State, StatesGroup

class Registration(StatesGroup):
    full_name = State()
    phone = State()
    school = State()
    grade = State()
    district = State()

class AddLesson(StatesGroup):
    title = State()
    day = State()
    body = State()
    media = State()

class UploadQuestions(StatesGroup):
    lesson_id = State()
    csv_file = State()

class UploadExam(StatesGroup):
    csv_file = State()
