"""
Расчет статистики по данным мониторинга сахара
Обновлено с обработкой пустых значений и ошибок
"""
import pandas as pd
import numpy as np
import json
import os
import sys
from datetime import datetime, timedelta
from scipy import interpolate

DATA_FILE = 'data.json'
STATS_JSON_FILE = 'статистика.json'


def print_header():
    """Выводит заголовок модуля"""
    print("\n" + "╔" + "═" * 58 + "╗")
    print("║" + " " * 10 + "📊 МОДУЛЬ РАСЧЕТА СТАТИСТИКИ" + " " * 20 + "║")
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


def safe_float(value):
    """Безопасная конвертация в float"""
    if value is None or value == '' or value == 'None':
        return np.nan
    try:
        return float(value)
    except (ValueError, TypeError):
        return np.nan


def load_data():
    """Загружает данные из JSON файла с обработкой пустых значений"""
    try:
        print_step(1, "Загрузка данных")

        if not os.path.exists(DATA_FILE):
            print_error(f"Файл {DATA_FILE} не найден!")
            print_info("Запустите сначала: read_and_update.py")
            return None

        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)

        print_success(f"Файл прочитан: {DATA_FILE}")

        records = data['records']

        # Создаем DataFrame с явной обработкой пустых значений
        df = pd.DataFrame({
            'Дата Время': [r['datetime'] for r in records],
            'Сахар (AccuCheck)': [safe_float(r.get('sugar_accu')) for r in records],
            'Сахар (Больничный)': [safe_float(r.get('sugar_hospital')) for r in records],
            'Уколото, единиц': [safe_float(r.get('insulin')) for r in records],
            'Съедено, ХЕ': [safe_float(r.get('xe')) for r in records]
        })

        # Конвертируем дату
        df['Дата Время'] = pd.to_datetime(df['Дата Время'], format='%d.%m.%Y %H:%M:%S')

        # Заменяем 0 на NaN для числовых колонок (опционально)
        # df.loc[df['Уколото, единиц'] == 0, 'Уколото, единиц'] = np.nan
        # df.loc[df['Съедено, ХЕ'] == 0, 'Съедено, ХЕ'] = np.nan

        print_success(f"Записей загружено: {len(df)}")

        # Статистика по заполненности
        accu_count = df['Сахар (AccuCheck)'].notna().sum()
        hosp_count = df['Сахар (Больничный)'].notna().sum()
        insulin_count = (df['Уколото, единиц'].notna() & (df['Уколото, единиц'] > 0)).sum()
        xe_count = (df['Съедено, ХЕ'].notna() & (df['Съедено, ХЕ'] > 0)).sum()

        print_info(f"AccuCheck: {accu_count}, Больничный: {hosp_count}, Инсулин: {insulin_count}, ХЕ: {xe_count}")
        print_info(f"Обновлено: {data.get('updated', 'N/A')}")

        return df

    except Exception as e:
        print_error(f"Ошибка загрузки: {type(e).__name__}")
        print_info(str(e))
        import traceback
        traceback.print_exc()
        return None


def interpolate_series(df, column, interval_minutes=5):
    """Интерполирует временной ряд"""
    try:
        df_clean = df[df[column].notna()].copy()

        if len(df_clean) < 2:
            return None

        start_time = df_clean['Дата Время'].min()
        end_time = df_clean['Дата Время'].max()

        time_range = pd.date_range(start=start_time, end=end_time, freq=f'{interval_minutes}min')

        time_numeric = (df_clean['Дата Время'] - start_time).dt.total_seconds()
        values = df_clean[column].values

        interpolator = interpolate.interp1d(
            time_numeric,
            values,
            kind='cubic',
            fill_value='extrapolate',
            bounds_error=False
        )

        time_range_numeric = (time_range - start_time).total_seconds()
        interpolated_values = interpolator(time_range_numeric)

        # Ограничиваем значения разумными пределами
        interpolated_values = np.clip(interpolated_values, values.min() * 0.5, values.max() * 1.5)

        return interpolated_values, time_range

    except Exception as e:
        print_info(f"Предупреждение при интерполяции {column}: {str(e)}")
        return None


