"""
Автоматический запуск: обновление данных + статистика + график + сборка
Обновлено: убраны input() для автоматического запуска
"""
import subprocess
import sys
import os
from datetime import datetime


def run_script(script_name):
    """
    Запускает Python скрипт и возвращает код возврата
    """
    print("\n" + "="*60)
    print(f"▶️  Запуск: {script_name}")
    print("="*60 + "\n")

    try:
        result = subprocess.run(
            [sys.executable, script_name],
            check=True,
            text=True
        )
        return True

    except subprocess.CalledProcessError as e:
        print(f"\n❌ Ошибка при выполнении {script_name}")
        print(f"   Код ошибки: {e.returncode}")
        return False

    except FileNotFoundError:
        print(f"\n❌ Файл {script_name} не найден!")
        return False


def main():
    """
    Основная функция
    """
    start_time = datetime.now()

    print("\n" + "="*60)
    print("🚀 ПОЛНЫЙ ЦИКЛ: ДАННЫЕ → СТАТИСТИКА → ГРАФИК → СБОРКА")
    print("="*60)
    print(f"⏰ Время запуска: {start_time.strftime('%d.%m.%Y %H:%M:%S')}")
    print("="*60)

    # Шаг 1: Обновление данных из Google Sheets
    if not run_script('read_and_update.py'):
        print("\n❌ ОШИБКА: Не удалось обновить данные")
        print("   Проверьте настройки и попробуйте снова")
        sys.exit(1)

    # Шаг 2: Расчет статистики
    if not run_script('calculate_stats.py'):
        print("\n❌ ОШИБКА: Не удалось рассчитать статистику")
        sys.exit(1)

    # Шаг 3: Построение графика
    if not run_script('make_graf.py'):
        print("\n❌ ОШИБКА: Не удалось построить график")
        sys.exit(1)

    # Шаг 4: Сборка (добавление заголовка и таблицы)
    if not run_script('sborschik.py'):
        print("\n❌ ОШИБКА: Не удалось выполнить сборку")
        sys.exit(1)

    # Успех!
    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()

    print("\n" + "="*60)
    print("✅ ВСЕ ГОТОВО!")
    print("="*60)
    print("📊 График:          график_сахара.html")
    print("📋 Статистика TXT:  статистика.txt")
    print("📋 Статистика JSON: статистика.json")

    # Проверка PNG для бота
    if os.path.exists('bot/graf.png'):
        png_size = os.path.getsize('bot/graf.png') / 1024
        print(f"📈 PNG для бота:    bot/graf.png ({png_size:.1f} КБ)")
    else:
        print("⚠️  PNG для бота:    не создан (установите kaleido)")

    print("="*60)
    print(f"⏱️  Время выполнения: {duration:.1f} сек")
    print(f"🕐 Завершено: {end_time.strftime('%d.%m.%Y %H:%M:%S')}")
    print("="*60 + "\n")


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
