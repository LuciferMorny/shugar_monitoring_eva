"""
Программа для чтения данных из Google Sheets
Обновлено с красивым выводом и обработкой ошибок
"""
import gspread
import pandas as pd
from datetime import datetime
import os
import json
import sys

CREDENTIALS_FILE = 'shugar-diogram-066cfa1974f2.json'
SPREADSHEET_NAME = 'Дневник Ева - сахара, инсулин и питание'
WORKSHEET_NAME = 'Дневник'
DATA_FILE = 'data.json'


def print_header():
    """Выводит заголовок модуля"""
    print("\n" + "╔" + "═" * 58 + "╗")
    print("║" + " " * 10 + "📥 МОДУЛЬ ЗАГРУЗКИ ДАННЫХ" + " " * 23 + "║")
    print("╚" + "═" * 58 + "╝")


def print_step(step_num, step_name):
    """Выводит шаг выполнения"""
    print(f"\n  [{step_num}] {step_name}...")


def print_success(message):
    """Выводит сообщение об успехе"""
    print(f"      ✓ {message}")


def print_error(message):
    """Выводит сообщение об ошибке"""
    print(f"      ✗ {message}")


def print_info(message):
    """Выводит информационное сообщение"""
    print(f"      ℹ {message}")


def print_module_result(success, module_name):
    """Выводит результат работы модуля"""
    if success:
        print("\n" + "┌" + "─" * 58 + "┐")
        print("│" + f"  ✅ {module_name} завершен успешно" + " " * (56 - len(module_name) - 23) + "│")
        print("└" + "─" * 58 + "┘\n")
    else:
        print("\n" + "┌" + "─" * 58 + "┐")
        print("│" + f"  ❌ {module_name} завершен с ошибками" + " " * (56 - len(module_name) - 27) + "│")
        print("└" + "─" * 58 + "┘\n")


def read_google_sheet():
    """Читает данные из Google Таблицы"""
    try:
        print_step(1, "Подключение к Google Sheets")
        gc = gspread.service_account(filename=CREDENTIALS_FILE)
        print_success(f"Авторизация успешна ({CREDENTIALS_FILE})")

        spreadsheet = gc.open(SPREADSHEET_NAME)
        print_success(f"Таблица открыта: '{SPREADSHEET_NAME}'")

        worksheet = spreadsheet.worksheet(WORKSHEET_NAME)
        print_success(f"Лист загружен: '{WORKSHEET_NAME}'")

        print_step(2, "Чтение данных из таблицы")
        all_values = worksheet.get_all_values()

        if not all_values:
            print_error("Таблица пустая!")
            return None

        headers = all_values[0]
        data_rows = all_values[1:]
        df = pd.DataFrame(data_rows, columns=headers)

        print_success(f"Прочитано {len(df)} строк")
        print_info(f"Столбцы: {', '.join(headers[:4])}")

        return df

    except FileNotFoundError:
        print_error(f"Файл {CREDENTIALS_FILE} не найден!")
        print_info("Создайте файл с ключом сервисного аккаунта")
        return None
    except gspread.exceptions.SpreadsheetNotFound:
        print_error(f"Таблица '{SPREADSHEET_NAME}' не найдена!")
        print_info("Проверьте название и права доступа")
        return None
    except gspread.exceptions.WorksheetNotFound:
        print_error(f"Лист '{WORKSHEET_NAME}' не найден!")
        print_info("Проверьте название листа в таблице")
        return None
    except Exception as e:
        print_error(f"Ошибка подключения: {type(e).__name__}")
        print_info(str(e))
        return None


def safe_float_convert(value):
    """Преобразует значение в float с обработкой запятых"""
    if value is None or value == '' or value == 'None':
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        value = value.strip()
        if value == '' or value.lower() == 'none':
            return None
        value = value.replace(',', '.')
        try:
            return float(value)
        except ValueError:
            return None
    return None


def prepare_data(df):
    """Подготавливает данные"""
    try:
        print_step(3, "Обработка данных")

        # Создаем столбец с датой-временем
        if 'Дата' in df.columns and 'Время' in df.columns:
            df['Дата Время'] = df['Дата'].astype(str) + ' ' + df['Время'].astype(str)
        elif 'Дата Время' in df.columns:
            df['Дата Время'] = df['Дата Время'].astype(str)
        else:
            print_error("Не найдены столбцы с датой и временем!")
            return None

        # Преобразуем в datetime
        df['Дата Время'] = pd.to_datetime(df['Дата Время'], format='%d.%m.%Y %H:%M:%S', errors='coerce')
        df = df.dropna(subset=['Дата Время'])
        print_success("Дата и время обработаны")

        # Преобразуем числовые столбцы
        numeric_columns = ['Сахар (Libra)', 'Сахар (Libra)', 'Уколото, единиц', 'Съедено, ХЕ']
        converted = 0
        for col_name in numeric_columns:
            if col_name in df.columns:
                df[col_name] = df[col_name].apply(safe_float_convert)
                converted += 1

        print_success(f"Обработано {converted} числовых столбцов")

        # Сортируем
        df = df.sort_values('Дата Время').reset_index(drop=True)
        print_info(f"Период: {df['Дата Время'].min()} - {df['Дата Время'].max()}")

        return df

    except Exception as e:
        print_error(f"Ошибка обработки: {type(e).__name__}")
        print_info(str(e))
        return None


def save_to_json(df):
    """Сохраняет данные в JSON файл"""
    try:
        print_step(4, "Сохранение в JSON")

        data = {
            'updated': datetime.now().strftime('%d.%m.%Y %H:%M:%S'),
            'total_records': len(df),
            'records': []
        }

        for idx, row in df.iterrows():
            record = {
                'datetime': row['Дата Время'].strftime('%d.%m.%Y %H:%M:%S'),
                'sugar_accu': row.get('Сахар (Libra)'),
                'sugar_hospital': row.get('Сахар (глюкометр)'),
                'insulin': row.get('Уколото, единиц'),
                'xe': row.get('Съедено, ХЕ')
            }
            data['records'].append(record)

        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        print_success(f"Файл сохранен: {DATA_FILE}")
        print_success(f"Записей: {len(data['records'])}")

        return True

    except Exception as e:
        print_error(f"Ошибка сохранения: {type(e).__name__}")
        print_info(str(e))
        return False


def main():
    """Основная функция"""
    print_header()

    # Проверка credentials
    if not os.path.exists(CREDENTIALS_FILE):
        print_error(f"Файл {CREDENTIALS_FILE} не найден!")
        print_module_result(False, "ЗАГРУЗКА ДАННЫХ")
        sys.exit(1)

    # Чтение данных
    df = read_google_sheet()
    if df is None:
        print_module_result(False, "ЗАГРУЗКА ДАННЫХ")
        sys.exit(1)

    # Обработка данных
    df = prepare_data(df)
    if df is None or len(df) == 0:
        print_module_result(False, "ЗАГРУЗКА ДАННЫХ")
        sys.exit(1)

    # Сохранение
    success = save_to_json(df)
    if not success:
        print_module_result(False, "ЗАГРУЗКА ДАННЫХ")
        sys.exit(1)

    print_module_result(True, "ЗАГРУЗКА ДАННЫХ")


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Прервано пользователем\n")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Критическая ошибка: {type(e).__name__}")
        print(f"   {str(e)}\n")
        sys.exit(1)
