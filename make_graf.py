"""
Программа для построения графика
Обновлено: кнопки фильтрации, референсная линия на 6, без интерполяции пропусков
"""
import plotly.graph_objects as go
import pandas as pd
import json
import os
import sys
from datetime import datetime, timedelta

DATA_FILE = 'data.json'
BOT_DIR = 'bot'
BOT_GRAPH_FILE = os.path.join(BOT_DIR, 'graf.png')
BASE_OFFSET = 0


def print_header():
    """Выводит заголовок модуля"""
    print("\n" + "╔" + "═" * 58 + "╗")
    print("║" + " " * 10 + "📈 МОДУЛЬ ПОСТРОЕНИЯ ГРАФИКА" + " " * 20 + "║")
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

        # Сортируем по времени
        df = df.sort_values('Дата Время').reset_index(drop=True)

        print_success(f"Записей: {len(df)}")
        print_info(f"Обновлено: {data.get('updated', 'N/A')}")

        return df

    except Exception as e:
        print_error(f"Ошибка загрузки: {type(e).__name__}")
        print_info(str(e))
        return None

def load_offset():
    """Загружает значение смещения из файла статистики"""
    try:
        stats_file = 'статистика.json'
        if not os.path.exists(stats_file):
            print_info(f"Файл {stats_file} не найден, используется значение по умолчанию")
            return BASE_OFFSET  # Значение по умолчанию
        
        with open(stats_file, 'r', encoding='utf-8') as f:
            stats = json.load(f)
        
        offset = stats['all_time']['comparison_mean_diff']
        print_info(f"Смещение из статистики: {offset:.2f}")
        return offset   
    
    except Exception as e:
        print_error(f"Ошибка загрузки статистики: {type(e).__name__}")
        return 2.0  # Значение по умолчанию при ошибке

