import asyncio
import json
import logging
import os
from datetime import datetime
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandStart
from aiogram.types import Message
from dotenv import load_dotenv


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)


load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise RuntimeError("Не найден BOT_TOKEN в переменных окружения. Задайте его в системе или в .env файле.")


bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Файл для хранения данных
DATA_FILE = Path("bot_data.json")


def load_data():
    """Загружает данные из JSON файла."""
    if DATA_FILE.exists():
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Ошибка при загрузке данных: {e}")
            return {"users": {}, "today_list": [], "last_date": None, "admin_id": None}
    return {"users": {}, "today_list": [], "last_date": None, "admin_id": None}


def save_data(data):
    """Сохраняет данные в JSON файл."""
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Ошибка при сохранении данных: {e}")


def get_today_date():
    """Возвращает строку с сегодняшней датой в формате YYYY-MM-DD."""
    return datetime.now().strftime("%Y-%m-%d")


def reset_daily_list_if_needed(data):
    """Сбрасывает список за день, если наступил новый день."""
    today = get_today_date()
    if data.get("last_date") != today:
        data["today_list"] = []
        data["last_date"] = today
        save_data(data)
    return data


@dp.message(CommandStart())
async def cmd_start(message: Message):
    """
    /start в личке с ботом: приветствие и инструкция.
    """
    if message.chat.type == ChatType.PRIVATE:
        data = load_data()
        # Первый пользователь становится старостой
        if data.get("admin_id") is None:
            data["admin_id"] = message.from_user.id
            save_data(data)
            await message.answer(
                "📋 Команды для управления:\n"
                "• /register (ответ на сообщение) фамилия — зарегистрировать пользователя\n"
                "• /register_userid user_id фамилия — зарегистрировать по ID\n"
                "• /list — показать список фамилий за сегодня\n"
                "• /clear — очистить список за сегодня\n\n"
                "📝 Инструкция:\n"
                "1) Добавь меня в групповой чат.\n"
                "2) В BotFather отключи конфиденциальность: /setprivacy → Disable\n"
                "3) В группе ответь на сообщение одногруппника и напиши:\n"
                "   /register Иванов\n"
                "4) Когда кто-то отправит '+' в группе, ты получишь уведомление с фамилией.\n"
                "5) Используй /list чтобы получить готовый список для куратора.\n\n"
                "⚠️ Важно: один человек может отправить только один '+' в день."
            )
        else:
            # Доступ к боту только у старосты
            if message.from_user.id == data.get("admin_id"):
                await message.answer(
                    "Бот уже настроен. Используй команды:\n"
                    "• /register (ответ на сообщение) фамилия\n"
                    "• /register_userid user_id фамилия\n"
                    "• /list — список фамилий за сегодня\n"
                    "• /clear — очистить список за сегодня"
                )
            else:
                await message.answer(
                    "Этот бот предназначен только для старосты группы.\n"
                    "Обратись к старосте, если тебе нужно что-то изменить."
                )
    else:
        await message.answer("Бот запущен. Сообщения с плюсом (+) будут обрабатываться.")


@dp.message(Command("register"))
async def cmd_register(message: Message):
    """
    Регистрация пользователя с фамилией.
    /register (ответ на сообщение пользователя) фамилия
    """
    data = load_data()
    admin_id = data.get("admin_id")
    
    # Проверяем, что команда от старосты
    if message.from_user.id != admin_id:
        await message.answer("❌ Только староста может регистрировать пользователей.")
        return
    
    # Парсим команду
    parts = message.text.split(maxsplit=1)
    
    # Вариант: ответ на сообщение
    if message.reply_to_message and message.reply_to_message.from_user:
        target_user_id = message.reply_to_message.from_user.id
        if len(parts) >= 2:
            surname = parts[1].strip()
        else:
            await message.answer("❌ Укажи фамилию: /register (ответ на сообщение) фамилия")
            return
        
        data["users"][str(target_user_id)] = surname
        save_data(data)
        
        user_info = message.reply_to_message.from_user
        user_name = user_info.full_name
        
        await message.answer(
            f"✅ Пользователь зарегистрирован!\n"
            f"Имя: {user_name}\n"
            f"ID: {target_user_id}\n"
            f"Фамилия: {surname}"
        )
    else:
        await message.answer(
            "❌ Использование:\n"
            "Ответь на сообщение пользователя и напиши:\n"
            "/register фамилия\n\n"
            "Или используй:\n"
            "/register_userid user_id фамилия"
        )


