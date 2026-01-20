"""
Программа для построения графика
Читает данные из data.json
"""
import plotly.graph_objects as go
import pandas as pd
import json
import os

DATA_FILE = 'data.json'


def load_data():
    """
    Загружает данные из JSON файла
    """
    if not os.path.exists(DATA_FILE):
        print(f"❌ Файл {DATA_FILE} не найден!")
        print("   Сначала запустите: python read_and_update.py")
        return None

    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)

        print(f"✅ Загружены данные от: {data['updated']}")
        print(f"   Количество записей: {len(data['records'])}")

        # Преобразуем в DataFrame
        records = data['records']

        df = pd.DataFrame({
            'Дата Время': [r['datetime'] for r in records],
            'Сахар (AccuCheck)': [r['sugar_accu'] for r in records],
            'Сахар (Больничный)': [r['sugar_hospital'] for r in records],
            'Уколото, единиц': [r['insulin'] for r in records],
            'Съедено, ХЕ': [r['xe'] for r in records]
        })

        # Преобразуем дату
        df['Дата Время'] = pd.to_datetime(df['Дата Время'], format='%d.%m.%Y %H:%M:%S')

        return df

    except Exception as e:
        print(f"❌ Ошибка при чтении данных: {e}")
        import traceback
        traceback.print_exc()
        return None


def create_graph(df):
    """
    Создает график
    """
    print("\n" + "="*60)
    print("ПОСТРОЕНИЕ ГРАФИКА")
    print("="*60)

    # Выводим статистику для проверки
    print("\n📊 Статистика по Сахар (AccuCheck):")
    stats = df['Сахар (AccuCheck)'].describe()
    print(f"   Среднее: {stats['mean']:.1f}")
    print(f"   Минимум: {stats['min']:.1f}")
    print(f"   Максимум: {stats['max']:.1f}")

    fig = go.Figure()

    # Сахар (AccuCheck) - синяя линия
    fig.add_trace(go.Scatter(
        x=df['Дата Время'],
        y=df['Сахар (AccuCheck)'],
        mode='lines+markers',
        name='Сахар (AccuCheck)',
        line=dict(color='#1f77b4', width=2, shape='spline'),
        marker=dict(size=8, symbol='circle')
    ))

    # Сахар (Больничный) - оранжевая линия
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

    # Уколото, единиц - зеленая линия
    fig.add_trace(go.Scatter(
        x=df['Дата Время'],
        y=df['Уколото, единиц'],
        mode='lines+markers',
        name='Уколото, единиц',
        line=dict(color='#2ca02c', width=2, shape='spline'),
        marker=dict(size=8, symbol='circle')
    ))

    # Съедено, ХЕ - красная линия
    fig.add_trace(go.Scatter(
        x=df['Дата Время'],
        y=df['Съедено, ХЕ'],
        mode='lines+markers',
        name='Съедено, ХЕ',
        line=dict(color='#d62728', width=2, shape='spline'),
        marker=dict(size=8, symbol='circle')
    ))

    # Настройки графика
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
        height=600,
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

    return fig


def main():
    """
    Основная функция
    """
    print("\n" + "="*60)
    print("СОЗДАНИЕ ГРАФИКА МОНИТОРИНГА САХАРА")
    print("="*60 + "\n")

    # Загружаем данные
    df = load_data()
    if df is None:
        return

    # Создаем график
    fig = create_graph(df)

    # Показываем и сохраняем
    fig.show()
    fig.write_html('график_сахара.html')

    print("\n" + "="*60)
    print("✅ ГРАФИК СОЗДАН!")
    print("="*60)
    print("📁 Сохранен в: график_сахара.html")
    print("="*60 + "\n")


if __name__ == '__main__':
    main()
