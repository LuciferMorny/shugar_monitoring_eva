import plotly.graph_objects as go
import pandas as pd

# Данные с исправленными датами
data = {
    'Дата Время': [
        '10.01.2026 13:06:00', '10.01.2026 13:40:00', '10.01.2026 16:22:00',
        '10.01.2026 16:50:00', '10.01.2026 17:22:00', '10.01.2026 17:51:00',
        '10.01.2026 18:26:00', '10.01.2026 19:12:00', '10.01.2026 19:47:00',
        '10.01.2026 20:32:00', '10.01.2026 21:01:00', '10.01.2026 22:15:00',
        '11.01.2026 0:03:00', '11.01.2026 4:52:00', '11.01.2026 6:26:00',
        '11.01.2026 8:49:00', '11.01.2026 9:42:00', '11.01.2026 10:20:00',
        '11.01.2026 23:00:00'
    ],
    'Сахар (AccuCheck)': [18.9, 18, 16.5, 15.2, 12.5, 10.3, 13.9, 16.4, 15.8, 
                           15.4, 13.4, 11.8, 12.2, 12.9, 13.5, 13.2, 14.5, 14.7, 10],
    'Сахар (Больничный)': [None, None, None, None, None, None, None, 14, None, 
                            None, 12.4, None, None, None, 12, 12, None, None, None],
    'Уколото, единиц': [0, 0, 0, 3, 3, 0, 0, 5, 0, 0, 0, 0, 0, 0, 0, 4, 0, 0, 0],
    'Съедено, ХЕ': [0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0]
}

df = pd.DataFrame(data)
df['Дата Время'] = pd.to_datetime(df['Дата Время'], format='%d.%m.%Y %H:%M:%S')
df = df.sort_values('Дата Время')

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
    yaxis=dict(title='Сахар (ммоль/л)', side='left'),
    hovermode='x unified',
    height=600,
    template='plotly_white',
    showlegend=True,
    legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1)
)

fig.show()
