#!/usr/bin/env python3
"""
Telegram бот для добавления данных в Google Таблицу
Версия с меню команд, статистикой и графиком
"""
import os
import sys
import json
from datetime import datetime, timedelta
import gspread
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

# Конфигурация
CREDENTIALS_FILE = '../shugar-diogram-066cfa1974f2.json'
SPREADSHEET_NAME = 'Дневник сахаров, инсулина и питания'
WORKSHEET_NAME = 'Дневник сахара'
STATS_FILE = '../statistika.json'
GRAPH_FILE = '../bot/graf.png'

# Токен бота
BOT_TOKEN = '8415060454:AAG4OONQxQrALuplU3RS19m0TV7oYhIu7KY'

# Смещение времени (сервер на 3 часа меньше MSK)
TIMEZONE_OFFSET = 3

# Глобальные переменные
gc = None
worksheet = None
user_states = {}  # {user_id: {'selected': set(), 'mode': 'menu'}}

# ФИКСИРОВАННЫЙ порядок полей (как они должны вводиться)
FIELD_ORDER = ['sugar_accu', 'sugar_hosp', 'insulin', 'food_xe', 'food_what', 'notes']

# Текстовые поля (для них кавычки опциональны если выбрано одно)
TEXT_FIELDS = {'food_what', 'notes'}


def init_google_sheets():
    """Инициализация Google Sheets"""
    global gc, worksheet

    try:
        gc = gspread.service_account(filename=CREDENTIALS_FILE)
        spreadsheet = gc.open(SPREADSHEET_NAME)
        worksheet = spreadsheet.worksheet(WORKSHEET_NAME)
        print("✓ Google Sheets подключен")
        return True
    except Exception as e:
        print(f"✗ Ошибка подключения к Google Sheets: {e}")
        return False


