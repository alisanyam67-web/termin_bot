import os
import json
from datetime import datetime, time, timedelta
from dotenv import load_dotenv
from supabase import create_client
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

print ("намагаюсь загрузити бота")
load_dotenv() #Загружаэмо перемінні середовища з .env файлу, якщо він є

print ("шукаю токен...")

# Настройка шляху до файлу для збереження даних
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
supabase = create_client(SUPABASE_URL, SUPABASE_KEY) # Створюємо клієнт для роботи з Supabase

TOKEN = os.environ.get("TG_BOT_TOKEN") # отримуємо токен бота з перемінних середовища

if not TOKEN:
    print("❌ Ти забула токен! Вставь його в .env файл і перезапусти бота.")
    exit(1)
else: 
    print("✅ Токен знайдено, запускаємо бота...")

def get_tasks(chat_id: str):
    """Получает все задачи для группы из Supabase"""
    try:
        response = supabase.table("tasks") \
            .select("*") \
            .eq("chat_id", chat_id) \
            .execute()

        print(f"📥 Полученные задачи: {response.data}")
        return response.data

    except Exception as e:
        print(f"❌ Ошибка получения задач: {e}")
        return []

def add_task(chat_id: str, name: str, article: str, deadline: str):
    """Добавляет новую задачу в Supabase"""
    try:
        data = {
            "chat_id": chat_id,
            "name": name,
            "article": article,
            "deadline": deadline
        }
        print(f"💾 Отправляю в Supabase: {data}")
        
        response = supabase.table("tasks").insert(data).execute()
        
        print(f"✅ Успешно! Ответ: {response.data}")
        return True
        
    except Exception as e:
        # Здесь будет видна настоящая ошибка от Supabase
        print(f"❌ ДЕТАЛЬНАЯ ОШИБКА Supabase: {type(e).__name__}: {e}")
        return False
    
def clean_expired_tasks(chat_id: str):
    """Видалення задач, що прострочені більше ніж на 30 днів, безпосередньо з Supabase"""
    today = datetime.now().date()
    deleted_count = 0
    
    try:
        # Получаем все задачи группы
        tasks = get_tasks(chat_id)
        
        for task in tasks:
            deadline = datetime.strptime(task["deadline"], "%d-%m-%Y").date()
            days_expired = (today - deadline).days
            
            if days_expired >= 30:
                # Удаляем задачу из Supabase
                supabase.table("tasks").delete().eq("id", task["id"]).execute()
                deleted_count += 1
        
        return deleted_count
    except Exception as e:
        print(f"Ошибка при очистке: {e}")
        return 0

def get_keyboard(): # Кнопки для взаємодії з ботом
        return ReplyKeyboardMarkup(
            [["➕ Додати", "📋 Список"], ["🔍 Перевірити терміни"]],
            resize_keyboard=True
        )

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
        # Визначаємо тип чату і відповідно вітаємо користувача
        if update.effective_chat.type == "group" or update.effective_chat.type == "supergroup":
            chat_id = str(update.effective_chat.id)
            await update.message.reply_text(
                f"📅 Привіт, я слідкую за термінами!\n\n"
                f"Оберіть дію:",
                reply_markup=get_keyboard()
            )
        else:
            await update.message.reply_text(
                "👋 Привіт! Я краще працюю в группі\n"
                "Додай мене до групи.",
                reply_markup=get_keyboard(),
                parse_mode="Markdown"
            )

def clean_expired_tasks(chat_id: str):
    today = datetime.now().date()
    deleted_count = 0
    
    try:
        # отримуємо всі задачі групи
        tasks = get_tasks(chat_id)
        
        for task in tasks:
            deadline = datetime.strptime(task["deadline"], "%d-%m-%Y").date()
            days_expired = (today - deadline).days
            
            # Если просрочено больше 30 дней — удаляем
            if days_expired >= 30:
                supabase.table("tasks").delete().eq("id", task["id"]).execute()
                deleted_count += 1
        
        return deleted_count
    except Exception as e:
        print(f"Ошибка при очистке: {e}")
        return 0