@dp.message(Command("register_userid"))
async def cmd_register_userid(message: Message):
    """
    Регистрация по user_id напрямую.
    /register_userid user_id фамилия
    """
    data = load_data()
    admin_id = data.get("admin_id")
    
    if message.from_user.id != admin_id:
        await message.answer("❌ Только староста может регистрировать пользователей.")
        return
    
    parts = message.text.split(maxsplit=2)
    if len(parts) < 3:
        await message.answer("❌ Использование: /register_userid user_id фамилия")
        return
    
    try:
        target_user_id = int(parts[1])
        surname = parts[2].strip()
        
        data["users"][str(target_user_id)] = surname
        save_data(data)
        
        await message.answer(
            f"✅ Пользователь зарегистрирован!\n"
            f"ID: {target_user_id}\n"
            f"Фамилия: {surname}"
        )
    except ValueError:
        await message.answer("❌ Неверный формат user_id. Должно быть число.")


@dp.message(Command("list"))
async def cmd_list(message: Message):
    """
    Показать список фамилий за сегодня, отсортированный по алфавиту.
    """
    data = load_data()
    data = reset_daily_list_if_needed(data)
    
    admin_id = data.get("admin_id")
    if message.from_user.id != admin_id:
        await message.answer("❌ Только староста может просматривать список.")
        return
    
    today_list = data.get("today_list", [])
    
    if not today_list:
        await message.answer("Список пуст")
    else:
        # Сортируем фамилии по алфавиту (от А до Я)
        sorted_list = sorted(today_list, key=lambda x: x.lower())
        
        # Формируем список с порядковыми номерами
        numbered_list = []
        for i, surname in enumerate(sorted_list, 1):
            numbered_list.append(f"{i}. {surname}")
        
        # Отправляем список с номерами
        result_text = "\n".join(numbered_list)
        await message.answer(result_text)


@dp.message(Command("clear"))
async def cmd_clear(message: Message):
    """
    Очистить список за сегодня.
    """
    data = load_data()
    admin_id = data.get("admin_id")
    
    if message.from_user.id != admin_id:
        await message.answer("❌ Только староста может очищать список.")
        return
    
    data["today_list"] = []
    data["last_date"] = get_today_date()
    save_data(data)
    
    await message.answer("✅ Список за сегодня очищен.")


@dp.message(
    F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}),
    F.text.regexp(r"^\s*\+\s*$"),
)
async def handle_plus_message(message: Message):
    """
    Обработчик сообщений с '+' в группе.
    Проверяет, зарегистрирован ли пользователь, не отправлял ли он уже '+' сегодня,
    и отправляет уведомление старосте с фамилией.
    """
    user = message.from_user
    if not user:
        return
    
    data = load_data()
    data = reset_daily_list_if_needed(data)
    
    admin_id = data.get("admin_id")
    if not admin_id:
        logger.warning("Староста не установлен")
        return
    
    user_id_str = str(user.id)
    users_db = data.get("users", {})
    
    # Проверяем, зарегистрирован ли пользователь
    if user_id_str not in users_db:
        try:
            await message.reply(
                "❌ Вы не зарегистрированы. Обратитесь к старосте для регистрации."
            )
        except Exception:
            pass
        return
    
    surname = users_db[user_id_str]
    today_list = data.get("today_list", [])
    
    # Проверяем, не отправлял ли уже '+' сегодня
    if surname in today_list:
        # Игнорируем повторные плюсы от того же человека
        logger.info(f"Повторный '+' от {surname} (ID: {user_id_str}) - игнорируем")
        return
    
    # Добавляем в список
    today_list.append(surname)
    data["today_list"] = today_list
    save_data(data)
    
    # Отправляем уведомление старосте
    try:
        notification = (
            f"➕ Новый плюс в группе \"{message.chat.title}\"\n\n"
            f"Фамилия: {surname}\n"
            f"Имя: {user.full_name}\n"
            f"Время: {datetime.now().strftime('%H:%M:%S')}"
        )
        await bot.send_message(chat_id=admin_id, text=notification)
        logger.info(f"Уведомление отправлено старосте о плюсе от {surname}")
    except Exception as e:
        logger.exception(f"Ошибка при отправке уведомления старосте: {e}")


async def main():
    logger.info("Запускаем бота...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Бот остановлен.")


