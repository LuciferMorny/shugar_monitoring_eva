#!/usr/bin/env python3
"""
Оптимизированная система управления мониторингом сахара
- Каждые 10 секунд: загрузка из Google Sheets
- Полная обработка только при новых данных
- Telegram бот работает непрерывно

ВНИМАНИЕ: Работает только на Linux/Unix системах
"""
import sys
import subprocess
import os
import time
import signal
import json
import shutil
import platform
from datetime import datetime

# Проверка операционной системы
if platform.system() == 'Windows':
    print("\n❌ ОШИБКА: Этот скрипт работает только на Linux/Unix системах")
    print("На Windows используйте Task Scheduler для запуска run_all.py\n")
    sys.exit(1)

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(PROJECT_DIR, 'logs')
PID_FILE = os.path.join(PROJECT_DIR, '.monitor_daemon.pid')
BOT_PID_FILE = os.path.join(PROJECT_DIR, '.bot_daemon.pid')
DATA_FILE = os.path.join(PROJECT_DIR, 'data.json')
BOT_SCRIPT = os.path.join(PROJECT_DIR, 'bot/add-bot.py')

CHECK_INTERVAL = 10  # секунд между проверками

# Флаги для остановки
daemon_running = True
bot_running = True


def print_header():
    print("\n" + "╔" + "═" * 58 + "╗")
    print("║" + " " * 10 + "🔧 УПРАВЛЕНИЕ СИСТЕМОЙ" + " " * 26 + "║")
    print("╚" + "═" * 58 + "╝\n")


def run_cmd(command):
    """Выполняет команду"""
    try:
        result = subprocess.run(
            command,
            shell=True,
            check=True,
            capture_output=True,
            text=True
        )
        return True, result.stdout
    except subprocess.CalledProcessError as e:
        return False, e.stderr


def log_error(message, log_type='daemon'):
    """Записывает только ошибки в лог"""
    os.makedirs(LOG_DIR, exist_ok=True)
    log_file = os.path.join(LOG_DIR, f"{log_type}_{datetime.now().strftime('%Y%m%d')}.log")
    
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    try:
        with open(log_file, 'a', encoding='utf-8') as f:
            f.write(f"[{timestamp}] ERROR: {message}\n")
    except Exception:
        pass


def get_data_state():
    """Получает текущее состояние data.json"""
    if not os.path.exists(DATA_FILE):
        return None
    
    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return {
            'records': data.get('total_records', 0),
            'updated': data.get('updated', '')
        }
    except Exception as e:
        log_error(f"Ошибка чтения data.json: {e}")
        return None


def has_data_changed(old_state, new_state):
    """Проверяет, изменились ли данные"""
    if old_state is None or new_state is None:
        return True
    
    return (old_state['records'] != new_state['records']) or \
           (old_state['updated'] != new_state['updated'])


def run_script(script_name):
    """Запускает Python скрипт"""
    script_path = os.path.join(PROJECT_DIR, script_name)
    
    if not os.path.exists(script_path):
        log_error(f"Скрипт {script_name} не найден")
        return False
    
    try:
        result = subprocess.run(
            [sys.executable, script_path],
            capture_output=True,
            text=True,
            timeout=120
        )
        
        if result.returncode != 0:
            if result.stderr:
                log_error(f"{script_name} завершился с ошибкой: {result.stderr[:300]}")
            return False
        
        return True
        
    except subprocess.TimeoutExpired:
        log_error(f"Timeout при выполнении {script_name}")
        return False
    except Exception as e:
        log_error(f"Ошибка запуска {script_name}: {e}")
        return False


