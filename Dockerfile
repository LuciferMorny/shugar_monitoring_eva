FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

# Устанавливаем всё необходимое
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    nginx \
    cron \
    supervisor \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Python зависимости
COPY requirements.txt .
RUN pip3 install --break-system-packages -r requirements.txt && \
    pip3 install --break-system-packages kaleido

# Копируем проект
COPY . .

# Создаем директории
RUN mkdir -p /app/bot /app/logs /var/www/html/sugar-monitor /var/log/supervisor

# Создаем тестовую страницу
RUN echo '<!DOCTYPE html>\n\
<html>\n\
<head><title>Sugar Monitor</title></head>\n\
<body>\n\
<h1>🩸 Sugar Monitoring System</h1>\n\
<p>System is running...</p>\n\
</body>\n\
</html>' > /var/www/html/sugar-monitor/index.html

# Конфигурация nginx
RUN echo 'server {\n\
    listen 80 default_server;\n\
    server_name _;\n\
    root /var/www/html/sugar-monitor;\n\
    index index.html;\n\
    location / {\n\
        try_files $uri $uri/ =404;\n\
    }\n\
}' > /etc/nginx/sites-available/default

# Конфигурация supervisor (БЕЗ systemd!)
RUN printf '[supervisord]\n\
nodaemon=true\n\
logfile=/dev/stdout\n\
logfile_maxbytes=0\n\
loglevel=info\n\
\n\
[program:nginx]\n\
command=/usr/sbin/nginx -g "daemon off;"\n\
autorestart=true\n\
stdout_logfile=/dev/stdout\n\
stdout_logfile_maxbytes=0\n\
stderr_logfile=/dev/stderr\n\
stderr_logfile_maxbytes=0\n\
\n\
[program:cron]\n\
command=/usr/sbin/cron -f -L 15\n\
autorestart=true\n\
stdout_logfile=/dev/stdout\n\
stdout_logfile_maxbytes=0\n\
stderr_logfile=/dev/stderr\n\
stderr_logfile_maxbytes=0\n\
' > /etc/supervisor/conf.d/supervisord.conf

# Настройка cron для автообновления
RUN echo "* * * * * cd /app && /usr/bin/python3 /app/run_all.py >> /app/logs/auto_update.log 2>&1" | crontab -

ENV PYTHONUNBUFFERED=1

EXPOSE 80

# ВАЖНО: Запускаем supervisor, НЕ systemd!
CMD ["/usr/bin/supervisord", "-c", "/etc/supervisor/conf.d/supervisord.conf"]
