"""
Сборщик - добавляет заголовок и таблицы статистики в HTML график
Версия с полной статистикой по разделам
"""
import json
import os
import webbrowser
import sys
from bs4 import BeautifulSoup

HTML_FILE = 'график_сахара.html'
STATS_JSON_FILE = 'статистика.json'
OUTPUT_FILE = 'график_сахара.html'


def print_header():
    """Выводит заголовок модуля"""
    print("\n" + "╔" + "═" * 58 + "╗")
    print("║" + " " * 14 + "🔧 МОДУЛЬ СБОРКИ" + " " * 28 + "║")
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


def load_stats():
    """Загружает статистику из JSON"""
    try:
        print_step(1, "Загрузка статистики")

        if not os.path.exists(STATS_JSON_FILE):
            print_error(f"Файл {STATS_JSON_FILE} не найден!")
            print_info("Запустите сначала: calculate_stats.py")
            return None

        with open(STATS_JSON_FILE, 'r', encoding='utf-8') as f:
            stats = json.load(f)

        print_success(f"Статистика загружена: {STATS_JSON_FILE}")
        print_info(f"Создана: {stats.get('generated_at', 'N/A')}")

        return stats
    except Exception as e:
        print_error(f"Ошибка загрузки: {type(e).__name__}")
        print_info(str(e))
        return None


def format_value(value, precision=2):
    """Форматирует значение для отображения"""
    if value is None or (isinstance(value, str) and value == 'N/A'):
        return '—'
    if isinstance(value, (int, float)):
        return f"{value:.{precision}f}"
    return str(value)


def get_hover_styles():
    """Возвращает CSS стили для hover эффекта"""
    return """
    <style>
        .stats-table tbody tr {
            transition: background-color 0.2s ease;
        }

        .stats-table tbody tr:hover {
            background-color: #dee2e6 !important;
            cursor: pointer;
        }

        .stats-table tbody tr.highlight:hover {
            background-color: #b8d4c2 !important;
        }

        .section-header {
            background-color: #007bff !important;
            color: white !important;
            font-weight: bold !important;
            text-align: center !important;
        }

        .section-header:hover {
            background-color: #0056b3 !important;
        }
    </style>
    """


def create_main_stats_table(stats_all, stats_24h):
    """Создает таблицу основной статистики"""
    rows = [
        ('Среднее AccuCheck', stats_24h.get('accu_mean_interp'), stats_all.get('accu_mean_interp'), True),
        ('Среднее Больничный', stats_24h.get('hosp_mean_interp'), stats_all.get('hosp_mean_interp'), False),
        ('Отклонение AccuCheck-Больничный', stats_24h.get('comparison_mean_diff'), stats_all.get('comparison_mean_diff'), False),
        ('Медиана', stats_24h.get('accu_median_interp'), stats_all.get('accu_median_interp'), False),
        ('Минимум', stats_24h.get('accu_min'), stats_all.get('accu_min'), False),
        ('Максимум', stats_24h.get('accu_max'), stats_all.get('accu_max'), False),
        ('Период наблюдения (ч)', stats_24h.get('period_hours'), stats_all.get('period_hours'), False),
    ]

    table_html = """<div style="margin-top: 30px; margin-bottom: 30px;">
        <h3 style="text-align: center; font-family: Arial, sans-serif; font-size: 20px; font-weight: bold; color: #333; margin-bottom: 15px;">Основная статистика</h3>
        <table class="stats-table" style="width: 100%; max-width: 600px; border-collapse: collapse; font-family: Arial, sans-serif; font-size: 14px; margin: 0 auto; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
            <thead><tr style="background-color: #f8f9fa;">
                    <th style="padding: 12px; text-align: left; border: 1px solid #dee2e6; font-weight: bold;">Параметр</th>
                    <th style="padding: 12px; text-align: center; border: 1px solid #dee2e6; font-weight: bold;">За 24 часа</th>
                    <th style="padding: 12px; text-align: center; border: 1px solid #dee2e6; font-weight: bold;">За всё время</th>
                </tr></thead><tbody>"""

    for i, (param, val_24h, val_all, highlight) in enumerate(rows):
        bg_color = "#d4edda" if highlight else ("#ffffff" if i % 2 == 0 else "#f8f9fa")
        row_class = 'class="highlight"' if highlight else ''
        table_html += f"""<tr {row_class} style="background-color: {bg_color};">
                    <td style="padding: 10px; border: 1px solid #dee2e6;">{param}</td>
                    <td style="padding: 10px; text-align: center; border: 1px solid #dee2e6;">{format_value(val_24h)}</td>
                    <td style="padding: 10px; text-align: center; border: 1px solid #dee2e6;">{format_value(val_all)}</td>
                </tr>"""

    table_html += "</tbody></table></div>"
    return table_html