def run_full_cycle():
    """Запускает полный цикл через run_all.py"""
    script_path = os.path.join(PROJECT_DIR, 'run_all.py')
    
    if not os.path.exists(script_path):
        log_error("Скрипт run_all.py не найден")
        return False
    
    try:
        result = subprocess.run(
            [sys.executable, script_path],
            capture_output=True,
            text=True,
            timeout=300
        )
        
        if result.returncode != 0:
            log_error(f"run_all.py завершился с кодом {result.returncode}")
            if result.stderr:
                log_error(f"stderr: {result.stderr[:300]}")
            return False
        
        # Копируем в nginx
        src = os.path.join(PROJECT_DIR, 'график_сахара.html')
        dst = '/var/www/html/sugar-monitor/index.html'
        
        if not os.path.exists(src):
            log_error(f"Файл {src} не найден после run_all.py")
            return False
        
        try:
            dst_dir = os.path.dirname(dst)
            os.makedirs(dst_dir, exist_ok=True)
            shutil.copy(src, dst)
            
            if not os.path.exists(dst):
                log_error(f"Файл не скопирован в {dst}")
                return False
                
            return True
            
        except PermissionError as e:
            log_error(f"Нет прав для копирования в nginx: {e}")
            return False
        except Exception as e:
            log_error(f"Ошибка копирования в nginx: {e}")
            return False
            
    except subprocess.TimeoutExpired:
        log_error("Timeout при выполнении run_all.py (>5 минут)")
        return False
    except Exception as e:
        log_error(f"Критическая ошибка при запуске run_all.py: {e}")
        return False


def signal_handler(signum, frame):
    """Обработчик сигналов для graceful shutdown"""
    global daemon_running
    daemon_running = False


def bot_signal_handler(signum, frame):
    """Обработчик сигналов для бота"""
    global bot_running
    bot_running = False


def interruptible_sleep(seconds):
    """Sleep который можно прервать через daemon_running"""
    global daemon_running
    
    end_time = time.time() + seconds
    while daemon_running and time.time() < end_time:
        time.sleep(0.5)


def bot_loop():
    """Основной цикл бота с автоперезапуском"""
    global bot_running
    
    signal.signal(signal.SIGTERM, bot_signal_handler)
    signal.signal(signal.SIGINT, bot_signal_handler)
    
    try:
        while bot_running:
            try:
                # Запускаем бота
                result = subprocess.run(
                    [sys.executable, BOT_SCRIPT],
                    cwd=os.path.join(PROJECT_DIR, 'bot')
                )
                
                if not bot_running:
                    break
                
                # Если бот упал, логируем и перезапускаем через 5 секунд
                if result.returncode != 0:
                    log_error(f"Бот завершился с кодом {result.returncode}, перезапуск через 5 сек", 'bot')
                    
                    # Прерываемый sleep
                    end_time = time.time() + 5
                    while bot_running and time.time() < end_time:
                        time.sleep(0.5)
                else:
                    # Нормальное завершение - выходим
                    break
                    
            except Exception as e:
                log_error(f"Ошибка запуска бота: {e}, перезапуск через 5 сек", 'bot')
                
                end_time = time.time() + 5
                while bot_running and time.time() < end_time:
                    time.sleep(0.5)
    
    finally:
        # Удаляем PID файл
        try:
            if os.path.exists(BOT_PID_FILE):
                with open(BOT_PID_FILE, 'r') as f:
                    pid = int(f.read().strip())
                if pid == os.getpid():
                    os.remove(BOT_PID_FILE)
        except:
            pass


def daemon_loop():
    """Основной цикл daemon процесса"""
    global daemon_running
    
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    
    try:
        # Первый запуск - полный цикл
        if not run_full_cycle():
            log_error("Ошибка при первом запуске run_all.py")
        
        current_state = get_data_state()
        
        # Основной цикл
        while daemon_running:
            try:
                interruptible_sleep(CHECK_INTERVAL)
                
                if not daemon_running:
                    break
                
                if not run_script('read_and_update.py'):
                    continue
                
                new_state = get_data_state()
                
                if has_data_changed(current_state, new_state):
                    if run_full_cycle():
                        current_state = new_state
                    
            except Exception as e:
                log_error(f"Ошибка в цикле daemon: {e}")
                interruptible_sleep(CHECK_INTERVAL)
    
    except Exception as e:
        log_error(f"Критическая ошибка daemon: {e}")
    
    finally:
        try:
            if os.path.exists(PID_FILE):
                with open(PID_FILE, 'r') as f:
                    pid = int(f.read().strip())
                if pid == os.getpid():
                    os.remove(PID_FILE)
        except:
            pass


