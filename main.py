import asyncio
import os
import sqlite3
from datetime import datetime
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.client.session.aiohttp import AiohttpSession
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
PROXY = os.getenv("PROXY")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

session = AiohttpSession(proxy=PROXY) if PROXY else AiohttpSession()
bot = Bot(token=BOT_TOKEN, session=session)
dp = Dispatcher()

# === База данных ===
def init_db():
    conn = sqlite3.connect("leads.db")
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            contact TEXT,
            message TEXT,
            username TEXT,
            created_at TEXT
        )
    """)
    conn.commit()
    conn.close()

def save_lead(name, contact, message, username):
    conn = sqlite3.connect("leads.db")
    c = conn.cursor()
    c.execute(
        "INSERT INTO leads (name, contact, message, username, created_at) VALUES (?, ?, ?, ?, ?)",
        (name, contact, message, username, datetime.now().strftime("%Y-%m-%d %H:%M"))
    )
    conn.commit()
    conn.close()

def get_leads(limit=10):
    conn = sqlite3.connect("leads.db")
    c = conn.cursor()
    c.execute("SELECT id, name, contact, message, username, created_at FROM leads ORDER BY id DESC LIMIT ?", (limit,))
    rows = c.fetchall()
    conn.close()
    return rows

init_db()

# Клавиатура
main_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="Оставить заявку")],
        [KeyboardButton(text="Связаться с менеджером")],
    ],
    resize_keyboard=True
)

class LeadForm(StatesGroup):
    name = State()
    contact = State()
    message = State()

class ContactForm(StatesGroup):
    text = State()

@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "Привет! Я бот для приёма заявок.\nВыберите действие:",
        reply_markup=main_kb
    )

# === Заявка ===
@dp.message(F.text == "Оставить заявку")
async def start_lead(message: Message, state: FSMContext):
    await state.set_state(LeadForm.name)
    await message.answer("Как вас зовут?", reply_markup=ReplyKeyboardRemove())

@dp.message(LeadForm.name)
async def process_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await state.set_state(LeadForm.contact)
    await message.answer("Оставьте контакт (телефон или Telegram):")

@dp.message(LeadForm.contact)
async def process_contact(message: Message, state: FSMContext):
    await state.update_data(contact=message.text)
    await state.set_state(LeadForm.message)
    await message.answer("Напишите суть заявки:")

@dp.message(LeadForm.message)
async def process_message(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.clear()

    username = f"@{message.from_user.username}" if message.from_user.username else str(message.from_user.id)
    save_lead(data["name"], data["contact"], message.text, username)

    text = (
        f"Новая заявка!\n\n"
        f"Имя: {data['name']}\n"
        f"Контакт: {data['contact']}\n"
        f"Сообщение: {message.text}\n\n"
        f"От: {username}"
    )

    await message.answer("Спасибо! Заявка отправлена.", reply_markup=main_kb)
    if ADMIN_ID:
        await bot.send_message(ADMIN_ID, text)

# === Связаться с менеджером ===
@dp.message(F.text == "Связаться с менеджером")
async def start_contact(message: Message, state: FSMContext):
    await state.set_state(ContactForm.text)
    await message.answer("Напишите ваше сообщение менеджеру:", reply_markup=ReplyKeyboardRemove())

@dp.message(ContactForm.text)
async def process_contact_text(message: Message, state: FSMContext):
    await state.clear()
    username = f"@{message.from_user.username}" if message.from_user.username else str(message.from_user.id)
    text = f"Сообщение менеджеру от {username}:\n\n{message.text}"
    await message.answer("Сообщение отправлено менеджеру.", reply_markup=main_kb)
    if ADMIN_ID:
        await bot.send_message(ADMIN_ID, text)

# === Админ-команда ===
@dp.message(Command("leads"))
async def cmd_leads(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    rows = get_leads(15)
    if not rows:
        await message.answer("Заявок пока нет.")
        return
    text = "Последние заявки:\n\n"
    for row in rows:
        text += (
            f"#{row[0]} | {row[5]}\n"
            f"Имя: {row[1]}\n"
            f"Контакт: {row[2]}\n"
            f"Сообщение: {row[3]}\n"
            f"От: {row[4]}\n"
            f"{'—'*20}\n"
        )
    await message.answer(text)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