def create_full_stats_table(stats_all, stats_24h):
    """Создает таблицу полной статистики с разделами"""

    # Разделы с параметрами
    sections = [
        {
            'title': '📊 САХАР (AccuCheck)',
            'rows': [
                ('Среднее (интерполяция 5мин)', stats_24h.get('accu_mean_interp'), stats_all.get('accu_mean_interp')),
                ('Среднее (простое)', stats_24h.get('accu_mean_simple'), stats_all.get('accu_mean_simple')),
                ('Медиана', stats_24h.get('accu_median_interp'), stats_all.get('accu_median_interp')),
                ('Минимум', stats_24h.get('accu_min'), stats_all.get('accu_min')),
                ('Максимум', stats_24h.get('accu_max'), stats_all.get('accu_max')),
                ('Диапазон (макс-мин)', stats_24h.get('accu_range'), stats_all.get('accu_range')),
                ('Стд. отклонение', stats_24h.get('accu_std'), stats_all.get('accu_std')),
                ('Коэф. вариации (%)', stats_24h.get('accu_cv'), stats_all.get('accu_cv')),
                ('Время в диапазоне 3.9-10.0 (%)', stats_24h.get('accu_time_in_range'), stats_all.get('accu_time_in_range')),
                ('Время выше 10.0 (%)', stats_24h.get('accu_time_above_range'), stats_all.get('accu_time_above_range')),
                ('Время ниже 3.9 (%)', stats_24h.get('accu_time_below_range'), stats_all.get('accu_time_below_range')),
            ]
        },
        {
            'title': '🏥 САХАР (Больничный)',
            'rows': [
                ('Среднее (интерполяция 5мин)', stats_24h.get('hosp_mean_interp'), stats_all.get('hosp_mean_interp')),
                ('Среднее (простое)', stats_24h.get('hosp_mean_simple'), stats_all.get('hosp_mean_simple')),
                ('Медиана', stats_24h.get('hosp_median_interp'), stats_all.get('hosp_median_interp')),
                ('Минимум', stats_24h.get('hosp_min'), stats_all.get('hosp_min')),
                ('Максимум', stats_24h.get('hosp_max'), stats_all.get('hosp_max')),
                ('Количество измерений', stats_24h.get('hosp_count'), stats_all.get('hosp_count')),
            ]
        },
        {
            'title': '🔍 СРАВНЕНИЕ AccuCheck и Больничный',
            'rows': [
                ('Среднее отклонение', stats_24h.get('comparison_mean_diff'), stats_all.get('comparison_mean_diff')),
                ('Среднее абс. отклонение', stats_24h.get('comparison_mean_abs_diff'), stats_all.get('comparison_mean_abs_diff')),
                ('Макс. отклонение', stats_24h.get('comparison_max_diff'), stats_all.get('comparison_max_diff')),
                ('Стд. откл. разницы', stats_24h.get('comparison_std_diff'), stats_all.get('comparison_std_diff')),
                ('Корреляция', stats_24h.get('comparison_correlation'), stats_all.get('comparison_correlation')),
                ('Количество сравнений', stats_24h.get('comparison_count'), stats_all.get('comparison_count')),
            ]
        },
        {
            'title': '📅 ПЕРИОД НАБЛЮДЕНИЯ',
            'rows': [
                ('Начало', stats_24h.get('period_start'), stats_all.get('period_start')),
                ('Конец', stats_24h.get('period_end'), stats_all.get('period_end')),
                ('Длительность (часы)', stats_24h.get('period_hours'), stats_all.get('period_hours')),
                ('Всего измерений', stats_24h.get('total_measurements'), stats_all.get('total_measurements')),
                ('Измерений AccuCheck', stats_24h.get('accu_measurements'), stats_all.get('accu_measurements')),
            ]
        },
        {
            'title': '💉 ИНСУЛИН',
            'rows': [
                ('Всего единиц', stats_24h.get('insulin_total'), stats_all.get('insulin_total')),
                ('Количество уколов', stats_24h.get('insulin_injections'), stats_all.get('insulin_injections')),
                ('Средняя доза', stats_24h.get('insulin_avg_dose'), stats_all.get('insulin_avg_dose')),
                ('Макс. доза', stats_24h.get('insulin_max_dose'), stats_all.get('insulin_max_dose')),
            ]
        },
        {
            'title': '🍽️ ХЛЕБНЫЕ ЕДИНИЦЫ (ХЕ)',
            'rows': [
                ('Всего ХЕ', stats_24h.get('xe_total'), stats_all.get('xe_total')),
                ('Приемов пищи', stats_24h.get('xe_meals'), stats_all.get('xe_meals')),
                ('Среднее за прием', stats_24h.get('xe_avg_meal'), stats_all.get('xe_avg_meal')),
            ]
        },
        {
            'title': '📈 ВАРИАБЕЛЬНОСТЬ',
            'rows': [
                ('MAGE (упрощенный)', stats_24h.get('mage_simplified'), stats_all.get('mage_simplified')),
            ]
        },
    ]

    # Начало таблицы
    table_html = """<div style="margin-top: 40px; margin-bottom: 30px;">
        <h3 style="text-align: center; font-family: Arial, sans-serif; font-size: 20px; font-weight: bold; color: #333; margin-bottom: 15px;">Полная статистика</h3>
        <table class="stats-table" style="width: 100%; max-width: 900px; border-collapse: collapse; font-family: Arial, sans-serif; font-size: 13px; margin: 0 auto; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
            <thead><tr style="background-color: #e9ecef;">
                    <th style="padding: 10px; text-align: left; border: 1px solid #dee2e6; font-weight: bold;">Параметр</th>
                    <th style="padding: 10px; text-align: center; border: 1px solid #dee2e6; font-weight: bold;">За 24 часа</th>
                    <th style="padding: 10px; text-align: center; border: 1px solid #dee2e6; font-weight: bold;">За всё время</th>
                </tr></thead><tbody>"""

    # Добавляем разделы
    for section in sections:
        # Заголовок раздела
        table_html += f"""<tr class="section-header">
                    <td colspan="3" style="padding: 10px; border: 1px solid #dee2e6; background-color: #007bff; color: white; font-weight: bold; text-align: center;">{section['title']}</td>
                </tr>"""

        # Строки раздела
        for i, (param, val_24h, val_all) in enumerate(section['rows']):
            bg_color = "#ffffff" if i % 2 == 0 else "#f8f9fa"

            # Определяем формат (для дат и текста - без дробной части)
            if isinstance(val_24h, str) or isinstance(val_all, str):
                formatted_24h = format_value(val_24h, 0) if val_24h else '—'
                formatted_all = format_value(val_all, 0) if val_all else '—'
            else:
                formatted_24h = format_value(val_24h)
                formatted_all = format_value(val_all)

            table_html += f"""<tr style="background-color: {bg_color};">
                    <td style="padding: 8px; border: 1px solid #dee2e6; font-size: 12px;">{param}</td>
                    <td style="padding: 8px; text-align: center; border: 1px solid #dee2e6;">{formatted_24h}</td>
                    <td style="padding: 8px; text-align: center; border: 1px solid #dee2e6;">{formatted_all}</td>
                </tr>"""

    table_html += "</tbody></table></div>"
    return table_html


