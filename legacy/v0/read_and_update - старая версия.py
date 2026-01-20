"""
Программа для чтения данных из Google Таблицы и обновления графика
"""
import gspread
import pandas as pd
from datetime import datetime
import os

# Путь к файлу с учетными данными Service Account
CREDENTIALS_FILE = 'shugar-diogram-066cfa1974f2.json'

# ID или название вашей Google Таблицы
# Вариант 1: По названию
SPREADSHEET_NAME = 'Дневник сахаров, инсулина и питания'
# Вариант 2: По ID (из URL таблицы)
# SPREADSHEET_ID = '1eTnnxTRdlzjWYOeKgss000621knVf2h4sU-_vbBs_uM/edit?gid=596704008#gid=596704008'

# Название листа в таблице
WORKSHEET_NAME = 'Дневник сахара'


def read_google_sheet():
    """
    Читает данные из Google Таблицы
    Возвращает: DataFrame с данными
    """
    try:
        # Авторизация через Service Account
        gc = gspread.service_account(filename=CREDENTIALS_FILE)

        # Открываем таблицу (выберите один из вариантов)
        # Вариант 1: По названию
        spreadsheet = gc.open(SPREADSHEET_NAME)

        # Вариант 2: По ID
        # spreadsheet = gc.open_by_key(SPREADSHEET_ID)

        # Вариант 3: По URL
        # spreadsheet = gc.open_by_url('https://docs.google.com/spreadsheets/d/...')

        # Открываем нужный лист
        worksheet = spreadsheet.worksheet(WORKSHEET_NAME)

        # Получаем все данные
        data = worksheet.get_all_records()

        # Преобразуем в DataFrame
        df = pd.DataFrame(data)

        print(f"✅ Успешно прочитано {len(df)} строк из Google Таблицы")
        return df

    except Exception as e:
        print(f"❌ Ошибка при чтении Google Таблицы: {e}")
        return None


def prepare_data(df):
    """
    Подготавливает данные для графика
    """
    # Объединяем столбцы Дата и Время
    if 'Дата' in df.columns and 'Время' in df.columns:
        df['Дата Время'] = df['Дата'] + ' ' + df['Время']
    elif 'Дата Время' not in df.columns:
        print("❌ Не найдены столбцы с датой и временем!")
        return None

    # Преобразуем в datetime
    try:
        df['Дата Время'] = pd.to_datetime(df['Дата Время'], format='%d.%m.%Y %H:%M:%S')
    except:
        try:
            df['Дата Время'] = pd.to_datetime(df['Дата Время'])
        except Exception as e:
            print(f"❌ Ошибка преобразования даты: {e}")
            return None

    # Сортируем по времени
    df = df.sort_values('Дата Время')

    return df


def update_make_graf(df):
    """
    Обновляет файл make_graf.py с новыми данными
    """
    # Формируем список дат и времени
    dates_list = df['Дата Время'].dt.strftime('%d.%m.%Y %H:%M:%S').tolist()

    # Формируем списки значений
    sugar_accu = df['Сахар (AccuCheck)'].fillna('None').tolist()
    sugar_hospital = df['Сахар (Больничный)'].fillna('None').tolist()
    insulin = df['Уколото, единиц'].fillna(0).tolist()
    xe = df['Съедено, ХЕ'].fillna(0).tolist()

    # Генерируем код для make_graf.py
    code = f"""import plotly.graph_objects as go
import pandas as pd

# Данные обновлены автоматически из Google Таблицы
# Последнее обновление: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}

data = {{
    'Дата Время': {dates_list},
    'Сахар (AccuCheck)': {sugar_accu},
    'Сахар (Больничный)': {sugar_hospital},
    'Уколото, единиц': {insulin},
    'Съедено, ХЕ': {xe}
}}

df = pd.DataFrame(data)
df['Дата Время'] = pd.to_datetime(df['Дата Время'], format='%d.%m.%Y %H:%M:%S')
df = df.sort_values('Дата Время')

# Заменяем строку 'None' на настоящий None
df['Сахар (Больничный)'] = df['Сахар (Больничный)'].replace('None', None)

fig = go.Figure()

# Сахар (AccuCheck) - синяя сглаженная линия с точками
fig.add_trace(go.Scatter(
    x=df['Дата Время'],
    y=df['Сахар (AccuCheck)'],
    mode='lines+markers',
    name='Сахар (AccuCheck)',
    line=dict(color='#1f77b4', width=2, shape='spline'),
    marker=dict(size=8, symbol='circle')
))

# Сахар (Больничный) - оранжевая сглаженная линия с точками
df_hospital = df[df['Сахар (Больничный)'].notna()].copy()
fig.add_trace(go.Scatter(
    x=df_hospital['Дата Время'],
    y=df_hospital['Сахар (Больничный)'],
    mode='lines+markers',
    name='Сахар (Больничный)',
    line=dict(color='#ff7f0e', width=2, shape='spline'),
    marker=dict(size=8, symbol='circle')
))

# Уколото, единиц - зеленая сглаженная линия с точками
fig.add_trace(go.Scatter(
    x=df['Дата Время'],
    y=df['Уколото, единиц'],
    mode='lines+markers',
    name='Уколото, единиц',
    line=dict(color='#2ca02c', width=2, shape='spline'),
    marker=dict(size=8, symbol='circle')
))

# Съедено, ХЕ - красная сглаженная линия с точками
fig.add_trace(go.Scatter(
    x=df['Дата Время'],
    y=df['Съедено, ХЕ'],
    mode='lines+markers',
    name='Съедено, ХЕ',
    line=dict(color='#d62728', width=2, shape='spline'),
    marker=dict(size=8, symbol='circle')
))

fig.update_layout(
    title='Мониторинг уровня сахара и активности',
    xaxis=dict(title='Дата и время', tickformat='%d.%m.%Y %H:%M'),
    yaxis=dict(title='Значения', side='left'),
    hovermode='x unified',
    height=600,
    template='plotly_white',
    showlegend=True,
    legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1)
)

if __name__ == '__main__':
    fig.show()
    fig.write_html('график_сахара.html')
    print("График создан и сохранен!")
"""

    # Записываем в файл
    with open('make_graf.py', 'w', encoding='utf-8') as f:
        f.write(code)

    print("✅ Файл make_graf.py успешно обновлен!")


def main():
    """
    Основная функция
    """
    print("=" * 60)
    print("Обновление данных графика из Google Таблицы")
    print("=" * 60)

    # Проверяем наличие credentials файла
    if not os.path.exists(CREDENTIALS_FILE):
        print(f"❌ Файл {CREDENTIALS_FILE} не найден!")
        print("   Следуйте инструкции по настройке в README.md")
        return

    # Читаем данные из Google Таблицы
    df = read_google_sheet()
    if df is None:
        return

    print(f"\nСтруктура данных:")
    print(df.head())

    # Подготавливаем данные
    df = prepare_data(df)
    if df is None:
        return

    # Обновляем make_graf.py
    update_make_graf(df)

    print("\n✅ Готово! Теперь можно запустить make_graf.py для построения графика")
    print("=" * 60)


if __name__ == '__main__':
    main()