def load_stats():
    """Загружает статистику из JSON файла"""
    try:
        with open(STATS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return None
    except json.JSONDecodeError:
        return None


def get_user_state(user_id):
    """Получить состояние пользователя"""
    if user_id not in user_states:
        user_states[user_id] = {'selected': set(), 'mode': 'menu'}
    return user_states[user_id]


def get_main_menu_keyboard():
    """Создает клавиатуру главного меню"""
    keyboard = [
        [InlineKeyboardButton("📊 Последние измерения", callback_data="menu_last")],
        [InlineKeyboardButton("➕ Добавить измерение", callback_data="menu_add")],
        [InlineKeyboardButton("📈 Посмотреть график", callback_data="menu_graph")],
        [InlineKeyboardButton("📉 Статистика", callback_data="menu_stats")]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_keyboard(selected_fields):
    """Создает клавиатуру с чекбоксами (2 в ряд) с кнопкой Главное меню"""
    fields = [
        ('Сахар AccuCheck', 'sugar_accu'),
        ('Сахар Больничный', 'sugar_hosp'),
        ('Уколото, ед.', 'insulin'),
        ('Съедено, ХЕ', 'food_xe'),
        ('Что съедено', 'food_what'),
        ('Примечания', 'notes')
    ]

    keyboard = []

    # Добавляем кнопку "Главное меню" в начало
    keyboard.append([InlineKeyboardButton("🏠 Главное меню", callback_data="back_to_menu")])

    # Добавляем чекбоксы
    for i in range(0, len(fields), 2):
        row = []
        for j in range(2):
            if i + j < len(fields):
                name, callback = fields[i + j]
                checked = '✅' if callback in selected_fields else '☐'
                button_text = f"{checked} {name}"
                row.append(InlineKeyboardButton(button_text, callback_data=callback))
        keyboard.append(row)

    return InlineKeyboardMarkup(keyboard)


def get_stats_keyboard():
    """Создает клавиатуру для статистики"""
    keyboard = [
        [InlineKeyboardButton("🏠 Главное меню", callback_data="back_to_menu")],
        [InlineKeyboardButton("📈 Вся статистика", callback_data="full_stats")]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_back_button():
    """Создает клавиатуру только с кнопкой назад"""
    keyboard = [
        [InlineKeyboardButton("🏠 Главное меню", callback_data="back_to_menu")]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_instruction_text(selected_fields):
    """Формирует инструкцию для ввода данных"""
    if not selected_fields:
        return """🍬 **Бот мониторинга сахара**

**🔗 Порядок ввода (всегда):**
Сахар AccuCheck → Сахар Больничный → Уколото → ХЕ → Что съедено → Примечания

Выберите поля и отправьте значения **через пробел**:"""

    field_names = {
        'sugar_accu': 'Сахар AccuCheck',
        'sugar_hosp': 'Сахар Больничный',
        'insulin': 'Уколото, ед.',
        'food_xe': 'Съедено, ХЕ',
        'food_what': 'Что съедено',
        'notes': 'Примечания'
    }

    selected_in_order = [f for f in FIELD_ORDER if f in selected_fields]
    text_count = len([f for f in selected_in_order if f in TEXT_FIELDS])
    instructions = "\n".join([f"{i+1}. {field_names[f]}" for i, f in enumerate(selected_in_order)])

    quote_hint = ""
    if text_count > 1:
        quote_hint = "\n💡 _Для текста с пробелами используйте кавычки_"

    example = get_example(selected_in_order, text_count)

    msg = f"""✅ **Выбрано: {len(selected_in_order)}**

**Введите значения в этом порядке:**
{instructions}
{quote_hint}

**Пример:** `{example}`

Отправьте значения:"""

    return msg


def get_example(selected_in_order, text_count):
    """Генерирует пример ввода"""
    examples = {
        'sugar_accu': '5.6',
        'sugar_hosp': '5.8',
        'insulin': '12',
        'food_xe': '3.5',
        'food_what': 'каша с изюмом' if text_count == 1 else '"каша с молоком"',
        'notes': 'утро' if text_count == 1 else '"утро натощак"'
    }

    return ' '.join([examples[f] for f in selected_in_order])


def format_main_stats(stats):
    """Форматирует основную статистику в виде таблицы"""
    if not stats:
        return "❌ Файл статистики не найден\n\nЗапустите: `python3 run_all.py`"

    last_24h = stats.get('last_24h', {})
    all_time = stats.get('all_time', {})

    def get_val(data, key, default='-'):
        val = data.get(key)
        if val is None:
            return default
        if isinstance(val, float):
            return f"{val:.1f}"
        return str(val)

    msg = "📊 **Основная статистика**\n\n"
    msg += "```\n"
    msg += "Параметр                    24ч      Всё время\n"
    msg += "─────────────────────────────────────────────\n"
    msg += f"Среднее AccuCheck         {get_val(last_24h, 'accu_mean_simple'):>6}   {get_val(all_time, 'accu_mean_simple'):>10}\n"
    msg += f"Среднее Больничный        {get_val(last_24h, 'hosp_mean_simple'):>6}   {get_val(all_time, 'hosp_mean_simple'):>10}\n"
    msg += f"Отклонение AccuC-Больн    {get_val(last_24h, 'comparison_mean_diff'):>6}   {get_val(all_time, 'comparison_mean_diff'):>10}\n"
    msg += f"Медиана                   {get_val(last_24h, 'accu_median_interp'):>6}   {get_val(all_time, 'accu_median_interp'):>10}\n"
    msg += f"Минимум                   {get_val(last_24h, 'accu_min'):>6}   {get_val(all_time, 'accu_min'):>10}\n"
    msg += f"Максимум                  {get_val(last_24h, 'accu_max'):>6}   {get_val(all_time, 'accu_max'):>10}\n"
    msg += "```"

    return msg


def format_full_stats(stats):
    """Форматирует полную статистику"""
    if not stats:
        return "❌ Файл статистики не найден"

    last_24h = stats.get('last_24h', {})
    all_time = stats.get('all_time', {})
    generated_at = stats.get('generated_at', 'неизвестно')

    def fmt(val):
        if val is None:
            return '-'
        if isinstance(val, float):
            return f"{val:.2f}"
        return str(val)

    msg = f"📊 **Полная статистика**\n\n"
    msg += f"🕐 _Обновлено: {generated_at}_\n\n"

    # За 24 часа
    msg += "**📅 За последние 24 часа:**\n"
    msg += f"├ Период: `{last_24h.get('period_start', '?')}` - `{last_24h.get('period_end', '?')}`\n"
    msg += f"├ Часов: `{fmt(last_24h.get('period_hours'))}`\n"
    msg += f"├ Измерений: `{last_24h.get('total_measurements', 0)}`\n\n"

    msg += "_AccuCheck:_\n"
    msg += f"├ Среднее: `{fmt(last_24h.get('accu_mean_simple'))}`\n"
    msg += f"├ Среднее интерп: `{fmt(last_24h.get('accu_mean_interp'))}`\n"
    msg += f"├ Медиана: `{fmt(last_24h.get('accu_median_interp'))}`\n"
    msg += f"├ Ст.откл: `{fmt(last_24h.get('accu_std'))}`\n"
    msg += f"├ Мин-Макс: `{fmt(last_24h.get('accu_min'))}` - `{fmt(last_24h.get('accu_max'))}`\n"
    msg += f"├ Размах: `{fmt(last_24h.get('accu_range'))}`\n"
    msg += f"├ Вар.коэф: `{fmt(last_24h.get('accu_cv'))}%`\n"
    msg += f"└ MAGE: `{fmt(last_24h.get('mage_simplified'))}`\n\n"

    msg += "_Больничный:_\n"
    msg += f"├ Среднее: `{fmt(last_24h.get('hosp_mean_simple'))}`\n"
    msg += f"├ Среднее интерп: `{fmt(last_24h.get('hosp_mean_interp'))}`\n"
    msg += f"├ Медиана: `{fmt(last_24h.get('hosp_median_interp'))}`\n"
    msg += f"├ Мин-Макс: `{fmt(last_24h.get('hosp_min'))}` - `{fmt(last_24h.get('hosp_max'))}`\n"
    msg += f"└ Измерений: `{last_24h.get('hosp_count', 0)}`\n\n"

    msg += "_Сравнение:_\n"
    msg += f"├ Ср.разница: `{fmt(last_24h.get('comparison_mean_diff'))}`\n"
    msg += f"├ Макс.разн: `{fmt(last_24h.get('comparison_max_diff'))}`\n"
    msg += f"├ Ст.откл.разн: `{fmt(last_24h.get('comparison_std_diff'))}`\n"
    msg += f"└ Корреляция: `{fmt(last_24h.get('comparison_correlation'))}`\n\n"

    msg += "_Инсулин:_\n"
    msg += f"├ Всего: `{fmt(last_24h.get('insulin_total'))}` ед\n"
    msg += f"├ Уколов: `{last_24h.get('insulin_injections', 0)}`\n"
    msg += f"├ Ср.доза: `{fmt(last_24h.get('insulin_avg_dose'))}`\n"
    msg += f"└ Макс.доза: `{fmt(last_24h.get('insulin_max_dose'))}`\n\n"

    msg += "_Питание:_\n"
    msg += f"├ Всего ХЕ: `{fmt(last_24h.get('xe_total'))}`\n"
    msg += f"├ Приемов: `{last_24h.get('xe_meals', 0)}`\n"
    msg += f"└ Ср.прием: `{fmt(last_24h.get('xe_avg_meal'))}` ХЕ\n\n"

    # За всё время
    msg += "**📊 За всё время:**\n"
    msg += f"├ Период: `{all_time.get('period_start', '?')}` - `{all_time.get('period_end', '?')}`\n"
    msg += f"├ Часов: `{fmt(all_time.get('period_hours'))}`\n"
    msg += f"├ Измерений: `{all_time.get('total_measurements', 0)}`\n\n"

    msg += "_AccuCheck:_\n"
    msg += f"├ Среднее: `{fmt(all_time.get('accu_mean_simple'))}`\n"
    msg += f"├ Медиана: `{fmt(all_time.get('accu_median_interp'))}`\n"
    msg += f"├ Мин-Макс: `{fmt(all_time.get('accu_min'))}` - `{fmt(all_time.get('accu_max'))}`\n"
    msg += f"└ Ст.откл: `{fmt(all_time.get('accu_std'))}`\n\n"

    msg += "_Инсулин:_\n"
    msg += f"├ Всего: `{fmt(all_time.get('insulin_total'))}` ед\n"
    msg += f"└ Ср.доза: `{fmt(all_time.get('insulin_avg_dose'))}`\n\n"

    msg += "_Питание:_\n"
    msg += f"├ Всего ХЕ: `{fmt(all_time.get('xe_total'))}`\n"
    msg += f"└ Ср.прием: `{fmt(all_time.get('xe_avg_meal'))}` ХЕ"

    return msg


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start - показывает главное меню"""
    user_id = update.effective_user.id
    state = get_user_state(user_id)
    state['selected'] = set()
    state['mode'] = 'menu'

    menu_text = """🏠 **Главное меню**

🔗 **Сайт:** http://185.233.200.17/

Выберите действие:"""

    await update.message.reply_text(
        menu_text,
        reply_markup=get_main_menu_keyboard(),
        parse_mode='Markdown',
        disable_web_page_preview=True
    )


async def cmd_add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /add - добавить измерение"""
    user_id = update.effective_user.id
    state = get_user_state(user_id)
    state['selected'] = set()
    state['mode'] = 'add'

    await update.message.reply_text(
        get_instruction_text(state['selected']),
        reply_markup=get_keyboard(state['selected']),
        parse_mode='Markdown'
    )


async def cmd_rez(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /rez - показать последние 5 измерений"""
    try:
        all_values = worksheet.get_all_values()
        data_rows = all_values[1:]

        measurements = []
        for row in reversed(data_rows):
            if len(row) > 3 and row[3].strip():
                date = row[0] if len(row) > 0 else ""
                time = row[1] if len(row) > 1 else ""
                sugar = row[3]

                date_formatted = date.split('.')[0:2] if '.' in date else ['--', '--']
                date_str = f"{date_formatted[0]}.{date_formatted[1]}" if len(date_formatted) >= 2 else date

                time_formatted = time.split(':')[0:2] if ':' in time else ['--', '--']
                time_str = f"{time_formatted[0]}:{time_formatted[1]}" if len(time_formatted) >= 2 else time

                measurements.append({
                    'date': date_str,
                    'time': time_str,
                    'value': sugar
                })

                if len(measurements) >= 5:
                    break

        if not measurements:
            await update.message.reply_text("📊 Нет измерений в таблице")
            return

        msg = "📊 **Последние 5 измерений AccuCheck:**\n\n"
        for i, m in enumerate(measurements, 1):
            msg += f"{i}. `{m['date']}` • `{m['time']}` → **{m['value']}**\n"

        await update.message.reply_text(
            msg, 
            parse_mode='Markdown',
            reply_markup=get_back_button()
        )

    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка при получении данных: {e}")


async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /stats - показать основную статистику"""
    try:
        stats = load_stats()
        msg = format_main_stats(stats)

        await update.message.reply_text(
            msg, 
            parse_mode='Markdown', 
            reply_markup=get_stats_keyboard()
        )

    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка при чтении статистики: {e}")


async def cmd_graf(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /graf - отправить график"""
    try:
        if not os.path.exists(GRAPH_FILE):
            await update.message.reply_text(
                "❌ График не найден\n\nЗапустите: `python3 run_all.py`",
                parse_mode='Markdown',
                reply_markup=get_back_button()
            )
            return

        # Отправляем фото
        with open(GRAPH_FILE, 'rb') as photo:
            await update.message.reply_photo(
                photo=photo,
                caption='📈 **График уровня сахара**',
                parse_mode='Markdown',
                reply_markup=get_back_button()
            )

    except Exception as e:
        await update.message.reply_text(
            f"❌ Ошибка при отправке графика: {e}",
            reply_markup=get_back_button()
        )


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатия кнопок"""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    state = get_user_state(user_id)
    choice = query.data

    # Кнопка "Главное меню"
    if choice == "back_to_menu":
        state['selected'] = set()
        state['mode'] = 'menu'

        menu_text = """🏠 **Главное меню**

🔗 **Сайт:** http://185.233.200.17/

Выберите действие:"""

        await query.edit_message_text(
            menu_text,
            reply_markup=get_main_menu_keyboard(),
            parse_mode='Markdown'
        )
        return

    # Главное меню
    if choice == "menu_last":
        try:
            all_values = worksheet.get_all_values()
            data_rows = all_values[1:]

            measurements = []
            for row in reversed(data_rows):
                if len(row) > 3 and row[3].strip():
                    date = row[0] if len(row) > 0 else ""
                    time = row[1] if len(row) > 1 else ""
                    sugar = row[3]

                    date_formatted = date.split('.')[0:2] if '.' in date else ['--', '--']
                    date_str = f"{date_formatted[0]}.{date_formatted[1]}" if len(date_formatted) >= 2 else date

                    time_formatted = time.split(':')[0:2] if ':' in time else ['--', '--']
                    time_str = f"{time_formatted[0]}:{time_formatted[1]}" if len(time_formatted) >= 2 else time

                    measurements.append({'date': date_str, 'time': time_str, 'value': sugar})

                    if len(measurements) >= 5:
                        break

            msg = "📊 **Последние 5 измерений AccuCheck:**\n\n"
            for i, m in enumerate(measurements, 1):
                msg += f"{i}. `{m['date']}` • `{m['time']}` → **{m['value']}**\n"

            await query.edit_message_text(
                msg, 
                parse_mode='Markdown',
                reply_markup=get_back_button()
            )
        except Exception as e:
            await query.edit_message_text(f"❌ Ошибка: {e}")

    elif choice == "menu_add":
        state['selected'] = set()
        state['mode'] = 'add'
        await query.edit_message_text(
            get_instruction_text(state['selected']),
            reply_markup=get_keyboard(state['selected']),
            parse_mode='Markdown'
        )

    elif choice == "menu_graph":
        # Отправляем график
        try:
            if not os.path.exists(GRAPH_FILE):
                await query.answer("❌ График не найден. Запустите: python3 run_all.py", show_alert=True)
                return

            # Отправляем новое сообщение с фото
            with open(GRAPH_FILE, 'rb') as photo:
                await query.message.reply_photo(
                    photo=photo,
                    caption='📈 **График уровня сахара**',
                    parse_mode='Markdown',
                    reply_markup=get_back_button()
                )

            await query.answer("✅ График отправлен")

        except Exception as e:
            await query.answer(f"❌ Ошибка: {str(e)}", show_alert=True)

    elif choice == "menu_stats":
        try:
            stats = load_stats()
            msg = format_main_stats(stats)

            await query.edit_message_text(
                msg, 
                parse_mode='Markdown', 
                reply_markup=get_stats_keyboard()
            )
        except Exception as e:
            await query.edit_message_text(f"❌ Ошибка: {e}")

    elif choice == "full_stats":
        try:
            stats = load_stats()
            msg = format_full_stats(stats)
            await query.edit_message_text(
                msg, 
                parse_mode='Markdown',
                reply_markup=get_back_button()
            )
        except Exception as e:
            await query.edit_message_text(f"❌ Ошибка: {e}")

    # Чекбоксы для добавления
    elif choice in ['sugar_accu', 'sugar_hosp', 'insulin', 'food_xe', 'food_what', 'notes']:
        if choice in state['selected']:
            state['selected'].remove(choice)
        else:
            state['selected'].add(choice)

        await query.edit_message_text(
            get_instruction_text(state['selected']),
            reply_markup=get_keyboard(state['selected']),
            parse_mode='Markdown'
        )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик текстовых сообщений"""
    user_id = update.effective_user.id
    state = get_user_state(user_id)
    message_text = update.message.text.strip()

    if not state['selected']:
        await update.message.reply_text(
            "⚠️ **Сначала выберите хотя бы одно поле!**\n\nИспользуйте /add или /start",
            parse_mode='Markdown'
        )
        return

    try:
        values = parse_input(message_text, state['selected'])
        current_date, current_time = get_datetime_msk()
        row_data = prepare_row_data(state['selected'], values, current_date, current_time)

        all_values = worksheet.get_all_values()
        new_row_number = len(all_values) + 1
        row_data[2] = f"=A{new_row_number}+B{new_row_number}"

        worksheet.append_row(row_data, value_input_option='USER_ENTERED')

        success_msg = format_success_message(state['selected'], values, current_date, current_time)

        await update.message.reply_text(
            success_msg,
            reply_markup=get_keyboard(set()),
            parse_mode='Markdown'
        )

        state['selected'] = set()

    except Exception as e:
        error_msg = str(e)
        await update.message.reply_text(
            f"❌ **Ошибка:**\n`{error_msg}`\n\nПопробуйте еще раз или /add",
            parse_mode='Markdown'
        )


def get_datetime_msk():
    """Получает дату и время MSK"""
    now_server = datetime.now()
    now_msk = now_server + timedelta(hours=TIMEZONE_OFFSET)
    current_date = now_msk.strftime('%d.%m.%Y')
    current_time = now_msk.strftime('%H:%M:%S')
    return current_date, current_time


def parse_input(text, selected_fields):
    """Парсит введенные данные"""
    import re

    selected_in_order = [f for f in FIELD_ORDER if f in selected_fields]
    text_fields_selected = [f for f in selected_in_order if f in TEXT_FIELDS]

    if len(text_fields_selected) == 1 and selected_in_order[-1] in TEXT_FIELDS:
        parts = text.split(None, len(selected_in_order) - 1)

        if len(parts) != len(selected_in_order):
            raise ValueError(f"Ожидается {len(selected_in_order)} значений, получено {len(parts)}")

        result = parts
    else:
        quoted = re.findall(r'"([^"]*)"', text)
        text_without_quotes = re.sub(r'"[^"]*"', '###QUOTED###', text)
        parts = text_without_quotes.split()

        result = []
        quoted_index = 0
        for part in parts:
            if part == '###QUOTED###':
                if quoted_index < len(quoted):
                    result.append(quoted[quoted_index])
                    quoted_index += 1
                else:
                    raise ValueError("Ошибка парсинга кавычек")
            else:
                result.append(part)

        if len(result) != len(selected_in_order):
            raise ValueError(f"Ожидается {len(selected_in_order)} значений, получено {len(result)}")

    values_dict = {}
    for field, value in zip(selected_in_order, result):
        values_dict[field] = value

    return values_dict


def prepare_row_data(selected_fields, values, date, time):
    """Подготавливает данные для добавления в таблицу"""
    row = [
        date,
        time,
        '',
        '',
        '',
        '0',
        '0',
        '',
        ''
    ]

    field_mapping = {
        'sugar_accu': 3,
        'sugar_hosp': 4,
        'insulin': 5,
        'food_xe': 6,
        'food_what': 7,
        'notes': 8
    }

    for field, value in values.items():
        index = field_mapping.get(field)
        if index is not None:
            row[index] = value

    return row


def format_success_message(selected_fields, values, date, time):
    """Форматирует сообщение об успешном добавлении"""
    field_names = {
        'sugar_accu': '🩸 Сахар AccuCheck',
        'sugar_hosp': '🩸 Сахар Больничный',
        'insulin': '💉 Уколото, ед.',
        'food_xe': '🍽️ Съедено, ХЕ',
        'food_what': '🍽️ Что съедено',
        'notes': '📝 Примечания'
    }

    selected_in_order = [f for f in FIELD_ORDER if f in selected_fields]

    fields_text = []
    for field in selected_in_order:
        name = field_names.get(field, field)
        value = values.get(field, '')
        fields_text.append(f"{name}: `{value}`")

    fields_str = "\n".join(fields_text)

    msg = f"""✅ **Запись добавлена!**

{fields_str}

📅 **Дата:** {date}
⏰ **Время:** {time}

_Выберите поля для новой записи:_"""

    return msg


async def post_init(application: Application):
    """Установка меню команд"""
    commands = [
        BotCommand("start", "🏠 Главное меню"),
        BotCommand("add", "➕ Добавить измерение"),
        BotCommand("rez", "📊 Последние 5 измерений"),
        BotCommand("stats", "📉 Статистика"),
        BotCommand("graf", "📈 График")
    ]

    await application.bot.set_my_commands(commands)
    print("✓ Меню команд установлено")


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик ошибок"""
    print(f"Ошибка: {context.error}")


def main():
    """Основная функция"""
    print("\n" + "="*60)
    print("🤖 ЗАПУСК TELEGRAM БОТА")
    print("="*60)

    # Подключение к Google Sheets
    print("\n[1] Подключение к Google Sheets...")
    if not init_google_sheets():
        sys.exit(1)

    # Проверка файла статистики
    print("\n[2] Проверка файла статистики...")
    stats = load_stats()
    if stats:
        print(f"✓ Статистика загружена (обновлена: {stats.get('generated_at', '?')})")
    else:
        print("⚠ Файл статистики не найден (используйте run_all.py)")

    # Проверка графика
    print("\n[3] Проверка графика...")
    if os.path.exists(GRAPH_FILE):
        file_size = os.path.getsize(GRAPH_FILE) / 1024
        print(f"✓ График найден: {GRAPH_FILE} ({file_size:.1f} КБ)")
    else:
        print("⚠ График не найден (используйте run_all.py)")

    # Создание приложения
    print("\n[4] Создание Telegram бота...")
    application = Application.builder().token(BOT_TOKEN).build()

    # Установка меню команд
    application.post_init = post_init

    # Добавление обработчиков
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("add", cmd_add))
    application.add_handler(CommandHandler("rez", cmd_rez))
    application.add_handler(CommandHandler("stats", cmd_stats))
    application.add_handler(CommandHandler("graf", cmd_graf))
    application.add_handler(CallbackQueryHandler(button_callback))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_error_handler(error_handler)

    print("\n✅ Бот готов к работе!")
    print("="*60)
    print(f"\n⏰ Смещение времени: +{TIMEZONE_OFFSET} часа (MSK)")
    print(f"\n📊 Файл статистики: {STATS_FILE}")
    print(f"📈 Файл графика: {GRAPH_FILE}")
    print("\n📱 Команды бота:")
    print("   /start - Главное меню")
    print("   /add - Добавить измерение")
    print("   /rez - Последние 5 измерений")
    print("   /stats - Статистика")
    print("   /graf - График")
    print("\n⏹️  Остановить: Ctrl+C")
    print("="*60)
    print()

    # Запуск бота
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⏹️  Бот остановлен\n")
    except Exception as e:
        print(f"\n❌ Критическая ошибка: {e}\n")
        import traceback
        traceback.print_exc()