async def handle_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE): # Обробка натискань кнопок і введення даних 
        text = update.message.text
        user_name = update.effective_user.first_name
    
        # Перевіряємо, що бот використовується в групі, якщо ні - повідомляємо користувача і не дозволяємо працювати з даними
        if update.effective_chat.type not in ["group", "supergroup"]:
            await update.message.reply_text("❌ Я працюю тільки в групах! Додайте мене до групи, щоб я міг допомагати слідкувати за термінами.")
            return
        
        # ID групи для збереження даних окремо для кожної групи
        chat_id = str(update.effective_chat.id)
    
        # Автоочистка старих задач
        deleted = clean_expired_tasks(chat_id)
        if deleted > 0:
            await update.message.reply_text(f"🧹 Автоочистка: видалено {deleted} задач(и), протермінованих більше ніж на 30 днів")
        # Обновляем список задач после очистки
        tasks = get_tasks(chat_id)

        # Обробка кнопок   
        if text == "➕ Додати":
            context.user_data["step"] = "waiting_name"
            await update.message.reply_text(f"📝 *{user_name}*, введи назву товару:", parse_mode="Markdown")

        elif text == "📋 Список":
            if not tasks:
                await update.message.reply_text("📭 Список задач порожній")
            else:
                msg = "📋 **Сьогодні маємо таке:**\n\n"
                today = datetime.now().date()
                for i, task in enumerate(tasks, 1):
                    deadline = datetime.strptime(task["deadline"], "%d-%m-%Y").date()
                    days_left = (deadline - today).days
                    if days_left < 0:
                        status = "🔴 ПРОТЕРМІНОВАНО"
                    elif days_left == 0:
                        status = "⚠️ СЬОГОДНІ!"
                    elif days_left <= 10:
                        status = f"🟠 ВЖЕ ПІДГОРАЄ ({days_left} дн.)"
                    elif days_left <= 15:
                        status = f"🟡 ЧАС ПЕРЕУЦІНКИ ({days_left} дн.)"
                    else:
                        status = f"⚪️ Лишилось {days_left} дн."
                    msg += f"{i}. **{task['name']}**\n"
                    msg += f"   📦 Артикул: {task['article']}\n"
                    msg += f"   📅 До: {task['deadline']} | {status}\n\n"
                await update.message.reply_text(msg, parse_mode="Markdown")

        elif text == "🔍 Перевірити терміни":
            today = datetime.now().date()
            expired = []
            urgent = []
            soon = []
            for task in tasks:
                deadline = datetime.strptime(task["deadline"], "%d-%m-%Y").date()
                days_left = (deadline - today).days
                if days_left < 0 and days_left >= -30:
                    expired.append((task, days_left))
                elif 1 <= days_left <= 10:
                    urgent.append((task, days_left))
                elif 11 <= days_left <= 15:
                    soon.append((task, days_left))

            if not expired and not urgent and not soon:
                await update.message.reply_text("✅ Всьо добре! Немає задач з критичними термінами.")
                return

            msg = "📅 **Звіт по термінам**\n\n"

            if expired:
                msg += "🔴 **ПРОТЕРМІНОВАНО:**\n"
                for task, days in expired:
                    msg += f"• {task['name']} (арт. {task['article']})\n"
                    msg += f"   ❌ Протерміновано на {abs(days)} дн. (дата до {task['deadline']})\n\n"

            if urgent:
                msg += "🟠 скоро позеленіє!:\n"
                for task, days in urgent:
                    msg += f"• {task['name']} (арт. {task['article']})\n"
                    msg += f"   ⏰ Лишилось {days} дн. (до {task['deadline']})\n\n"

            if soon:
                msg += "🟡 Час ПЕРЕУЦІНКИ:\n"
                for task, days in soon:
                    msg += f"• {task['name']} (арт. {task['article']})\n"
                    msg += f"   🗓️ Лишилось {days} дн. (до {task['deadline']})\n\n"

            await update.message.reply_text(msg, parse_mode="Markdown")
    
    # ПОкрокове додавання задачі
        elif context.user_data.get("step") == "waiting_name": # очікуємо назву товару
            context.user_data["new_task_name"] = text # зберігаємо її в тимчасових даних користувача
            context.user_data["step"] = "waiting_article" # переходимо до наступного кроку - очікуємо артикул
            await update.message.reply_text(f"🔢 *{user_name}*, введи артикул:", parse_mode="Markdown")
    
        elif context.user_data.get("step") == "waiting_article": # очікуємо артикул
            context.user_data["new_task_article"] = text
            context.user_data["step"] = "waiting_date"
            await update.message.reply_text(
                f"📅 *{user_name}*, введи дату в форматі `ДД-ММ-РРРР`",
                parse_mode="Markdown"
            )
        elif context.user_data.get("step") == "waiting_date":
            try:
                datetime.strptime(text.strip(), "%d-%m-%Y")
                article = context.user_data["new_task_article"]
                deadline = text.strip()
        
                # Проверка на дубликаты
                is_duplicate = False
                for task in tasks:
                    if task["article"] == article and task["deadline"] == deadline:
                        is_duplicate = True
                        break
        
                if is_duplicate:
                    await update.message.reply_text("❌ Таке вже є! Введи інший артикул або дату.")
                    del context.user_data["step"]
                    del context.user_data["new_task_name"]
                    del context.user_data["new_task_article"]
                    return

                new_task = {
                    "name": context.user_data["new_task_name"],
                    "article": context.user_data["new_task_article"],
                    "deadline": text.strip()
                }
        
                # Сохраняем в Supabase
                success = add_task(chat_id, new_task["name"], new_task["article"], new_task["deadline"])

                if not success:
                    await update.message.reply_text("❌ Помилка при збереженні в базу даних!")
                    return

                # Обновляем список задач
                tasks = get_tasks(chat_id)
        
                del context.user_data["step"]
                del context.user_data["new_task_name"]
                del context.user_data["new_task_article"]
        
                await update.message.reply_text(
                    f"✅ **Додано!**\n\n"
                    f"📌 {new_task['name']}\n"
                    f"📦 Артикул: {new_task['article']}\n"
                    f"📅 Термін: {new_task['deadline']}",
                    parse_mode="Markdown"
                )
            except ValueError:
                await update.message.reply_text(
                    "❌ **Помилка в даті!**\n\n"
                    "Використовуй формат: `ДД-ММ-РРРР`\n"
                    "Приклад: `31-12-2026`",
                    parse_mode="Markdown"
                )

def main(): # Планувальник. Запускаємо бота
        app = ApplicationBuilder().token(TOKEN).build()
        app.add_handler(CommandHandler("start", start))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_buttons))
        print("✅ Бот запущено!")
        app.run_polling()

if __name__ == "__main__":
        main()