def is_running(pid_file):
    """Проверяет, запущен ли процесс"""
    if not os.path.exists(pid_file):
        return False
    
    try:
        with open(pid_file, 'r') as f:
            pid_str = f.read().strip()
            
        if not pid_str:
            os.remove(pid_file)
            return False
            
        pid = int(pid_str)
        os.kill(pid, 0)
        return True
        
    except (OSError, ValueError, FileNotFoundError):
        try:
            if os.path.exists(pid_file):
                os.remove(pid_file)
        except:
            pass
        return False


def start_bot():
    """Запускает бота в фоновом режиме"""
    if is_running(BOT_PID_FILE):
        return False
    
    if not os.path.exists(BOT_SCRIPT):
        print(f"  ✗ Файл бота не найден: {BOT_SCRIPT}")
        return False
    
    try:
        pid = os.fork()
    except OSError as e:
        print(f"  ✗ Ошибка fork (бот): {e}")
        return False
    
    if pid > 0:
        # Родительский процесс
        try:
            with open(BOT_PID_FILE, 'w') as f:
                f.write(str(pid))
        except Exception as e:
            print(f"  ✗ Не удалось создать PID файл бота: {e}")
            return False
        return True
    else:
        # Дочерний процесс
        try:
            os.setsid()
            os.chdir(PROJECT_DIR)
            
            devnull = os.open(os.devnull, os.O_RDWR)
            os.dup2(devnull, sys.stdin.fileno())
            os.dup2(devnull, sys.stdout.fileno())
            os.dup2(devnull, sys.stderr.fileno())
            if devnull > 2:
                os.close(devnull)
            
            bot_loop()
            
        except Exception as e:
            log_error(f"Критическая ошибка в bot процессе: {e}", 'bot')
        finally:
            sys.exit(0)


def stop_bot():
    """Останавливает бота"""
    if not is_running(BOT_PID_FILE):
        return False
    
    try:
        with open(BOT_PID_FILE, 'r') as f:
            pid = int(f.read().strip())
        
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            if os.path.exists(BOT_PID_FILE):
                os.remove(BOT_PID_FILE)
            return True
        
        # Ждем до 10 секунд
        for i in range(20):
            time.sleep(0.5)
            try:
                os.kill(pid, 0)
            except OSError:
                try:
                    if os.path.exists(BOT_PID_FILE):
                        os.remove(BOT_PID_FILE)
                except:
                    pass
                return True
        
        # Принудительно
        try:
            os.kill(pid, signal.SIGKILL)
            time.sleep(1)
        except OSError:
            pass
        
        try:
            if os.path.exists(BOT_PID_FILE):
                os.remove(BOT_PID_FILE)
        except:
            pass
        
        return True
        
    except Exception as e:
        log_error(f"Ошибка остановки бота: {e}", 'bot')
        try:
            if os.path.exists(BOT_PID_FILE):
                os.remove(BOT_PID_FILE)
        except:
            pass
        return False