def calculate_stats_for_period(df, period_name="all"):
    """Рассчитывает статистику для периода"""
    stats = {'period': period_name}

    try:
        # AccuCheck
        accu_clean = df[df['Сахар (AccuCheck)'].notna()].copy()

        if len(accu_clean) >= 2:
            interp_result = interpolate_series(df, 'Сахар (AccuCheck)', interval_minutes=5)

            if interp_result:
                interp_values, time_range = interp_result

                stats['accu_mean_simple'] = float(accu_clean['Сахар (AccuCheck)'].mean())
                stats['accu_mean_interp'] = float(np.mean(interp_values))
                stats['accu_median_interp'] = float(np.median(interp_values))
                stats['accu_std'] = float(np.std(interp_values))
                stats['accu_min'] = float(accu_clean['Сахар (AccuCheck)'].min())
                stats['accu_max'] = float(accu_clean['Сахар (AccuCheck)'].max())
                stats['accu_range'] = float(stats['accu_max'] - stats['accu_min'])
                stats['accu_cv'] = float((stats['accu_std'] / stats['accu_mean_interp']) * 100) if stats['accu_mean_interp'] > 0 else 0

                # Время в диапазоне
                in_range = np.sum((interp_values >= 3.9) & (interp_values <= 10.0))
                stats['accu_time_in_range'] = float((in_range / len(interp_values)) * 100)

                above_range = np.sum(interp_values > 10.0)
                stats['accu_time_above_range'] = float((above_range / len(interp_values)) * 100)

                below_range = np.sum(interp_values < 3.9)
                stats['accu_time_below_range'] = float((below_range / len(interp_values)) * 100)

                # MAGE (упрощенный)
                if len(accu_clean) >= 3:
                    diffs = accu_clean['Сахар (AccuCheck)'].diff().abs()
                    stats['mage_simplified'] = float(diffs.mean())
            else:
                # Если интерполяция не удалась, используем простые метрики
                stats['accu_mean_simple'] = float(accu_clean['Сахар (AccuCheck)'].mean())
                stats['accu_min'] = float(accu_clean['Сахар (AccuCheck)'].min())
                stats['accu_max'] = float(accu_clean['Сахар (AccuCheck)'].max())

        elif len(accu_clean) == 1:
            # Только одно измерение
            val = float(accu_clean['Сахар (AccuCheck)'].iloc[0])
            stats['accu_mean_simple'] = val
            stats['accu_min'] = val
            stats['accu_max'] = val

        # Больничный
        hosp_clean = df[df['Сахар (Больничный)'].notna()].copy()

        if len(hosp_clean) >= 2:
            interp_result = interpolate_series(df, 'Сахар (Больничный)', interval_minutes=5)

            if interp_result:
                interp_values, _ = interp_result

                stats['hosp_mean_simple'] = float(hosp_clean['Сахар (Больничный)'].mean())
                stats['hosp_mean_interp'] = float(np.mean(interp_values))
                stats['hosp_median_interp'] = float(np.median(interp_values))
                stats['hosp_min'] = float(hosp_clean['Сахар (Больничный)'].min())
                stats['hosp_max'] = float(hosp_clean['Сахар (Больничный)'].max())
                stats['hosp_count'] = int(len(hosp_clean))
            else:
                stats['hosp_mean_simple'] = float(hosp_clean['Сахар (Больничный)'].mean())
                stats['hosp_min'] = float(hosp_clean['Сахар (Больничный)'].min())
                stats['hosp_max'] = float(hosp_clean['Сахар (Больничный)'].max())
                stats['hosp_count'] = int(len(hosp_clean))

        elif len(hosp_clean) == 1:
            val = float(hosp_clean['Сахар (Больничный)'].iloc[0])
            stats['hosp_mean_simple'] = val
            stats['hosp_min'] = val
            stats['hosp_max'] = val
            stats['hosp_count'] = 1

        # Сравнение глюкометров
        both_present = df[(df['Сахар (AccuCheck)'].notna()) & (df['Сахар (Больничный)'].notna())].copy()

        if len(both_present) > 0:
            differences = both_present['Сахар (AccuCheck)'] - both_present['Сахар (Больничный)']
            abs_differences = np.abs(differences)

            stats['comparison_count'] = int(len(both_present))
            stats['comparison_mean_diff'] = float(differences.mean())
            stats['comparison_mean_abs_diff'] = float(abs_differences.mean())
            stats['comparison_max_diff'] = float(abs_differences.max())
            stats['comparison_std_diff'] = float(differences.std()) if len(both_present) > 1 else 0.0

            if len(both_present) >= 3:
                correlation = both_present['Сахар (AccuCheck)'].corr(both_present['Сахар (Больничный)'])
                if not np.isnan(correlation):
                    stats['comparison_correlation'] = float(correlation)

        # Общая информация о периоде
        if len(df) > 0:
            start_time = df['Дата Время'].min()
            end_time = df['Дата Время'].max()
            duration = (end_time - start_time).total_seconds() / 3600

            stats['period_start'] = start_time.strftime('%d.%m.%Y %H:%M')
            stats['period_end'] = end_time.strftime('%d.%m.%Y %H:%M')
            stats['period_hours'] = float(duration)
            stats['total_measurements'] = int(len(df))
            stats['accu_measurements'] = int(len(accu_clean))

        # Инсулин
        insulin_data = df[(df['Уколото, единиц'].notna()) & (df['Уколото, единиц'] > 0)].copy()

        if len(insulin_data) > 0:
            stats['insulin_total'] = float(insulin_data['Уколото, единиц'].sum())
            stats['insulin_injections'] = int(len(insulin_data))
            stats['insulin_avg_dose'] = float(insulin_data['Уколото, единиц'].mean())
            stats['insulin_max_dose'] = float(insulin_data['Уколото, единиц'].max())

        # ХЕ
        xe_data = df[(df['Съедено, ХЕ'].notna()) & (df['Съедено, ХЕ'] > 0)].copy()

        if len(xe_data) > 0:
            stats['xe_total'] = float(xe_data['Съедено, ХЕ'].sum())
            stats['xe_meals'] = int(len(xe_data))
            stats['xe_avg_meal'] = float(xe_data['Съедено, ХЕ'].mean())

    except Exception as e:
        print_error(f"Ошибка при расчете статистики для периода {period_name}: {str(e)}")
        import traceback
        traceback.print_exc()

    return stats


