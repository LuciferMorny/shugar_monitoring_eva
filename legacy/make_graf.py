"""
Программа для построения графика
Обновлено с красивым выводом и обработкой ошибок
Дополнительно сохраняет PNG для Telegram бота
"""
import plotly.graph_objects as go
import pandas as pd
import json
import os
import sys

DATA_FILE = 'data.json'
BOT_DIR = 'bot'
BOT_GRAPH_FILE = os.path.join(BOT_DIR, 'graf.png')

def print_header():
    """Выводит заголовок модуля"""
    print("\n" + "╔" + "═" * 58 + "╗")
    print("║" + " " * 10 + "📈 МОДУЛЬ ПОСТРОЕНИЯ ГРАФИКА" + " " * 20 + "║")
    print("╚" + "═" * 58 + "╝")

def print_step(step_num, step_name):
    """Выводит шаг выполнения"""
    print(f"\n [{step_num}] {step_name}...")

def print_success(message):
    """Выводит сообщение об успехе"""
    print(f" ✓ {message}")

def print_error(message):
    """Выводит сообщение об ошибке"""
    print(f" ✗ {message}")

def print_info(message):
    """Выводит информационное сообщение"""
    print(f" ℹ {message}")

def print_module_result(success, module_name):
    """Выводит результат работы модуля"""
    if success:
        print("\n" + "┌" + "─" * 58 + "┐")
        print("│" + f" ✅ {module_name} завершен успешно" + " " * (56 - len(module_name) - 23) + "│")
        print("└" + "─" * 58 + "┘\n")
    else:
        print("\n" + "┌" + "─" * 58 + "┐")
        print("│" + f" ❌ {module_name} завершен с ошибками" + " " * (56 - len(module_name) - 27) + "│")
        print("└" + "─" * 58 + "┘\n")

def load_data():
    """Загружает данные из JSON файла"""
    try:
        print_step(1, "Загрузка данных")

        if not os.path.exists(DATA_FILE):
            print_error(f"Файл {DATA_FILE} не найден!")
            print_info("Запустите сначала: read_and_update.py")
            return None

        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)

        print_success(f"Данные прочитаны: {DATA_FILE}")

        records = data['records']
        df = pd.DataFrame({
            'Дата Время': [r['datetime'] for r in records],
            'Сахар (AccuCheck)': [r['sugar_accu'] for r in records],
            'Сахар (Больничный)': [r['sugar_hospital'] for r in records],
            'Уколото, единиц': [r['insulin'] for r in records],
            'Съедено, ХЕ': [r['xe'] for r in records]
        })

        df['Дата Время'] = pd.to_datetime(df['Дата Время'], format='%d.%m.%Y %H:%M:%S')

        print_success(f"Записей: {len(df)}")
        print_info(f"Обновлено: {data.get('updated', 'N/A')}")

        return df

    except Exception as e:
        print_error(f"Ошибка загрузки: {type(e).__name__}")
        print_info(str(e))
        return None

def create_graph(df):
    """Создает интерактивный график"""
    try:
        print_step(2, "Создание графика")

        fig = go.Figure()

        # Сахар (AccuCheck)
        fig.add_trace(go.Scatter(
            x=df['Дата Время'],
            y=df['Сахар (AccuCheck)'],
            mode='lines+markers',
            name='Сахар (AccuCheck)',
            line=dict(color='#1f77b4', width=2, shape='spline'),
            marker=dict(size=8, symbol='circle')
        ))
        print_success("Линия 'Сахар (AccuCheck)' добавлена")

        # Сахар (Больничный)
        df_hospital = df[df['Сахар (Больничный)'].notna()].copy()
        if len(df_hospital) > 0:
            fig.add_trace(go.Scatter(
                x=df_hospital['Дата Время'],
                y=df_hospital['Сахар (Больничный)'],
                mode='lines+markers',
                name='Сахар (Больничный)',
                line=dict(color='#ff7f0e', width=2, shape='spline'),
                marker=dict(size=8, symbol='circle')
            ))
            print_success(f"Линия 'Сахар (Больничный)' добавлена ({len(df_hospital)} точек)")

        # Уколото, единиц
        fig.add_trace(go.Scatter(
            x=df['Дата Время'],
            y=df['Уколото, единиц'],
            mode='lines+markers',
            name='Уколото, единиц',
            line=dict(color='#2ca02c', width=2, shape='spline'),
            marker=dict(size=8, symbol='circle')
        ))
        print_success("Линия 'Уколото, единиц' добавлена")

        # Съедено, ХЕ
        fig.add_trace(go.Scatter(
            x=df['Дата Время'],
            y=df['Съедено, ХЕ'],
            mode='lines+markers',
            name='Съедено, ХЕ',
            line=dict(color='#d62728', width=2, shape='spline'),
            marker=dict(size=8, symbol='circle')
        ))
        print_success("Линия 'Съедено, ХЕ' добавлена")

        # Настройки
        fig.update_layout(
            title='Мониторинг уровня сахара и активности',
            xaxis=dict(
                title='Дата и время',
                tickformat='%d.%m.%Y %H:%M'
            ),
            yaxis=dict(
                title='Значения',
                side='left'
            ),
            hovermode='x unified',
            height=500,
            template='plotly_white',
            showlegend=True,
            legend=dict(
                orientation='h',
                yanchor='bottom',
                y=1.02,
                xanchor='right',
                x=1
            )
        )

        print_success("Настройки графика применены")

        return fig

    except Exception as e:
        print_error(f"Ошибка создания графика: {type(e).__name__}")
        print_info(str(e))
        return None

def save_graph(fig):
    """Сохраняет график в HTML и PNG"""
    try:
        print_step(3, "Сохранение графика")

        # Сохранение HTML
        fig.write_html('график_сахара.html')
        print_success("Файл: график_сахара.html")

        # Размер HTML файла
        file_size = os.path.getsize('график_сахара.html') / 1024
        print_info(f"Размер: {file_size:.1f} КБ")

        # Создание директории bot если её нет
        if not os.path.exists(BOT_DIR):
            os.makedirs(BOT_DIR)
            print_success(f"Создана директория: {BOT_DIR}/")

        # Сохранение PNG для бота
        try:
            fig.write_image(BOT_GRAPH_FILE, width=1200, height=600, scale=2)
            print_success(f"Файл для бота: {BOT_GRAPH_FILE}")

            # Размер PNG файла
            png_size = os.path.getsize(BOT_GRAPH_FILE) / 1024
            print_info(f"Размер PNG: {png_size:.1f} КБ")
        except Exception as e:
            print_error(f"Не удалось сохранить PNG: {type(e).__name__}")
            print_info("Установите kaleido: pip install kaleido")
            print_info("HTML график сохранен успешно")
            # Не считаем это критической ошибкой

        return True

    except Exception as e:
        print_error(f"Ошибка сохранения: {type(e).__name__}")
        print_info(str(e))
        return False

def main():
    """Основная функция"""
    print_header()

    # Загрузка
    df = load_data()
    if df is None:
        print_module_result(False, "ПОСТРОЕНИЕ ГРАФИКА")
        sys.exit(1)

    # Создание
    fig = create_graph(df)
    if fig is None:
        print_module_result(False, "ПОСТРОЕНИЕ ГРАФИКА")
        sys.exit(1)

    # Сохранение
    success = save_graph(fig)
    if not success:
        print_module_result(False, "ПОСТРОЕНИЕ ГРАФИКА")
        sys.exit(1)

    print_module_result(True, "ПОСТРОЕНИЕ ГРАФИКА")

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