def start_daemon():
    """Запускает daemon и бота в фоновом режиме"""
    if is_running(PID_FILE):
        print("  ⚠️  Daemon уже запущен")
        return False
    
    # Проверяем наличие необходимых файлов
    required_files = ['run_all.py', 'read_and_update.py']
    missing_files = [f for f in required_files if not os.path.exists(os.path.join(PROJECT_DIR, f))]
    
    if missing_files:
        print(f"  ✗ Отсутствуют файлы: {', '.join(missing_files)}")
        return False
    
    print("  🚀 Запуск системы...")
    
    # Запускаем nginx
    success, output = run_cmd("systemctl start nginx")
    if success:
        print("  ✓ Nginx запущен")
    else:
        print("  ⚠️  Не удалось запустить Nginx (возможно уже запущен)")
    
    # Запускаем основной daemon
    try:
        pid = os.fork()
    except OSError as e:
        print(f"  ✗ Ошибка fork: {e}")
        return False
    
    if pid > 0:
        # Родительский процесс
        try:
            with open(PID_FILE, 'w') as f:
                f.write(str(pid))
        except Exception as e:
            print(f"  ✗ Не удалось создать PID файл: {e}")
            return False
            
        print(f"  ✓ Daemon запущен (PID: {pid})")
        print(f"  ℹ  Проверка каждые {CHECK_INTERVAL} секунд")
        
        # Запускаем бота
        time.sleep(1)  # Небольшая задержка
        if start_bot():
            try:
                with open(BOT_PID_FILE, 'r') as f:
                    bot_pid = f.read().strip()
                print(f"  ✓ Telegram бот запущен (PID: {bot_pid})")
            except:
                print("  ✓ Telegram бот запущен")
        else:
            if is_running(BOT_PID_FILE):
                print("  ⚠️  Telegram бот уже запущен")
            else:
                print("  ✗ Не удалось запустить Telegram бота")
        
        print(f"  ℹ  Логи: {LOG_DIR}/daemon_*.log и bot_*.log")
        return True
    else:
        # Дочерний процесс
        try:
            os.setsid()
            os.chdir(PROJECT_DIR)
            
            devnull = os.open(os.devnull, os.O_RDWR)
            os.dup2(devnull, sys.stdin.fileno())
            os.dup2(devnull, sys.stdout.fileno())
            os.dup2(devnull, sys.stderr.fileno())
            if devnull > 2:
                os.close(devnull)
            
            daemon_loop()
            
        except Exception as e:
            log_error(f"Критическая ошибка в daemon процессе: {e}")
        finally:
            sys.exit(0)


def stop_daemon():
    """Останавливает daemon и бота"""
    daemon_was_running = is_running(PID_FILE)
    bot_was_running = is_running(BOT_PID_FILE)
    
    if not daemon_was_running and not bot_was_running:
        print("  ℹ  Система не запущена")
        return False
    
    print("  ⏸️  Остановка системы...")
    
    # Останавливаем бота
    if bot_was_running:
        if stop_bot():
            print("  ✓ Telegram бот остановлен")
        else:
            print("  ⚠️  Ошибка остановки бота")
    
    # Останавливаем daemon
    if not daemon_was_running:
        return True
    
    try:
        with open(PID_FILE, 'r') as f:
            pid = int(f.read().strip())
        
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            print("  ℹ  Daemon уже завершен")
            if os.path.exists(PID_FILE):
                os.remove(PID_FILE)
            return True
        
        # Ждем до 10 секунд
        for i in range(20):
            time.sleep(0.5)
            try:
                os.kill(pid, 0)
            except OSError:
                print("  ✓ Daemon остановлен")
                try:
                    if os.path.exists(PID_FILE):
                        os.remove(PID_FILE)
                except:
                    pass
                return True
        
        # Принудительно
        print("  ⚠️  Daemon не ответил, принудительная остановка...")
        try:
            os.kill(pid, signal.SIGKILL)
            time.sleep(1)
            print("  ✓ Daemon остановлен (принудительно)")
        except OSError:
            print("  ✓ Daemon остановлен")
        
        try:
            if os.path.exists(PID_FILE):
                os.remove(PID_FILE)
        except:
            pass
        
        return True
        
    except Exception as e:
        print(f"  ✗ Ошибка остановки: {e}")
        try:
            if os.path.exists(PID_FILE):
                os.remove(PID_FILE)
        except:
            pass
        return False


