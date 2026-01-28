import os
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import json
import re
import asyncio

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, 
    ReplyKeyboardMarkup, KeyboardButton
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler, filters,
    CallbackQueryHandler, ContextTypes, ConversationHandler,
    CallbackContext
)
from telegram.constants import ParseMode

# ==================== НАСТРОЙКА ЛОГИРОВАНИЯ ====================
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler('moderation_system.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ==================== КОНСТАНТЫ ====================
BOT_TOKEN = "8508544328:AAEc-lYux_hf8pn1e-v0I9MS8Xh7MdWEzW0"
SYSTEM_NAME = "🏛️ Государственная Система Модерации Контента Telegram"
SYSTEM_VERSION = "2.2"
OWNER_ID = 8050595279  # ВАШ ID ВЛАДЕЛЬЦА
OWNER_USERNAME = "@aurieza"

# Состояния диалога
MAIN_MENU, LINK, REASON, DESCRIPTION, CONFIRM = range(5)

# Пути к файлам
DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)

REPORTS_FILE = os.path.join(DATA_DIR, "reports.json")
ADMINS_FILE = os.path.join(DATA_DIR, "admins.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")

# ==================== СИМВОЛЫ И ЭМОДЗИ ====================
EMOJI = {
    "home": "🏠",
    "back": "⬅️",
    "check": "✅",
    "cross": "❌",
    "warning": "⚠️",
    "info": "ℹ️",
    "shield": "🛡️",
    "crown": "👑",
    "document": "📄",
    "clipboard": "📋",
    "gear": "⚙️",
    "clock": "🕐",
    "calendar": "📅",
    "user": "👤",
    "users": "👥",
    "link": "🔗",
    "search": "🔍",
    "stats": "📊",
    "question": "❓",
    "ban": "🚫",
    "critical": "🔴",
    "high": "🟠",
    "medium": "🟡",
    "low": "🟢",
}

# ==================== КАТЕГОРИИ ЖАЛОБ ====================
REASONS = {
    "spam": {"name": "📨 Спам и навязчивая реклама", "severity": "medium", "icon": "📨"},
    "violence": {"name": "⚔️ Насилие и угрозы", "severity": "high", "icon": "⚔️"},
    "pornography": {"name": "🔞 Порнография и контент 18+", "severity": "high", "icon": "🔞"},
    "drugs": {"name": "💊 Пропаганда наркотиков", "severity": "critical", "icon": "💊"},
    "fraud": {"name": "🎭 Мошенничество и обман", "severity": "high", "icon": "🎭"},
    "terrorism": {"name": "🚨 Терроризм и экстремизм", "severity": "critical", "icon": "🚨"},
    "child_abuse": {"name": "👶 Жестокое обращение с детьми", "severity": "critical", "icon": "👶"},
    "illegal_goods": {"name": "🚫 Незаконные товары и услуги", "severity": "high", "icon": "🚫"},
    "copyright": {"name": "©️ Нарушение авторских прав", "severity": "medium", "icon": "©️"},
    "personal_dislike": {"name": "👎 Не соответствует предпочтениям", "severity": "low", "icon": "👎"},
    "remove_request": {"name": "🗑️ Требует удаления", "severity": "low", "icon": "🗑️"},
    "personal_data": {"name": "📱 Распространение персональных данных", "severity": "high", "icon": "📱"},
    "other": {"name": "📋 Иное нарушение", "severity": "medium", "icon": "📋"},
}