def create_graph(df):
    """Создает интерактивный график с кнопками фильтрации"""
    try:
        print_step(2, "Создание графика")

        fig = go.Figure()

        # Референсная линия на уровне 6 (тонкая пунктирная)
        print_info("Добавление референсной линии на 6...")
        fig.add_hline(
            y=6,
            line_dash="dash",
            line_color="green",
            line_width=1,
            annotation_text="6.0",
            annotation_position="left",
            annotation_font_size=10,
            annotation_font_color="green"
        )

        print_info("Добавление референсной линии на 3,9...")
        fig.add_hline(
            y=3.9,
            line_dash="dash",
            line_color="green",
            line_width=1,
            annotation_text="3.9",
            annotation_position="left",
            annotation_font_size=10,
            annotation_font_color="green"
        )

        print_info("Добавление референсной линии на 10...")
        fig.add_hline(
            y=10,
            line_dash="dash",
            line_color="red",
            line_width=1,
            annotation_text="10",
            annotation_position="left",
            annotation_font_size=10,
            annotation_font_color="red"
        )

        print_success("Референсные линии добавлены")

        # Сахар (AccuCheck) - только реальные точки
        print_info("Обработка 'Сахар (AccuCheck)'...")
        df_accu = df[df['Сахар (AccuCheck)'].notna()].copy()
        
        if len(df_accu) > 0:
            # Находим последнюю точку с данными
            last_accu_time = df_accu['Дата Время'].max()
            
            # Смещение графика AccuCheck вниз на среднее отклонение
            offset = load_offset()
            df_accu['Сахар (AccuCheck)'] = df_accu['Сахар (AccuCheck)']

            fig.add_trace(go.Scatter(
                x=df_accu['Дата Время'],
                y=df_accu['Сахар (AccuCheck)'],
                mode='lines+markers',
                name='Сахар (AccuCheck)',
                line=dict(
                    color='#1f77b4', 
                    width=3, 
                    shape='spline',
                    smoothing=1.3
                ),
                marker=dict(size=6, symbol='circle', color='#1f77b4'),
                connectgaps=True  # Соединяем линией только существующие точки
            ))

            df_accu['Сахар (AccuCheck)'] = df_accu['Сахар (AccuCheck)'] - offset

            fig.add_trace(go.Scatter(
                x=df_accu['Дата Время'],
                y=df_accu['Сахар (AccuCheck)'],
                mode='lines+markers',
                name='Сахар (AccuCheck) смещенный',
                line=dict(
                    color='#1f77b4', 
                    width=3, 
                    shape='spline',
                    smoothing=1.3
                ),
                marker=dict(size=6, symbol='circle', color='#1f77b4'),
                connectgaps=True,
                visible=False  # Скрыт по умолчанию
            ))

            print_success(f"Линия 'Сахар (AccuCheck)' добавлена ({len(df_accu)} точек)")
            print_info(f"Последняя точка: {last_accu_time.strftime('%d.%m.%Y %H:%M')}")

        # Сахар (Больничный) - только реальные точки
        df_hospital = df[df['Сахар (Больничный)'].notna()].copy()
        if len(df_hospital) > 0:
            print_info(f"Обработка 'Сахар (Больничный)' ({len(df_hospital)} точек)...")

            fig.add_trace(go.Scatter(
                x=df_hospital['Дата Время'],
                y=df_hospital['Сахар (Больничный)'],
                mode='lines+markers',
                name='Сахар (Больничный)',
                line=dict(
                    color='#ff7f0e', 
                    width=3, 
                    shape='spline',
                    smoothing=1.3
                ),
                marker=dict(size=6, symbol='circle', color='#ff7f0e'),
                connectgaps=True
            ))
            print_success("Линия 'Сахар (Больничный)' добавлена")

        # Уколото, единиц - КРАСНЫЕ КВАДРАТЫ
        print_info("Обработка 'Уколото, единиц'...")
        df_insulin = df.copy()
        df_insulin['Уколото, единиц'] = pd.to_numeric(df_insulin['Уколото, единиц'], errors='coerce')
        df_insulin = df_insulin[df_insulin['Уколото, единиц'] > 0]

        if len(df_insulin) > 0:
            fig.add_trace(go.Scatter(
                x=df_insulin['Дата Время'],
                y=df_insulin['Уколото, единиц'],
                mode='markers+text',
                name='Уколото, единиц',
                marker=dict(size=12, symbol='square', color='#d62728', line=dict(width=1, color='white')),
                text=df_insulin['Уколото, единиц'],
                textposition='top center',
                textfont=dict(size=10, color='#d62728')
            ))
            print_success(f"Маркеры 'Уколото, единиц' добавлены (красные квадраты, {len(df_insulin)} шт)")

        # Съедено, ХЕ - ЗЕЛЁНЫЕ ТРЕУГОЛЬНИКИ
        print_info("Обработка 'Съедено, ХЕ'...")
        df_xe = df.copy()
        df_xe['Съедено, ХЕ'] = pd.to_numeric(df_xe['Съедено, ХЕ'], errors='coerce')
        df_xe = df_xe[df_xe['Съедено, ХЕ'] > 0]

        if len(df_xe) > 0:
            fig.add_trace(go.Scatter(
                x=df_xe['Дата Время'],
                y=df_xe['Съедено, ХЕ'],
                mode='markers+text',
                name='Съедено, ХЕ',
                marker=dict(size=12, symbol='triangle-up', color='#2ca02c', line=dict(width=1, color='white')),
                text=df_xe['Съедено, ХЕ'],
                textposition='top center',
                textfont=dict(size=10, color='#2ca02c')
            ))
            print_success(f"Маркеры 'Съедено, ХЕ' добавлены (зелёные треугольники, {len(df_xe)} шт)")

        # Кнопки для выбора периода
        print_info("Добавление кнопок фильтрации...")
        
        # Находим максимальную дату в данных
        max_date = df['Дата Время'].max()
        
        # Создаем диапазоны для фильтрации
        date_24h = max_date - timedelta(hours=24)
        date_48h = max_date - timedelta(hours=48)
        min_date = df['Дата Время'].min()
        
        fig.update_xaxes(
            rangeselector=dict(
                buttons=list([
                    dict(
                        count=24,
                        label="24 часа",
                        step="hour",
                        stepmode="backward"
                    ),
                    dict(
                        count=48,
                        label="48 часов",
                        step="hour",
                        stepmode="backward"
                    ),
                    dict(
                        label="Все",
                        step="all"
                    )
                ]),
                bgcolor="#f0f0f0",
                activecolor="#1f77b4",
                font=dict(size=11),
                x=0,
                xanchor="left",
                y=1.15,
                yanchor="top"
            )
        )
        print_success("Кнопки фильтрации добавлены")

        # Настройки графика
        fig.update_layout(
            title=dict(
                text='Мониторинг уровня сахаров, инсулина и питания',
                font=dict(size=20, color='#2c3e50'),
                x=0.5,
                xanchor='center'
            ),
            xaxis=dict(
                title=dict(
                    text='Дата и время',
                    font=dict(size=14)
                ),
                tickformat='%d.%m.%Y %H:%M',
                showgrid=True,
                gridcolor='#ecf0f1',
                gridwidth=1,
                range=[min_date, max_date]  # Показываем все данные по умолчанию
            ),
            yaxis=dict(
                title=dict(
                    text='Значения',
                    font=dict(size=14)
                ),
                side='left',
                showgrid=True,
                gridcolor='#ecf0f1',
                gridwidth=1
            ),
            hovermode='x unified',
            height=650,
            width=1350,
            template='plotly_white',
            showlegend=True,
            legend=dict(
                orientation='h',
                yanchor='bottom',
                y=1.02,
                xanchor='right',
                x=1,
                font=dict(size=12)
            ),
            plot_bgcolor='white',
            paper_bgcolor='white',
            margin=dict(t=120)  # Увеличиваем верхний отступ для кнопок
        )

        print_success("Настройки графика применены")
        print_info("График строится только по реальным данным (без интерполяции пропусков)")

        return fig

    except Exception as e:
        print_error(f"Ошибка создания графика: {type(e).__name__}")
        print_info(str(e))
        import traceback
        traceback.print_exc()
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
            fig.write_image(BOT_GRAPH_FILE, width=1400, height=650, scale=2)
            print_success(f"Файл для бота: {BOT_GRAPH_FILE}")

            # Размер PNG файла
            png_size = os.path.getsize(BOT_GRAPH_FILE) / 1024
            print_info(f"Размер PNG: {png_size:.1f} КБ")

        except Exception as e:
            print_error(f"Не удалось сохранить PNG: {type(e).__name__}")
            print_info(str(e))
            print_info("")
            print_info("Установите одну из библиотек:")
            print_info("  1. pip install kaleido")
            print_info("  2. apt install chromium-browser && pip install html2image")
            print_info("  3. pip install playwright && playwright install chromium")
            print_info("")
            print_info("HTML график сохранен успешно")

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
        import traceback
        traceback.print_exc()
        sys.exit(1)