def modify_html(html_content, stats):
    """Модифицирует HTML"""
    try:
        print_step(2, "Модификация HTML")

        soup = BeautifulSoup(html_content, 'html.parser')
        body = soup.find('body')

        if not body:
            print_error("Не найден тег <body>")
            return html_content

        # Стили
        hover_styles = get_hover_styles()
        style_soup = BeautifulSoup(hover_styles, 'html.parser')
        body.insert(0, style_soup)
        print_success("CSS стили добавлены")

        # Заголовок
        header_html = '<div style="text-align: center; padding: 20px 0 10px 0;"><h2 style="margin: 0; font-family: Arial, sans-serif; font-size: 24px; font-weight: bold; color: #333;">Пуртова Ева</h2></div>'
        header_soup = BeautifulSoup(header_html, 'html.parser')
        body.insert(1, header_soup)
        print_success("Заголовок добавлен")

        # Панель управления графиком справа
        control_panel_script = """
        <div style="position: fixed; right: 20px; top: 150px; background: white; padding: 15px; border: 2px solid #dee2e6; border-radius: 8px; box-shadow: 0 4px 8px rgba(0,0,0,0.2); z-index: 1000; min-width: 180px;">
            
            <!-- Заголовок -->
            <h4 style="margin: 0 0 15px 0; font-size: 15px; font-weight: bold; text-align: center; color: #333;">⚙️ Управление</h4>
            
            <!-- Кнопки фильтрации времени -->
            <div style="margin-bottom: 15px; padding-bottom: 15px; border-bottom: 2px solid #dee2e6;">
                <p style="margin: 0 0 8px 0; font-size: 12px; font-weight: bold; color: #666;">Период:</p>
                <button onclick="filterTime(24)" style="width: 30%; padding: 5px; margin-bottom: 5px; font-size: 12px; font-weight: bold; background-color: #28a745; color: white; border: none; border-radius: 5px; cursor: pointer; box-shadow: 0 2px 4px rgba(0,0,0,0.2);">📅 24 часа</button>
                <button onclick="filterTime(48)" style="width: 30%; padding: 5px; margin-bottom: 5px; font-size: 12px; font-weight: bold; background-color: #17a2b8; color: white; border: none; border-radius: 5px; cursor: pointer; box-shadow: 0 2px 4px rgba(0,0,0,0.2);">📅 48 часов</button>
                <button onclick="filterTime(0)" style="width: 30%; padding: 5px; font-size: 12px; font-weight: bold; background-color: #6c757d; color: white; border: none; border-radius: 5px; cursor: pointer; box-shadow: 0 2px 4px rgba(0,0,0,0.2);">📊 Всё</button>
            </div>
            
            <!-- Чекбоксы видимости -->
            <div>
                <p style="margin: 0 0 8px 0; font-size: 12px; font-weight: bold; color: #666;">Видимость:</p>
                <label style="display: block; cursor: pointer; font-size: 13px; margin-bottom: 5px;">
                    <input type="checkbox" checked onchange="toggleTrace(0, this.checked)" style="margin-right: 5px;">
                    Libra
                </label>    
                <label style="display: block; cursor: pointer; font-size: 13px; margin-bottom: 5px;">
                    <input type="checkbox" checked onchange="toggleTrace(2, this.checked)" style="margin-right: 5px;">
                    Глюкометр
                </label>
                <label style="display: block; cursor: pointer; font-size: 13px; margin-bottom: 5px;">
                    <input type="checkbox" checked onchange="toggleTrace(3, this.checked)" style="margin-right: 5px;">
                    Инсулин
                </label>
                <label style="display: block; cursor: pointer; font-size: 13px;">
                    <input type="checkbox" checked onchange="toggleTrace(4, this.checked)" style="margin-right: 5px;">
                    ХЕ
                </label>
            </div>
        </div>

        <script>
        // Фильтрация по времени
        function filterTime(hours) {
            const plotDiv = document.querySelector('.plotly-graph-div');
            if (!plotDiv) return;
            
            if (hours === 0) {
                Plotly.relayout(plotDiv, {'xaxis.autorange': true});
            } else {
                const now = new Date();
                const past = new Date(now.getTime() - hours * 60 * 60 * 1000);
                Plotly.relayout(plotDiv, {
                    'xaxis.range': [past, now]
                });
            }
        }

        // Переключение видимости графиков
        function toggleTrace(traceIndex, visible) {
            const plotDiv = document.querySelector('.plotly-graph-div');
            if (!plotDiv) return;
            Plotly.restyle(plotDiv, {visible: visible}, [traceIndex]);
        }
        </script>
        """
        control_soup = BeautifulSoup(control_panel_script, 'html.parser')
        body.append(control_soup)
        print_success("Панель управления графиком добавлена")



        # Таблицы
        stats_all = stats.get('all_time', {})
        stats_24h = stats.get('last_24h', {})

        if 'error' not in stats_24h:
            # Основная статистика
            main_table_html = create_main_stats_table(stats_all, stats_24h)
            body.append(BeautifulSoup(main_table_html, 'html.parser'))
            print_success("Основная статистика добавлена (7 параметров)")

            # Полная статистика
            full_table_html = create_full_stats_table(stats_all, stats_24h)
            body.append(BeautifulSoup(full_table_html, 'html.parser'))
            print_success("Полная статистика добавлена (7 разделов, 36 параметров)")
        else:
            print_info("Таблица за 24 часа пропущена (недостаточно данных)")

        return str(soup)

    except Exception as e:
        print_error(f"Ошибка модификации: {type(e).__name__}")
        print_info(str(e))
        return html_content


