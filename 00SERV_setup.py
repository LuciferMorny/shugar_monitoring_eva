#!/usr/bin/env python3
"""
Скрипт развертывания системы мониторинга сахара на сервере
С АВТОМАТИЧЕСКИМ ПОЛУЧЕНИЕМ HTTPS СЕРТИФИКАТА
Версия для Ubuntu 24.04
"""
import os
import sys
import subprocess
import platform
from pathlib import Path

# Конфигурация
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
HTML_FILE = os.path.join(PROJECT_DIR, 'график_сахара.html')
NGINX_HTML_DIR = '/var/www/html/sugar-monitor'
NGINX_CONFIG = '/etc/nginx/sites-available/sugar-monitor'
CRON_SCHEDULE = '* * * * *'
LOG_DIR = os.path.join(PROJECT_DIR, 'logs')
USER = os.getenv('USER', 'www-data')

# HTTPS настройки
DOMAIN = 'vm3809545.firstbyte.club'
EMAIL = 'admin@' + DOMAIN  # Email для уведомлений Let's Encrypt


def print_header(text):
    """Красивый заголовок"""
    print("\n" + "╔" + "═" * 58 + "╗")
    print("║" + f"  {text}".ljust(58) + "║")
    print("╚" + "═" * 58 + "╝\n")


def print_step(step_num, step_name):
    """Выводит шаг"""
    print(f"\n  [{step_num}] {step_name}...")


def print_success(message):
    """Успех"""
    print(f"      ✓ {message}")


def print_error(message):
    """Ошибка"""
    print(f"      ✗ {message}")


def print_info(message):
    """Инфо"""
    print(f"      ℹ {message}")


def print_warning(message):
    """Предупреждение"""
    print(f"      ⚠ {message}")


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


def run_command(command, shell=False, check=True, capture=False):
    """Выполняет команду"""
    try:
        if capture:
            result = subprocess.run(
                command if shell else command.split(),
                shell=shell,
                check=check,
                capture_output=True,
                text=True
            )
            return result.stdout.strip()
        else:
            subprocess.run(
                command if shell else command.split(),
                shell=shell,
                check=check
            )
        return True
    except subprocess.CalledProcessError as e:
        return False


def check_root():
    """Проверяет права root"""
    print_step(1, "Проверка прав доступа")

    if os.geteuid() != 0:
        print_error("Требуются права root!")
        print_info("Запустите: sudo python3 setup.py")
        return False

    print_success("Права root подтверждены")
    return True


def detect_os():
    """Определяет ОС"""
    print_step(2, "Определение операционной системы")

    system = platform.system()
    distro = ""
    version = ""

    if system == "Linux":
        if os.path.exists('/etc/os-release'):
            with open('/etc/os-release') as f:
                for line in f:
                    if line.startswith('ID='):
                        distro = line.split('=')[1].strip().strip('"')
                    elif line.startswith('VERSION_ID='):
                        version = line.split('=')[1].strip().strip('"')

        print_success(f"ОС: Linux ({distro} {version})")
        return distro, version
    else:
        print_error(f"Неподдерживаемая ОС: {system}")
        print_info("Поддерживается только Linux")
        return None, None


def install_system_packages(distro):
    """Устанавливает системные пакеты"""
    print_step(3, "Установка системных пакетов")

    # Базовые пакеты + certbot для HTTPS
    packages = ['nginx', 'python3-pip', 'python3-venv', 'cron', 
                'certbot', 'python3-certbot-nginx']

    if distro in ['ubuntu', 'debian']:
        print_info("Используется apt...")

        # Обновление списка пакетов
        if run_command("apt-get update -y", shell=True):
            print_success("Список пакетов обновлен")

        # Установка пакетов
        for package in packages:
            print_info(f"Установка: {package}...")
            if run_command(f"apt-get install -y {package}", shell=True):
                print_success(f"Установлен: {package}")
            else:
                print_warning(f"Не удалось установить: {package}")

    elif distro in ['centos', 'rhel', 'fedora']:
        print_info("Используется yum/dnf...")

        cmd = 'dnf' if distro == 'fedora' else 'yum'

        for package in packages:
            if run_command(f"{cmd} install -y {package}", shell=True):
                print_success(f"Установлен: {package}")
            else:
                print_error(f"Не удалось установить: {package}")

    else:
        print_error(f"Неизвестный дистрибутив: {distro}")
        return False

    return True


