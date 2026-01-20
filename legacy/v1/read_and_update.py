"""
Программа для чтения данных из Google Таблицы и обновления графика
"""
import gspread
import pandas as pd
from datetime import datetime
import os
import json

# Путь к файлу с учетными данными Service Account
CREDENTIALS_FILE = 'shugar-diogram-066cfa1974f2.json'

# ID или название вашей Google Таблицы
# Вариант 1: По названию
SPREADSHEET_NAME = 'Дневник сахаров, инсулина и питания'
# Вариант 2: По ID (из URL таблицы)
# SPREADSHEET_ID = '1eTnnxTRdlzjWYOeKgss000621knVf2h4sU-_vbBs_uM/edit?gid=596704008#gid=596704008'

# Название листа в таблице
WORKSHEET_NAME = 'Дневник сахара'

# Файл для сохранения данных
DATA_FILE = 'data.json'


def read_google_sheet():
    """
    Читает данные из Google Таблицы
    """
    try:
        gc = gspread.service_account(filename=CREDENTIALS_FILE)
        spreadsheet = gc.open(SPREADSHEET_NAME)
        # Для использования по ID:
        # spreadsheet = gc.open_by_key(SPREADSHEET_ID)

        worksheet = spreadsheet.worksheet(WORKSHEET_NAME)

        # Получаем все данные как список списков
        all_values = worksheet.get_all_values()

        if not all_values:
            print("❌ Таблица пустая!")
            return None

        headers = all_values[0]
        data_rows = all_values[1:]

        df = pd.DataFrame(data_rows, columns=headers)

        print(f"✅ Прочитано {len(df)} строк")
        print(f"📋 Столбцы: {list(df.columns)}")

        return df

    except Exception as e:
        print(f"❌ Ошибка при чтении: {e}")
        import traceback
        traceback.print_exc()
        return None


def safe_float_convert(value):
    """
    Преобразует значение в float с обработкой запятых
    """
    if value is None or value == '' or value == 'None':
        return None

    if isinstance(value, (int, float)):
        return float(value)

    if isinstance(value, str):
        value = value.strip()

        if value == '' or value.lower() == 'none':
            return None

        # Заменяем запятую на точку
        value = value.replace(',', '.')

        try:
            return float(value)
        except ValueError:
            print(f"⚠️ Не удалось преобразовать: '{value}'")
            return None

    return None


def prepare_data(df):
    """
    Подготавливает данные
    """
    print("\n" + "="*60)
    print("ПРЕОБРАЗОВАНИЕ ДАННЫХ")
    print("="*60)

    # Создаем столбец с датой-временем
    if 'Дата' in df.columns and 'Время' in df.columns:
        df['Дата Время'] = df['Дата'].astype(str) + ' ' + df['Время'].astype(str)
    elif 'Дата Время' in df.columns:
        df['Дата Время'] = df['Дата Время'].astype(str)
    else:
        print("❌ Не найдены столбцы с датой и временем!")
        return None

    # Преобразуем в datetime
    try:
        df['Дата Время'] = pd.to_datetime(df['Дата Время'], format='%d.%m.%Y %H:%M:%S', errors='coerce')
    except Exception as e:
        print(f"❌ Ошибка преобразования даты: {e}")
        return None

    # Удаляем строки с некорректной датой
    df = df.dropna(subset=['Дата Время'])

    # Преобразуем числовые столбцы
    numeric_columns = ['Сахар (AccuCheck)', 'Сахар (Больничный)', 'Уколото, единиц', 'Съедено, ХЕ']

    for col_name in numeric_columns:
        if col_name in df.columns:
            print(f"\n📊 {col_name}")
            original = df[col_name].head(3).tolist()
            print(f"   Исходные: {original}")

            df[col_name] = df[col_name].apply(safe_float_convert)

            converted = df[col_name].head(3).tolist()
            print(f"   Результат: {converted}")

    # Сортируем
    df = df.sort_values('Дата Время').reset_index(drop=True)

    print("\n" + "="*60)
    print("✅ ПРЕОБРАЗОВАНИЕ ЗАВЕРШЕНО")
    print("="*60)

    return df


def save_to_json(df):
    """
    Сохраняет данные в JSON файл
    """
    data = {
        'updated': datetime.now().strftime('%d.%m.%Y %H:%M:%S'),
        'records': []
    }

    for idx, row in df.iterrows():
        record = {
            'datetime': row['Дата Время'].strftime('%d.%m.%Y %H:%M:%S'),
            'sugar_accu': row.get('Сахар (AccuCheck)'),
            'sugar_hospital': row.get('Сахар (Больничный)'),
            'insulin': row.get('Уколото, единиц'),
            'xe': row.get('Съедено, ХЕ')
        }
        data['records'].append(record)

    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"\n✅ Данные сохранены в {DATA_FILE}")
    print(f"   Всего записей: {len(data['records'])}")


def main():
    """
    Основная функция
    """
    print("\n" + "="*60)
    print("ЧТЕНИЕ ДАННЫХ ИЗ GOOGLE ТАБЛИЦЫ")
    print("="*60)

    if not os.path.exists(CREDENTIALS_FILE):
        print(f"❌ Файл {CREDENTIALS_FILE} не найден!")
        return

    # Читаем данные
    df = read_google_sheet()
    if df is None:
        return

    # Обрабатываем данные
    df = prepare_data(df)
    if df is None:
        return

    # Сохраняем в JSON
    save_to_json(df)

    print("\n" + "="*60)
    print("✅ ГОТОВО!")
    print("="*60)
    print("Теперь запустите: python make_graf.py")
    print("="*60 + "\n")


if __name__ == '__main__':
    main()