def open_in_browser(filepath):
    """Открывает HTML в браузере"""
    try:
        print_step(4, "Открытие в браузере")

        abs_path = os.path.abspath(filepath)
        webbrowser.open('file://' + abs_path, new=2)

        print_success("График открыт в браузере!")
        return True
    except Exception as e:
        print_info(f"Не удалось открыть автоматически: {type(e).__name__}")
        print_info(f"Откройте вручную: {filepath}")
        return False


def main():
    """Основная функция"""
    print_header()

    # Проверка HTML
    if not os.path.exists(HTML_FILE):
        print_error(f"Файл {HTML_FILE} не найден!")
        print_info("Запустите сначала: make_graf.py")
        print_module_result(False, "СБОРКА")
        sys.exit(1)

    # Загрузка статистики
    stats = load_stats()
    if stats is None:
        print_module_result(False, "СБОРКА")
        sys.exit(1)

    # Чтение HTML
    try:
        print_step(2, "Чтение HTML файла")
        with open(HTML_FILE, 'r', encoding='utf-8') as f:
            html_content = f.read()
        file_size = len(html_content) / 1024
        print_success(f"Прочитано: {file_size:.1f} КБ")
    except Exception as e:
        print_error(f"Ошибка чтения: {type(e).__name__}")
        print_module_result(False, "СБОРКА")
        sys.exit(1)

    # Модификация
    modified_html = modify_html(html_content, stats)

    # Сохранение
    try:
        print_step(3, "Сохранение результата")
        with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
            f.write(modified_html)
        new_size = len(modified_html) / 1024
        print_success(f"Сохранено: {OUTPUT_FILE} ({new_size:.1f} КБ)")
    except Exception as e:
        print_error(f"Ошибка сохранения: {type(e).__name__}")
        print_module_result(False, "СБОРКА")
        sys.exit(1)

    # Открытие
    open_in_browser(OUTPUT_FILE)

    print_module_result(True, "СБОРКА")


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