# ==================== СИСТЕМА ДАННЫХ ====================
class ModerationSystem:
    def __init__(self):
        self.reports = {}
        self.admins = {}
        self.settings = {
            "system_name": SYSTEM_NAME,
            "owner_id": OWNER_ID,
            "owner_username": OWNER_USERNAME,
            "max_reports_per_user": 5,
            "response_time_hours": 24,
            "anonymous_mode": True,
        }
        self.load_data()
        self.init_owner()
    
    def load_data(self):
        """Загрузка данных из файлов"""
        try:
            # Загрузка жалоб
            if os.path.exists(REPORTS_FILE):
                with open(REPORTS_FILE, 'r', encoding='utf-8') as f:
                    self.reports = json.load(f)
            
            # Загрузка администраторов
            if os.path.exists(ADMINS_FILE):
                with open(ADMINS_FILE, 'r', encoding='utf-8') as f:
                    self.admins = json.load(f)
            
            # Загрузка настроек
            if os.path.exists(SETTINGS_FILE):
                with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                    self.settings.update(json.load(f))
                    
        except Exception as e:
            logger.error(f"Ошибка загрузки данных: {e}")
    
    def save_data(self):
        """Сохранение данных в файлы"""
        try:
            with open(REPORTS_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.reports, f, ensure_ascii=False, indent=2)
            
            with open(ADMINS_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.admins, f, ensure_ascii=False, indent=2)
            
            with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.settings, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            logger.error(f"Ошибка сохранения данных: {e}")
    
    def init_owner(self):
        """Инициализация владельца системы"""
        owner_id_str = str(OWNER_ID)
        if owner_id_str not in self.admins:
            self.admins[owner_id_str] = {
                "user_id": OWNER_ID,
                "username": OWNER_USERNAME,
                "role": "owner",
                "display_name": "Владелец Системы",
                "added_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "permissions": ["all"],
                "is_active": True
            }
            self.save_data()
            logger.info(f"✅ Владелец системы добавлен: ID {OWNER_ID}")
    
    def is_admin(self, user_id: int) -> bool:
        """Проверка, является ли пользователь администратором"""
        return str(user_id) in self.admins and self.admins[str(user_id)].get("is_active", True)
    
    def get_admin_role(self, user_id: int) -> str:
        """Получение роли администратора"""
        admin = self.admins.get(str(user_id), {})
        return admin.get("role", "user")
    
    def get_admin_display_name(self, user_id: int) -> str:
        """Получение отображаемого имени администратора"""
        admin = self.admins.get(str(user_id), {})
        return admin.get("display_name", "Пользователь")
    
    def create_report(self, user_id: int, username: str, link: str, reason_key: str, description: str) -> dict:
        """Создание новой жалобы"""
        report_id = f"REP-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        reason_data = REASONS.get(reason_key, REASONS["other"])
        
        report = {
            "report_id": report_id,
            "user_id": user_id,
            "username": username,
            "channel_link": link,
            "reason": reason_data["name"],
            "reason_key": reason_key,
            "description": description,
            "status": "pending",
            "severity": reason_data["severity"],
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        
        self.reports[report_id] = report
        self.save_data()
        
        # Уведомление администраторов
        self.notify_admins(report)
        
        return report
    
    def notify_admins(self, report: dict):
        """Уведомление администраторов о новой жалобе"""
        logger.info(f"📨 Новая жалоба создана: {report['report_id']}")
        # Здесь будет логика отправки уведомлений администраторам
    
    def get_pending_reports(self) -> list:
        """Получение ожидающих жалоб"""
        return [r for r in self.reports.values() if r["status"] == "pending"]
    
    def update_report_status(self, report_id: str, status: str, admin_id: int, comment: str = None) -> bool:
        """Обновление статуса жалобы"""
        if report_id not in self.reports:
            return False
        
        report = self.reports[report_id]
        report["status"] = status
        report["admin_id"] = admin_id
        report["admin_name"] = self.get_admin_display_name(admin_id)
        report["admin_comment"] = comment
        report["action_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        report["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        self.save_data()
        return True

# Инициализация системы
system = ModerationSystem()

# ==================== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ====================
def format_text(text: str, parse_mode: str = ParseMode.HTML) -> str:
    """Форматирование текста"""
    return text

def create_keyboard(buttons: list, row_width: int = 2) -> InlineKeyboardMarkup:
    """Создание inline-клавиатуры"""
    keyboard = []
    row = []
    
    for i, button in enumerate(buttons):
        row.append(InlineKeyboardButton(
            text=button.get("text", ""),
            callback_data=button.get("callback", "")
        ))
        
        if (i + 1) % row_width == 0:
            keyboard.append(row)
            row = []
    
    if row:
        keyboard.append(row)
    
    return InlineKeyboardMarkup(keyboard)

# ==================== ОСНОВНЫЕ КОМАНДЫ ====================
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    user = update.effective_user
    
    # Приветственное сообщение
    text = f"""
{EMOJI['shield']} <b>{SYSTEM_NAME}</b>
<code>Версия {SYSTEM_VERSION}</code>

🏛️ <b>Официальная система приема и рассмотрения обращений</b>

⚖️ <b>Правовая основа:</b>
• Федеральный закон №149-ФЗ «Об информации»
• Федеральный закон №436-ФЗ «О защите детей»
• КоАП РФ Статья 13.21

📋 <b>Назначение системы:</b>
Прием и обработка информации о контенте, нарушающем законодательство Российской Федерации

🔒 <b>Принципы работы:</b>
• Анонимность обращений
• Коллегиальное рассмотрение
• Соблюдение сроков
• Профессионализм и объективность

📞 <b>Контакты поддержки:</b> {OWNER_USERNAME}
"""
    
    # Кнопки для обычных пользователей
    buttons = [
        {"text": f"{EMOJI['document']} Подать обращение", "callback": "submit_report"},
        {"text": f"{EMOJI['search']} Статус обращения", "callback": "check_status"},
        {"text": f"{EMOJI['question']} Консультация", "callback": "ask_question"},
        {"text": f"{EMOJI['clipboard']} Правила системы", "callback": "show_rules"},
    ]
    
    # Добавляем админ-панель для администраторов
    if system.is_admin(user.id):
        role = system.get_admin_role(user.id)
        role_icon = EMOJI['crown'] if role == "owner" else EMOJI['shield']
        text += f"\n\n{role_icon} <b>Вы авторизованы как:</b> {system.get_admin_display_name(user.id)}"
        buttons.append({"text": f"{EMOJI['shield']} Админ-панель", "callback": "admin_panel"})
    
    keyboard = create_keyboard(buttons)
    
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    else:
        await update.message.reply_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    
    return MAIN_MENU

async def submit_report_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начало подачи жалобы"""
    text = f"""
{EMOJI['document']} <b>ПОДАЧА ОФИЦИАЛЬНОГО ОБРАЩЕНИЯ</b>

📋 <b>Процедура подачи:</b>
1. Укажите ссылку на нарушающий контент
2. Выберите категорию нарушения
3. Подробно опишите ситуацию
4. Подтвердите отправку

🔗 <b>Форматы принимаемых ссылок:</b>
• @username (от 5 символов)
• t.me/username
• https://t.me/username
• t.me/+InviteLink

⚠️ <b>Требования к информации:</b>
• Достоверность и конкретность
• Наличие доказательств
• Корректность формулировок
• Соблюдение сроков давности

👇 <b>Отправьте ссылку на проверяемый ресурс:</b>
"""
    
    keyboard = create_keyboard([
        {"text": f"{EMOJI['back']} Назад", "callback": "main_menu"}
    ])
    
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    else:
        await update.message.reply_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    
    return LINK

async def handle_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ввода ссылки"""
    link = update.message.text.strip()
    
    # Валидация ссылки
    pattern = r'^(?:@[A-Za-z0-9_]{5,}|(?:https?://)?t\.me/(?:[A-Za-z0-9_]{5,}|\+[A-Za-z0-9]+))$'
    
    if not re.match(pattern, link):
        error_text = f"""
{EMOJI['cross']} <b>НЕКОРРЕКТНЫЙ ФОРМАТ ССЫЛКИ</b>

⚠️ <b>Требования к формату:</b>
• Минимум 5 символов для username
• Только латинские буквы, цифры и подчеркивания
• Корректный префикс (@ или t.me/)

📋 <b>Примеры корректных ссылок:</b>
• @telegram
• t.me/telegram
• https://t.me/telegram

👇 <b>Повторите ввод:</b>
"""
        await update.message.reply_text(error_text, parse_mode=ParseMode.HTML)
        return LINK
    
    # Проверка лимита жалоб
    user = update.effective_user
    pending_count = len([r for r in system.reports.values() 
                        if r["user_id"] == user.id and r["status"] == "pending"])
    
    if pending_count >= system.settings["max_reports_per_user"]:
        limit_text = f"""
{EMOJI['warning']} <b>ПРЕВЫШЕН ЛИМИТ АКТИВНЫХ ОБРАЩЕНИЙ</b>

📊 <b>Текущая ситуация:</b>
У вас {pending_count} ожидающих рассмотрения обращений
Максимально допустимо: {system.settings["max_reports_per_user"]}

⏳ <b>Рекомендации:</b>
• Дождитесь обработки текущих обращений
• Среднее время обработки: {system.settings["response_time_hours"]} часов
"""
        await update.message.reply_text(limit_text, parse_mode=ParseMode.HTML)
        return ConversationHandler.END
    
    context.user_data['link'] = link
    
    # Показываем выбор категории
    return await show_reason_selection(update, context)

async def show_reason_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показ выбора категории нарушения"""
    link = context.user_data['link']
    
    text = f"""
{EMOJI['warning']} <b>ВЫБОР КАТЕГОРИИ НАРУШЕНИЯ</b>

🔗 <b>Ресурс:</b> <code>{link}</code>

👇 <b>Выберите наиболее подходящую категорию:</b>
"""
    
    # Группируем категории по серьезности
    buttons = []
    
    # Критические нарушения
    for key, data in REASONS.items():
        if data["severity"] == "critical":
            buttons.append({
                "text": f"{EMOJI['critical']} {data['name']}",
                "callback": f"reason_{key}"
            })
    
    # Серьезные нарушения
    for key, data in REASONS.items():
        if data["severity"] == "high":
            buttons.append({
                "text": f"{EMOJI['high']} {data['name']}",
                "callback": f"reason_{key}"
            })
    
    # Средние нарушения
    for key, data in REASONS.items():
        if data["severity"] == "medium":
            buttons.append({
                "text": f"{EMOJI['medium']} {data['name']}",
                "callback": f"reason_{key}"
            })
    
    # Низкие нарушения
    for key, data in REASONS.items():
        if data["severity"] == "low":
            buttons.append({
                "text": f"{EMOJI['low']} {data['name']}",
                "callback": f"reason_{key}"
            })
    
    # Кнопки навигации
    buttons.append({"text": f"{EMOJI['back']} Назад", "callback": "back_to_link"})
    buttons.append({"text": f"{EMOJI['cross']} Отмена", "callback": "cancel_report"})
    
    keyboard = create_keyboard(buttons, row_width=1)
    
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    else:
        await update.message.reply_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    
    return REASON

async def handle_reason(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора причины"""
    query = update.callback_query
    await query.answer()
    
    if query.data == "back_to_link":
        return await submit_report_start(update, context)
    
    if query.data == "cancel_report":
        await query.edit_message_text(
            f"{EMOJI['cross']} <b>Подача обращения отменена</b>\n\n"
            f"Используйте /start для начала новой процедуры",
            parse_mode=ParseMode.HTML
        )
        return ConversationHandler.END
    
    reason_key = query.data.replace("reason_", "")
    reason_data = REASONS.get(reason_key, REASONS["other"])
    
    context.user_data['reason_key'] = reason_key
    context.user_data['reason_data'] = reason_data
    
    text = f"""
{reason_data['icon']} <b>КАТЕГОРИЯ: {reason_data['name']}</b>

{EMOJI[reason_data['severity']]} <b>Уровень серьезности:</b> {reason_data['severity'].upper()}

📝 <b>Опишите подробно обстоятельства нарушения:</b>

⚠️ <b>Что указать:</b>
1. Конкретное содержание нарушения
2. Дата и время публикации
3. Дополнительные доказательства
4. Ссылки на медиа-файлы (если есть)

📋 <b>Требования:</b>
• Минимум: 20 символов
• Максимум: 2000 символов
• Без оскорблений и ненормативной лексики

👇 <b>Введите описание нарушения:</b>
"""
    
    keyboard = create_keyboard([
        {"text": f"{EMOJI['back']} Назад", "callback": "back_to_reasons"},
        {"text": f"{EMOJI['cross']} Отмена", "callback": "cancel_report"}
    ])
    
    await query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    return DESCRIPTION

async def handle_description(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка описания нарушения"""
    description = update.message.text.strip()
    
    if len(description) < 20:
        await update.message.reply_text(
            f"{EMOJI['cross']} <b>НЕДОСТАТОЧНО ПОДРОБНОЕ ОПИСАНИЕ</b>\n\n"
            f"Текущая длина: {len(description)} символов\n"
            f"Требуется минимум: 20 символов\n\n"
            f"Пожалуйста, опишите нарушение более детально.",
            parse_mode=ParseMode.HTML
        )
        return DESCRIPTION
    
    if len(description) > 2000:
        await update.message.reply_text(
            f"{EMOJI['cross']} <b>ПРЕВЫШЕН ЛИМИТ СИМВОЛОВ</b>\n\n"
            f"Текущая длина: {len(description)} символов\n"
            f"Максимально допустимо: 2000 символов\n\n"
            f"Пожалуйста, сократите описание.",
            parse_mode=ParseMode.HTML
        )
        return DESCRIPTION
    
    context.user_data['description'] = description
    
    # Показываем подтверждение
    return await show_confirmation(update, context)

async def show_confirmation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показ подтверждения отправки"""
    link = context.user_data['link']
    reason_data = context.user_data['reason_data']
    description = context.user_data['description']
    
    text = f"""
{EMOJI['document']} <b>ПОДТВЕРЖДЕНИЕ ОТПРАВКИ</b>

📋 <b>Сводная информация:</b>
🔗 <b>Ресурс:</b> <code>{link}</code>
{reason_data['icon']} <b>Категория:</b> {reason_data['name']}
{EMOJI[reason_data['severity']]} <b>Уровень серьезности:</b> {reason_data['severity'].upper()}
📅 <b>Дата подачи:</b> {datetime.now().strftime('%d.%m.%Y %H:%M')}

📝 <b>Описание нарушения:</b>
{description[:200]}...{' (текст сокращен)' if len(description) > 200 else ''}

⚠️ <b>Юридическое предупреждение:</b>
Нажимая «Подтвердить отправку», вы подтверждаете:
1. Достоверность предоставленной информации
2. Отсутствие заведомо ложных сведений
3. Согласие с правилами системы

🚨 <b>Заведомо ложный донос преследуется по статье 306 УК РФ</b>

👇 <b>Подтвердите отправку обращения:</b>
"""
    
    keyboard = create_keyboard([
        {"text": f"{EMOJI['check']} Подтвердить отправку", "callback": "confirm_send"},
        {"text": f"{EMOJI['back']} Редактировать описание", "callback": "edit_description"},
        {"text": f"{EMOJI['cross']} Отменить", "callback": "cancel_report"}
    ])
    
    await update.message.reply_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    return CONFIRM

async def handle_confirmation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка подтверждения"""
    query = update.callback_query
    await query.answer()
    
    if query.data == "edit_description":
        await query.edit_message_text(
            f"{EMOJI['edit']} <b>Введите исправленное описание нарушения:</b>",
            parse_mode=ParseMode.HTML
        )
        return DESCRIPTION
    
    if query.data == "cancel_report":
        await query.edit_message_text(
            f"{EMOJI['cross']} <b>Обращение отменено</b>\n\n"
            f"Подача обращения прервана.\n"
            f"Для новой процедуры используйте /start",
            parse_mode=ParseMode.HTML
        )
        return ConversationHandler.END
    
    # Создаем жалобу
    user = update.effective_user
    report = system.create_report(
        user_id=user.id,
        username=user.username,
        link=context.user_data['link'],
        reason_key=context.user_data['reason_key'],
        description=context.user_data['description']
    )
    
    # Сообщение об успехе
    text = f"""
{EMOJI['check']} <b>ОБРАЩЕНИЕ УСПЕШНО ЗАРЕГИСТРИРОВАНО</b>

📋 <b>Регистрационные данные:</b>
🔢 <b>Номер обращения:</b> <code>{report['report_id']}</code>
📅 <b>Дата регистрации:</b> {report['created_at']}
{report['reason']}
{EMOJI[report['severity']]} <b>Уровень приоритета:</b> {report['severity'].upper()}

⏳ <b>Процедура рассмотрения:</b>
• Срок рассмотрения: до {system.settings['response_time_hours']} часов
• Коллегиальное рассмотрение
• Анонимность заявителя
• Уведомление о результатах

📞 <b>Дальнейшие действия:</b>
• Отслеживайте статус через команду /status
• По вопросам обращайтесь через команду /question
• Для обжалования используйте команду /appeal

💡 <b>Вы получите уведомление о результатах рассмотрения</b>
"""
    
    await query.edit_message_text(text, parse_mode=ParseMode.HTML)
    
    # Очищаем данные
    context.user_data.clear()
    
    return ConversationHandler.END

# ==================== АДМИН-ПАНЕЛЬ ====================
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Административная панель"""
    user = update.effective_user
    
    if not system.is_admin(user.id):
        text = f"""
{EMOJI['cross']} <b>ДОСТУП ЗАПРЕЩЕН</b>

⚠️ <b>Причина отказа:</b>
Отсутствуют административные права

📞 <b>Для доступа обратитесь к владельцу системы:</b>
{OWNER_USERNAME}
"""
        if update.callback_query:
            await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML)
        else:
            await update.message.reply_text(text, parse_mode=ParseMode.HTML)
        return
    
    # Статистика
    pending_reports = len(system.get_pending_reports())
    total_reports = len(system.reports)
    
    text = f"""
{EMOJI['shield']} <b>АДМИНИСТРАТИВНАЯ ПАНЕЛЬ</b>

👤 <b>Администратор:</b> {system.get_admin_display_name(user.id)}
🎭 <b>Роль:</b> {system.get_admin_role(user.id).upper()}
🔢 <b>ID сессии:</b> {datetime.now().strftime('%H%M%S')}

📊 <b>Системная статистика:</b>
• Обращений в обработке: {pending_reports}
• Всего обращений в системе: {total_reports}
• Администраторов в системе: {len(system.admins)}

🕐 <b>Оперативная информация:</b>
• Текущее время: {datetime.now().strftime('%H:%M')}
• Дата: {datetime.now().strftime('%d.%m.%Y')}
• Время отклика системы: < 1 сек

👇 <b>Выберите действие:</b>
"""
    
    buttons = [
        {"text": f"{EMOJI['search']} Ожидающие обращения", "callback": "admin_pending"},
        {"text": f"{EMOJI['stats']} Статистика", "callback": "admin_stats"},
        {"text": f"{EMOJI['document']} Архив обращений", "callback": "admin_archive"},
        {"text": f"{EMOJI['ban']} Управление блокировками", "callback": "admin_bans"},
    ]
    
    # Для владельца добавляем дополнительные кнопки
    if system.get_admin_role(user.id) == "owner":
        buttons.append({"text": f"{EMOJI['crown']} Управление персоналом", "callback": "admin_manage"})
        buttons.append({"text": f"{EMOJI['gear']} Настройки системы", "callback": "admin_settings"})
    
    buttons.append({"text": f"{EMOJI['home']} Главное меню", "callback": "main_menu"})
    
    keyboard = create_keyboard(buttons)
    
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    else:
        await update.message.reply_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)

async def admin_pending_reports(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Просмотр ожидающих обращений"""
    query = update.callback_query
    await query.answer()
    
    if not system.is_admin(update.effective_user.id):
        await query.answer("Недостаточно прав")
        return
    
    pending_reports = system.get_pending_reports()
    
    if not pending_reports:
        await query.edit_message_text(
            f"{EMOJI['check']} <b>ОЖИДАЮЩИХ ОБРАЩЕНИЙ НЕТ</b>\n\n"
            f"Все обращения обработаны.",
            parse_mode=ParseMode.HTML
        )
        return
    
    # Сохраняем список отчетов для навигации
    context.user_data['admin_reports'] = [r['report_id'] for r in pending_reports]
    context.user_data['admin_current_index'] = 0
    
    # Показываем первый отчет
    await show_admin_report(update, context, pending_reports[0])

async def show_admin_report(update: Update, context: ContextTypes.DEFAULT_TYPE, report: dict):
    """Показ отчета администратору"""
    query = update.callback_query
    
    # Определяем иконку серьезности
    severity_icon = EMOJI.get(report['severity'], '⚪')
    
    text = f"""
{severity_icon} <b>ОБРАЩЕНИЕ № {report['report_id']}</b>

📋 <b>Основная информация:</b>
🔗 <b>Ресурс:</b> <code>{report['channel_link']}</code>
{report['reason']}
{severity_icon} <b>Уровень серьезности:</b> {report['severity'].upper()}
📅 <b>Дата подачи:</b> {report['created_at']}

👤 <b>Информация о заявителе:</b>
🔢 <b>ID пользователя:</b> <code>{report['user_id']}</code>
👤 <b>Username:</b> {report.get('username', 'Не указан')}

📝 <b>Описание нарушения:</b>
{report['description']}

👇 <b>Выберите действие:</b>
"""
    
    # Навигация
    current_idx = context.user_data.get('admin_current_index', 0)
    total_reports = len(context.user_data.get('admin_reports', []))
    
    # Клавиатура действий
    buttons = [
        {"text": f"{EMOJI['check']} Принять", "callback": f"admin_approve_{report['report_id']}"},
        {"text": f"{EMOJI['cross']} Отклонить", "callback": f"admin_reject_{report['report_id']}"},
    ]
    
    if report['severity'] in ["critical", "high"]:
        buttons.append({"text": f"{EMOJI['ban']} Блокировать", "callback": f"admin_ban_{report['user_id']}"})
    
    buttons.append({"text": f"◀️ Предыдущая", "callback": "admin_prev"})
    buttons.append({"text": f"{current_idx + 1}/{total_reports}", "callback": "admin_count"})
    buttons.append({"text": f"Следующая ▶️", "callback": "admin_next"})
    
    buttons.append({"text": f"{EMOJI['shield']} В панель", "callback": "admin_panel"})
    
    keyboard = create_keyboard(buttons, row_width=3)
    
    await query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)

async def handle_admin_action(update: Update, context: ContextTypes.DEFAULT_TYPE, action: str):
    """Обработка действий администратора"""
    query = update.callback_query
    await query.answer()
    
    user = update.effective_user
    if not system.is_admin(user.id):
        await query.answer("Недостаточно прав")
        return
    
    # Извлекаем ID отчета
    if action == "approve":
        report_id = query.data.replace("admin_approve_", "")
        success = system.update_report_status(report_id, "approved", user.id, "Принято администратором")
        message = f"{EMOJI['check']} <b>ОБРАЩЕНИЕ ПРИНЯТО</b>" if success else f"{EMOJI['cross']} <b>ОШИБКА</b>"
    else:
        report_id = query.data.replace("admin_reject_", "")
        success = system.update_report_status(report_id, "rejected", user.id, "Отклонено администратором")
        message = f"{EMOJI['cross']} <b>ОБРАЩЕНИЕ ОТКЛОНЕНО</b>" if success else f"{EMOJI['cross']} <b>ОШИБКА</b>"
    
    if success:
        # Обновляем список отчетов
        if 'admin_reports' in context.user_data:
            context.user_data['admin_reports'] = [
                r for r in context.user_data['admin_reports'] if r != report_id
            ]
        
        # Если остались отчеты, показываем следующий
        if context.user_data.get('admin_reports'):
            next_idx = min(context.user_data.get('admin_current_index', 0), 
                         len(context.user_data['admin_reports']) - 1)
            context.user_data['admin_current_index'] = next_idx
            next_report_id = context.user_data['admin_reports'][next_idx]
            next_report = system.reports.get(next_report_id)
            
            if next_report:
                await show_admin_report(update, context, next_report)
            else:
                await query.edit_message_text(
                    f"{message}\n\n"
                    f"{EMOJI['info']} Переход к следующему обращению...",
                    parse_mode=ParseMode.HTML
                )
        else:
            await query.edit_message_text(
                f"{message}\n\n"
                f"{EMOJI['check']} Все обращения обработаны",
                parse_mode=ParseMode.HTML
            )
    else:
        await query.edit_message_text(
            f"{message}\n\n"
            f"{EMOJI['cross']} Обращение не найдено",
            parse_mode=ParseMode.HTML
        )

# ==================== ОБРАБОТЧИКИ CALLBACK ====================
async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик callback запросов"""
    query = update.callback_query
    data = query.data
    
    try:
        # Главное меню
        if data == "main_menu":
            await start_command(update, context)
        
        # Подача жалобы
        elif data == "submit_report":
            await submit_report_start(update, context)
        
        # Админ-панель
        elif data == "admin_panel":
            await admin_panel(update, context)
        
        # Ожидающие жалобы
        elif data == "admin_pending":
            await admin_pending_reports(update, context)
        
        # Навигация по отчетам
        elif data == "admin_next":
            await handle_admin_navigation(update, context, "next")
        elif data == "admin_prev":
            await handle_admin_navigation(update, context, "prev")
        
        # Принять/отклонить жалобу
        elif data.startswith("admin_approve_"):
            await handle_admin_action(update, context, "approve")
        elif data.startswith("admin_reject_"):
            await handle_admin_action(update, context, "reject")
        
        # Правила системы
        elif data == "show_rules":
            await show_rules(update, context)
        
        # Отмена
        elif data in ["cancel_report", "back"]:
            await query.edit_message_text(
                f"{EMOJI['info']} <b>Действие отменено</b>\n\n"
                f"Используйте /start для продолжения",
                parse_mode=ParseMode.HTML
            )
        
        else:
            await query.answer(f"Команда: {data}")
            
    except Exception as e:
        logger.error(f"Ошибка обработки callback: {e}")
        await query.answer("Ошибка обработки команды")

async def handle_admin_navigation(update: Update, context: ContextTypes.DEFAULT_TYPE, direction: str):
    """Навигация по отчетам"""
    query = update.callback_query
    await query.answer()
    
    if 'admin_current_index' not in context.user_data:
        return
    
    current_idx = context.user_data['admin_current_index']
    report_ids = context.user_data['admin_reports']
    
    if direction == "next":
        if current_idx < len(report_ids) - 1:
            context.user_data['admin_current_index'] = current_idx + 1
        else:
            context.user_data['admin_current_index'] = 0
    elif direction == "prev":
        if current_idx > 0:
            context.user_data['admin_current_index'] = current_idx - 1
        else:
            context.user_data['admin_current_index'] = len(report_ids) - 1
    
    new_idx = context.user_data['admin_current_index']
    report_id = report_ids[new_idx]
    report = system.reports.get(report_id)
    
    if report:
        await show_admin_report(update, context, report)

async def show_rules(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать правила системы"""
    text = f"""
{EMOJI['clipboard']} <b>ПРАВИЛА СИСТЕМЫ</b>

📋 <b>1. Общие положения:</b>
Система предназначена для приема и обработки информации о контенте, 
нарушающем законодательство Российской Федерации.

⚖️ <b>2. Требования к обращениям:</b>
• Достоверность предоставляемой информации
• Конкретность и обоснованность жалоб
• Наличие доказательной базы
• Соблюдение сроков давности

⏳ <b>3. Процедура рассмотрения:</b>
• Срок рассмотрения: до 72 часов
• Коллегиальное принятие решений
• Анонимность участников процесса
• Обжалование решений в установленном порядке

🚨 <b>4. Ответственность:</b>
• За достоверность предоставленной информации отвечает заявитель
• Заведомо ложный донос преследуется по закону
• Нарушение правил влечет ограничение доступа к системе

🔒 <b>5. Конфиденциальность:</b>
• Все данные обрабатываются анонимно
• Информация не передается третьим лицам
• Архив хранится в соответствии с законодательством

✅ <b>Используя систему, вы подтверждаете согласие с правилами</b>
"""
    
    keyboard = create_keyboard([
        {"text": f"{EMOJI['check']} Принять правила", "callback": "accept_rules"},
        {"text": f"{EMOJI['home']} Главное меню", "callback": "main_menu"}
    ])
    
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    else:
        await update.message.reply_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена текущего действия"""
    await update.message.reply_text(
        f"{EMOJI['cross']} <b>Действие отменено</b>\n\n"
        f"Используйте /start для начала работы",
        parse_mode=ParseMode.HTML
    )
    return ConversationHandler.END

# ==================== ГЛАВНАЯ ФУНКЦИЯ ====================
def main():
    """Основная функция запуска бота"""
    try:
        # Создаем Application
        application = Application.builder().token(BOT_TOKEN).build()
        
        # Добавляем обработчики команд
        application.add_handler(CommandHandler("start", start_command))
        application.add_handler(CommandHandler("admin", admin_panel))
        application.add_handler(CommandHandler("rules", show_rules))
        application.add_handler(CommandHandler("help", 
            lambda update, context: update.message.reply_text(
                f"{EMOJI['info']} <b>СПРАВКА ПО СИСТЕМЕ</b>\n\n"
                f"📋 <b>Основные команды:</b>\n"
                f"/start - Главное меню\n"
                f"/admin - Административная панель\n"
                f"/rules - Правила системы\n"
                f"/help - Эта справка\n\n"
                f"📞 <b>Поддержка:</b>\n"
                f"Владелец системы: {OWNER_USERNAME}\n"
                f"Время работы: круглосуточно\n"
                f"Время ответа: до 24 часов",
                parse_mode=ParseMode.HTML
            )
        ))
        
        # ConversationHandler для подачи жалоб
        conv_handler = ConversationHandler(
            entry_points=[CallbackQueryHandler(submit_report_start, pattern='^submit_report$')],
            states={
                LINK: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link)],
                REASON: [CallbackQueryHandler(handle_reason, pattern='^(reason_|back_to_link|cancel_report)')],
                DESCRIPTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_description)],
                CONFIRM: [CallbackQueryHandler(handle_confirmation, pattern='^(confirm_send|edit_description|cancel_report)')]
            },
            fallbacks=[CommandHandler("cancel", cancel)]
        )
        
        application.add_handler(conv_handler)
        
        # Обработчик callback запросов
        application.add_handler(CallbackQueryHandler(handle_callback))
        
        # Обработчик ошибок
        async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
            logger.error(f"Ошибка: {context.error}", exc_info=context.error)
            if update and update.effective_chat:
                await update.effective_message.reply_text(
                    f"{EMOJI['cross']} <b>Произошла системная ошибка</b>\n\n"
                    f"{EMOJI['info']} Пожалуйста, попробуйте позже",
                    parse_mode=ParseMode.HTML
                )
        
        application.add_error_handler(error_handler)
        
        # Запуск бота
        print(f"""
{'═' * 60}
🏛️  ГОСУДАРСТВЕННАЯ СИСТЕМА МОДЕРАЦИИ КОНТЕНТА
{'═' * 60}

✅ Система успешно запущена
🔗 Токен бота: {BOT_TOKEN[:10]}...
👑 Владелец системы: ID {OWNER_ID} ({OWNER_USERNAME})
📊 Версия системы: {SYSTEM_VERSION}

📈 Статистика системы:
• Всего обращений: {len(system.reports)}
• Администраторов: {len(system.admins)}
• Ожидающих рассмотрения: {len(system.get_pending_reports())}

🎯 Доступные команды:
• /start - Главное меню
• /admin - Админ-панель
• /rules - Правила системы
• /help - Справка

{'═' * 60}
        """)
        
        # Запуск бота
        application.run_polling(allowed_updates=Update.ALL_TYPES)
        
    except Exception as e:
        logger.error(f"Критическая ошибка при запуске бота: {e}")
        print(f"❌ Ошибка запуска бота: {e}")

if __name__ == '__main__':
    # Установите зависимости: pip install python-telegram-bot==20.3
    main()