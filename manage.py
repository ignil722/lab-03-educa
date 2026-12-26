# os нужен для настроек окружения, а sys даёт доступ к аргументам командной строки.
import os
import sys

if __name__ == "__main__":
    # Указываем модуль настроек, который Django использует при запуске команды.
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "educa.settings")
    from django.core.management import execute_from_command_line

    # Передаём Django имя команды и аргументы из sys.argv.
    execute_from_command_line(sys.argv)