def cmd_status():
    """Показывает статус системы"""
    print("📊 СТАТУС СИСТЕМЫ:\n")
    
    # Daemon
    print("  [1] Daemon процесс:")
    if is_running(PID_FILE):
        try:
            with open(PID_FILE, 'r') as f:
                pid = f.read().strip()
            print(f"      ✓ Запущен (PID: {pid})")
            print(f"      ℹ  Интервал: {CHECK_INTERVAL} сек")
        except Exception as e:
            print(f"      ⚠️  Ошибка чтения PID: {e}")
    else:
        print("      ✗ Остановлен")
    
    # Бот
    print("\n  [2] Telegram бот:")
    if is_running(BOT_PID_FILE):
        try:
            with open(BOT_PID_FILE, 'r') as f:
                bot_pid = f.read().strip()
            print(f"      ✓ Запущен (PID: {bot_pid})")
            print(f"      ℹ  Автоперезапуск при сбоях")
        except Exception as e:
            print(f"      ⚠️  Ошибка чтения PID: {e}")
    else:
        print("      ✗ Остановлен")
    
    # Nginx
    print("\n  [3] Nginx:")
    success, output = run_cmd("systemctl is-active nginx 2>/dev/null")
    if success and output.strip() == 'active':
        print("      ✓ Запущен")
    else:
        print("      ✗ Остановлен")
    
    # Данные
    print("\n  [4] Данные:")
    if os.path.exists(DATA_FILE):
        try:
            import time as time_module
            mtime = os.path.getmtime(DATA_FILE)
            time_str = time_module.strftime('%Y-%m-%d %H:%M:%S', time_module.localtime(mtime))
            print(f"      ℹ  Обновлен: {time_str}")
            
            with open(DATA_FILE, 'r') as f:
                data = json.load(f)
            print(f"      ℹ  Записей: {data.get('total_records', 0)}")
            print(f"      ℹ  Последнее: {data.get('updated', 'N/A')}")
        except Exception as e:
            print(f"      ✗ Ошибка чтения: {e}")
    else:
        print("      ✗ Файл не найден")
    
    # HTML
    print("\n  [5] HTML график:")
    html_file = os.path.join(PROJECT_DIR, 'график_сахара.html')
    if os.path.exists(html_file):
        import time as time_module
        mtime = os.path.getmtime(html_file)
        time_str = time_module.strftime('%Y-%m-%d %H:%M:%S', time_module.localtime(mtime))
        print(f"      ℹ  Создан: {time_str}")
        
        nginx_file = '/var/www/html/sugar-monitor/index.html'
        if os.path.exists(nginx_file):
            nginx_mtime = os.path.getmtime(nginx_file)
            nginx_time_str = time_module.strftime('%Y-%m-%d %H:%M:%S', time_module.localtime(nginx_mtime))
            print(f"      ℹ  Nginx: {nginx_time_str}")
        else:
            print("      ⚠️  Не скопирован в Nginx")
    else:
        print("      ✗ Не создан")
    
    print()