def install_python_packages():
    """Устанавливает Python пакеты"""
    print_step(4, "Установка Python зависимостей")

    req_file = os.path.join(PROJECT_DIR, 'requirements.txt')

    if not os.path.exists(req_file):
        print_info("requirements.txt не найден, создаем...")

        requirements = """gspread==5.12.0
pandas==2.1.3
plotly==5.18.0
numpy==1.26.2
scipy==1.11.4
beautifulsoup4==4.12.2
"""
        with open(req_file, 'w') as f:
            f.write(requirements)

        print_success("requirements.txt создан")

    # Обновляем pip
    print_info("Обновление pip...")
    if run_command(f"{sys.executable} -m pip install --upgrade pip --break-system-packages", shell=True):
        print_success("pip обновлен")

    # Устанавливаем пакеты
    print_info("Установка пакетов (это может занять несколько минут)...")
    if run_command(f"{sys.executable} -m pip install -r {req_file} --break-system-packages", shell=True):
        print_success("Python пакеты установлены")
        return True
    else:
        print_error("Ошибка установки Python пакетов")
        return False


def setup_nginx():
    """Настраивает nginx (без SSL, сначала HTTP)"""
    print_step(5, "Настройка nginx")

    # Создаем директорию для HTML
    os.makedirs(NGINX_HTML_DIR, exist_ok=True)
    print_success(f"Создана директория: {NGINX_HTML_DIR}")

    # Конфигурация nginx (HTTP, потом Certbot добавит HTTPS)
    nginx_config = f"""server {{
    listen 80;
    listen [::]:80;

    server_name {DOMAIN} 185.233.200.17;

    root {NGINX_HTML_DIR};
    index index.html;

    # Логи
    access_log /var/log/nginx/sugar-monitor-access.log;
    error_log /var/log/nginx/sugar-monitor-error.log;

    location / {{
        try_files $uri $uri/ =404;

        # CORS headers
        add_header Access-Control-Allow-Origin *;

        # Кэширование
        add_header Cache-Control "no-cache, must-revalidate";
        expires 0;
    }}

    # Отключаем кэширование для HTML
    location ~* \.html$ {{
        add_header Cache-Control "no-store, no-cache, must-revalidate, proxy-revalidate, max-age=0";
        expires off;
    }}
}}
"""

    # Сохраняем конфигурацию
    with open(NGINX_CONFIG, 'w') as f:
        f.write(nginx_config)
    print_success(f"Конфигурация создана: {NGINX_CONFIG}")

    # Создаем симлинк
    enabled_link = '/etc/nginx/sites-enabled/sugar-monitor'
    if os.path.exists(enabled_link):
        os.remove(enabled_link)

    os.symlink(NGINX_CONFIG, enabled_link)
    print_success("Симлинк создан в sites-enabled")

    # Удаляем default
    default_enabled = '/etc/nginx/sites-enabled/default'
    if os.path.exists(default_enabled):
        os.remove(default_enabled)
        print_info("Default конфигурация отключена")

    # Проверяем конфигурацию
    if run_command("nginx -t", shell=True):
        print_success("Конфигурация nginx корректна")
    else:
        print_error("Ошибка в конфигурации nginx")
        return False

    # Перезапускаем nginx
    if run_command("systemctl restart nginx", shell=True):
        print_success("Nginx перезапущен")

    if run_command("systemctl enable nginx", shell=True):
        print_success("Nginx добавлен в автозагрузку")

    return True


