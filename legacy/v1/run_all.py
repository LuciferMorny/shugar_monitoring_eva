"""
Автоматический запуск: обновление данных + построение графика
"""
import subprocess
import sys
import os

def run_script(script_name):
    """
    Запускает Python скрипт и возвращает код возврата
    """
    print("\n" + "="*60)
    print(f"▶️  Запуск: {script_name}")
    print("="*60 + "\n")

    try:
        # Запускаем скрипт в текущем интерпретаторе Python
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
    print("\n" + "="*60)
    print("🚀 АВТОМАТИЧЕСКОЕ ОБНОВЛЕНИЕ ГРАФИКА")
    print("="*60)

    # Шаг 1: Обновление данных из Google Sheets
    if not run_script('read_and_update.py'):
        print("\n❌ Не удалось обновить данные")
        print("   Проверьте настройки и попробуйте снова")
        input("\nНажмите Enter для выхода...")
        sys.exit(1)

    # Шаг 2: Построение графика
    if not run_script('make_graf.py'):
        print("\n❌ Не удалось построить график")
        input("\nНажмите Enter для выхода...")
        sys.exit(1)

    # Успех!
    print("\n" + "="*60)
    print("✅ ВСЕ ГОТОВО!")
    print("="*60)
    print("📊 График обновлен и сохранен в: график_сахара.html")
    print("="*60 + "\n")

    input("Нажмите Enter для выхода...")


if __name__ == '__main__':
    main()