def cmd_logs():
    """Показывает логи ошибок"""
    print("📋 ЛОГИ ОШИБОК:\n")
    
    import glob
    
    # Логи daemon
    print("  === DAEMON ===\n")
    daemon_logs = glob.glob(os.path.join(LOG_DIR, 'daemon_*.log'))
    if daemon_logs:
        latest = max(daemon_logs, key=os.path.getmtime)
        print(f"  📄 {os.path.basename(latest)}\n")
        try:
            with open(latest, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                last_lines = lines[-15:] if len(lines) > 15 else lines
                if last_lines:
                    for line in last_lines:
                        print(f"  {line.rstrip()}")
                else:
                    print("  ✓ Ошибок нет")
        except Exception as e:
            print(f"  ✗ Ошибка чтения: {e}")
    else:
        print("  ✓ Логи не найдены\n")
    
    # Логи бота
    print("\n  === BOT ===\n")
    bot_logs = glob.glob(os.path.join(LOG_DIR, 'bot_*.log'))
    if bot_logs:
        latest = max(bot_logs, key=os.path.getmtime)
        print(f"  📄 {os.path.basename(latest)}\n")
        try:
            with open(latest, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                last_lines = lines[-15:] if len(lines) > 15 else lines
                if last_lines:
                    for line in last_lines:
                        print(f"  {line.rstrip()}")
                else:
                    print("  ✓ Ошибок нет")
        except Exception as e:
            print(f"  ✗ Ошибка чтения: {e}")
    else:
        print("  ✓ Логи не найдены\n")
    
    print()


def cmd_update():
    """Запускает обновление вручную"""
    print("🔄 РУЧНОЕ ОБНОВЛЕНИЕ:\n")
    
    print("  Запуск run_all.py...")
    print("  " + "─" * 56)
    
    script_path = os.path.join(PROJECT_DIR, 'run_all.py')
    
    if not os.path.exists(script_path):
        print("\n  ✗ Файл run_all.py не найден")
        return
    
    try:
        result = subprocess.run(
            [sys.executable, script_path],
            cwd=PROJECT_DIR
        )
        
        print("  " + "─" * 56)
        
        if result.returncode == 0:
            print("  ✓ Обновление выполнено успешно")
            
            src = os.path.join(PROJECT_DIR, 'график_сахара.html')
            dst = '/var/www/html/sugar-monitor/index.html'
            
            if os.path.exists(src):
                try:
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy(src, dst)
                    print("  ✓ Файл скопирован в Nginx")
                except Exception as e:
                    print(f"  ✗ Ошибка копирования: {e}")
            else:
                print("  ⚠️  HTML файл не найден")
        else:
            print(f"  ✗ Ошибка выполнения (код {result.returncode})")
            
    except Exception as e:
        print(f"\n  ✗ Критическая ошибка: {e}")
    
    print()


def print_usage():
    """Показывает справку"""
    print_header()
    
    print("📖 ИСПОЛЬЗОВАНИЕ:\n")
    print("  python3 manage.py <команда>\n")
    
    print("КОМАНДЫ:\n")
    print("  status     - Показать статус системы и бота")
    print("  start      - Запустить daemon и Telegram бота")
    print("  stop       - Остановить daemon и Telegram бота")
    print("  restart    - Перезапустить систему")
    print("  logs       - Показать логи ошибок")
    print("  update     - Запустить обновление вручную")
    print("  help       - Показать эту справку\n")
    
    print("КАК ЭТО РАБОТАЕТ:\n")
    print("  • Daemon: run_all.py при старте, затем каждые 10 сек")
    print("    проверка через read_and_update.py")
    print("  • При изменениях запускается полный run_all.py")
    print("  • Telegram бот работает непрерывно с автоперезапуском")
    print("  • Результат автоматически копируется в Nginx\n")
    
    print("ПРИМЕРЫ:\n")
    print("  sudo python3 manage.py start")
    print("  sudo python3 manage.py status")
    print("  sudo python3 manage.py logs")
    print("  sudo python3 manage.py stop\n")


def main():
    """Основная функция"""
    
    if len(sys.argv) < 2:
        print_usage()
        return
    
    command = sys.argv[1].lower()
    
    # Команды, требующие root
    root_commands = ['start', 'stop', 'restart', 'update']
    
    if command in root_commands:
        if os.geteuid() != 0:
            print("\n⚠️  Эта команда требует прав root!")
            print(f"Запустите: sudo python3 manage.py {command}\n")
            return
    
    # Выполнение команды
    if command == 'status':
        print_header()
        cmd_status()
    
    elif command == 'start':
        print_header()
        start_daemon()
        print()
    
    elif command == 'stop':
        print_header()
        stop_daemon()
        print()
    
    elif command == 'restart':
        print_header()
        print("  🔄 Перезапуск системы...\n")
        stop_daemon()
        time.sleep(2)
        start_daemon()
        print()
    
    elif command == 'logs':
        print_header()
        cmd_logs()
    
    elif command == 'update':
        print_header()
        cmd_update()
    
    elif command in ['help', '--help', '-h']:
        print_usage()
    
    else:
        print(f"\n❌ Неизвестная команда: {command}\n")
        print_usage()


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Прервано\n")
    except Exception as e:
        print(f"\n❌ Ошибка: {e}\n")