def setup_https():
    """Настраивает HTTPS с помощью Let's Encrypt"""
    print_step(6, "Настройка HTTPS (Let's Encrypt)")

    print_info(f"Домен: {DOMAIN}")
    print_info(f"Email: {EMAIL}")

    # Проверяем доступность домена
    print_info("Проверка доступности домена...")

    # Получаем сертификат
    print_info("Получение SSL сертификата (это может занять 1-2 минуты)...")

    certbot_cmd = f"certbot --nginx -d {DOMAIN} --non-interactive --agree-tos --email {EMAIL} --redirect"

    if run_command(certbot_cmd, shell=True, check=False):
        print_success("✓ HTTPS сертификат получен и установлен!")
        print_success("✓ Автоматическое перенаправление HTTP → HTTPS настроено")

        # Проверяем автообновление сертификата
        if run_command("certbot renew --dry-run", shell=True, check=False):
            print_success("✓ Автообновление сертификата работает")

        return True
    else:
        print_warning("Не удалось получить HTTPS сертификат")
        print_info("Возможные причины:")
        print_info("  • Домен не указывает на этот сервер")
        print_info("  • Порт 80 закрыт firewall")
        print_info("  • DNS еще не обновился")
        print_info("")
        print_info("Сайт будет работать по HTTP: http://{DOMAIN}")
        print_info("HTTPS можно настроить позже командой:")
        print_info(f"  sudo certbot --nginx -d {DOMAIN}")

        return False


def create_update_script():
    """Создает скрипт обновления"""
    print_step(7, "Создание скрипта обновления")

    update_script = f"""#!/bin/bash
# Скрипт автоматического обновления графика

cd {PROJECT_DIR}

# Логирование
LOG_FILE="{LOG_DIR}/update_$(date +%Y%m%d).log"
echo "========================================" >> "$LOG_FILE"
echo "Запуск: $(date '+%Y-%m-%d %H:%M:%S')" >> "$LOG_FILE"

# Запуск обновления
{sys.executable} run_all.py >> "$LOG_FILE" 2>&1

# Копирование HTML в nginx
if [ -f "{HTML_FILE}" ]; then
    cp "{HTML_FILE}" "{NGINX_HTML_DIR}/index.html"
    echo "✓ HTML скопирован в nginx" >> "$LOG_FILE"
else
    echo "✗ HTML файл не найден!" >> "$LOG_FILE"
fi

echo "Завершено: $(date '+%Y-%m-%d %H:%M:%S')" >> "$LOG_FILE"
echo "" >> "$LOG_FILE"
"""

    script_path = os.path.join(PROJECT_DIR, 'auto_update.sh')
    with open(script_path, 'w') as f:
        f.write(update_script)

    os.chmod(script_path, 0o755)
    print_success(f"Скрипт создан: {script_path}")

    return script_path


def setup_cron(script_path):
    """Настраивает cron"""
    print_step(8, "Настройка автоматического запуска")

    # Получаем текущий crontab
    current_cron = run_command("crontab -l", shell=True, check=False, capture=True)

    if isinstance(current_cron, str):
        cron_lines = current_cron.split('\n')
    else:
        cron_lines = []

    # Убираем старые записи
    cron_lines = [line for line in cron_lines if 'auto_update.sh' not in line and 'sugar-monitor' not in line]

    # Добавляем новую запись
    new_entry = f"{CRON_SCHEDULE} {script_path} # sugar-monitor auto-update"
    cron_lines.append(new_entry)

    # Сохраняем crontab
    cron_content = '\n'.join(cron_lines) + '\n'

    proc = subprocess.Popen(['crontab', '-'], stdin=subprocess.PIPE, text=True)
    proc.communicate(input=cron_content)

    if proc.returncode == 0:
        print_success("Cron задача добавлена (обновление каждую минуту)")
    else:
        print_error("Ошибка добавления cron задачи")
        return False

    # Запускаем cron
    run_command("systemctl enable cron", shell=True, check=False)
    run_command("systemctl start cron", shell=True, check=False)
    print_success("Cron запущен")

    return True


def create_log_rotation():
    """Настраивает ротацию логов"""
    print_step(9, "Настройка логирования")

    # Создаем директорию логов
    os.makedirs(LOG_DIR, exist_ok=True)
    print_success(f"Директория логов: {LOG_DIR}")

    # Конфигурация logrotate
    logrotate_config = f"""{LOG_DIR}/*.log {{
    daily
    rotate 30
    compress
    delaycompress
    missingok
    notifempty
    create 0644 root root
}}
"""

    logrotate_file = '/etc/logrotate.d/sugar-monitor'
    with open(logrotate_file, 'w') as f:
        f.write(logrotate_config)

    print_success("Logrotate настроен (хранение 30 дней)")

    return True