def calculate_comprehensive_stats(df):
    """Рассчитывает статистику за всё время и за 24 часа"""
    print_step(2, "Расчет статистики")

    # За всё время
    stats_all = calculate_stats_for_period(df, "all_time")
    print_success("За всё время: выполнено")

    # За 24 часа
    now = df['Дата Время'].max()
    last_24h = now - timedelta(hours=24)
    df_24h = df[df['Дата Время'] >= last_24h].copy()

    if len(df_24h) >= 1:  # Изменено с 2 на 1
        stats_24h = calculate_stats_for_period(df_24h, "last_24h")
        print_success("За 24 часа: выполнено")
    else:
        stats_24h = {'period': 'last_24h', 'error': 'Недостаточно данных'}
        print_info("За 24 часа: недостаточно данных")

    return {
        'generated_at': datetime.now().strftime('%d.%m.%Y %H:%M:%S'),
        'all_time': stats_all,
        'last_24h': stats_24h
    }


def format_stats_report(all_stats):
    """Форматирует отчет (упрощенная версия)"""
    report = []
    report.append("=" * 70)
    report.append("СТАТИСТИКА МОНИТОРИНГА УРОВНЯ САХАРА")
    report.append("=" * 70)
    report.append(f"Дата формирования: {all_stats['generated_at']}")
    report.append("")

    # Краткая статистика
    stats_all = all_stats.get('all_time', {})
    if 'accu_mean_simple' in stats_all:
        report.append(f"Среднее значение AccuCheck: {stats_all['accu_mean_simple']:.2f} ммоль/л")
    if 'accu_min' in stats_all and 'accu_max' in stats_all:
        report.append(f"Диапазон: {stats_all['accu_min']:.2f} - {stats_all['accu_max']:.2f} ммоль/л")

    return "\n".join(report)


def save_results(all_stats):
    """Сохраняет результаты"""
    try:
        print_step(3, "Сохранение результатов")

        # JSON
        with open(STATS_JSON_FILE, 'w', encoding='utf-8') as f:
            json.dump(all_stats, f, ensure_ascii=False, indent=2)

        print_success(f"JSON: {STATS_JSON_FILE}")

        # Статистика
        stats_all = all_stats['all_time']
        if 'accu_mean_simple' in stats_all:
            print_info(f"Среднее AccuCheck: {stats_all['accu_mean_simple']:.2f} ммоль/л")

        return True

    except Exception as e:
        print_error(f"Ошибка сохранения: {type(e).__name__}")
        print_info(str(e))
        return False


def main():
    """Основная функция"""
    print_header()

    df = load_data()
    if df is None:
        print_module_result(False, "РАСЧЕТ СТАТИСТИКИ")
        sys.exit(1)

    try:
        all_stats = calculate_comprehensive_stats(df)
    except Exception as e:
        print_error(f"Ошибка расчета: {type(e).__name__}")
        print_info(str(e))
        import traceback
        traceback.print_exc()
        print_module_result(False, "РАСЧЕТ СТАТИСТИКИ")
        sys.exit(1)

    success = save_results(all_stats)

    if not success:
        print_module_result(False, "РАСЧЕТ СТАТИСТИКИ")
        sys.exit(1)

    print_module_result(True, "РАСЧЕТ СТАТИСТИКИ")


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