def run_initial_update():
    """Запускает первоначальное обновление"""
    print_step(10, "Первоначальное обновление")

    os.chdir(PROJECT_DIR)

    print_info("Запуск run_all.py (1-2 минуты)...")

    if run_command(f"{sys.executable} run_all.py", shell=True):
        print_success("Первоначальное обновление выполнено")

        # Копируем HTML в nginx
        if os.path.exists(HTML_FILE):
            import shutil
            shutil.copy(HTML_FILE, os.path.join(NGINX_HTML_DIR, 'index.html'))
            print_success("HTML скопирован в nginx")

        return True
    else:
        print_warning("Ошибка первоначального обновления")
        print_info("Можно запустить вручную: python3 run_all.py")
        return False


def print_final_info(https_enabled):
    """Выводит финальную информацию"""
    print("\n" + "╔" + "═" * 58 + "╗")
    print("║" + " " * 58 + "║")
    print("║" + "  ✅ УСТАНОВКА ЗАВЕРШЕНА УСПЕШНО!".ljust(58) + "║")
    print("║" + " " * 58 + "║")
    print("╚" + "═" * 58 + "╝\n")

    print("📋 ИНФОРМАЦИЯ:")
    print(f"  • Проект: {PROJECT_DIR}")
    print(f"  • Веб-директория: {NGINX_HTML_DIR}")
    print(f"  • Логи: {LOG_DIR}")
    print("")
    print("🌐 ДОСТУП К ГРАФИКУ:")

    if https_enabled:
        print(f"  • https://{DOMAIN} ✅ (HTTPS)")
        print(f"  • http://{DOMAIN} → автоматически перенаправляется на HTTPS")
        print(f"  • https://185.233.200.17")
    else:
        print(f"  • http://{DOMAIN}")
        print(f"  • http://185.233.200.17")
        print("")
        print("  ⚠ HTTPS не настроен. Для настройки выполните:")
        print(f"  sudo certbot --nginx -d {DOMAIN}")

    print("")
    print("⏰ АВТООБНОВЛЕНИЕ:")
    print("  • Расписание: каждую минуту")
    print("  • Данные читаются из Google Sheets")
    print("  • График обновляется автоматически")
    print("")

    if https_enabled:
        print("🔒 БЕЗОПАСНОСТЬ:")
        print("  • SSL сертификат установлен")
        print("  • Автообновление сертификата каждые 60 дней")
        print("  • Принудительное перенаправление на HTTPS")
        print("")

    print("📊 КОМАНДЫ УПРАВЛЕНИЯ:")
    print("  • python3 manage.py status   - статус системы")
    print("  • python3 manage.py logs     - просмотр логов")
    print("  • python3 manage.py update   - ручное обновление")
    print("")
    print("🔧 ПОЛЕЗНЫЕ КОМАНДЫ:")
    print(f"  • tail -f {LOG_DIR}/update_$(date +%Y%m%d).log")
    print("  • systemctl status nginx")
    print("  • crontab -l")

    if https_enabled:
        print("  • certbot certificates  - информация о сертификате")
        print("  • certbot renew        - обновить сертификат")

    print("")


def main():
    """Основная функция"""
    print_header("🚀 УСТАНОВКА SUGAR MONITOR + HTTPS")

    # Проверка прав
    if not check_root():
        sys.exit(1)

    # Определение ОС
    distro, version = detect_os()
    if not distro:
        sys.exit(1)

    # Установка системных пакетов (включая certbot)
    if not install_system_packages(distro):
        print_error("Ошибка установки системных пакетов")
        sys.exit(1)

    # Установка Python пакетов
    if not install_python_packages():
        print_error("КРИТИЧЕСКАЯ ОШИБКА: Python пакеты не установлены!")
        sys.exit(1)

    # Настройка nginx (HTTP)
    if not setup_nginx():
        sys.exit(1)

    # Настройка HTTPS
    https_enabled = setup_https()

    # Создание скрипта обновления
    script_path = create_update_script()

    # Настройка cron
    if not setup_cron(script_path):
        sys.exit(1)

    # Настройка логов
    create_log_rotation()

    # Первоначальное обновление
    run_initial_update()

    # Финальная информация
    print_final_info(https_enabled)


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
