# 🚀 Инструкция по развёртыванию бота на VPS

## 1. Клонирование репозитория на VPS

```bash
cd /opt/m_rozg_bot
git clone https://github.com/EdikMar/mandarin_bots.git .
# Или скопируйте только папку m_rozg_bot
```

## 2. Создание виртуального окружения

```bash
cd /opt/m_rozg_bot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 3. Настройка .env файла

```bash
cp .env.example .env
nano .env
```

Заполните `.env`:
```env
BOT_TOKEN=ваш_токен_бота
SUPABASE_URL=https://rgtphqoeluqwzbbbydex.supabase.co
SUPABASE_KEY=ваш_ключ
ADMIN_IDS=2079364600
WEBHOOK_URL=
ENVIRONMENT=production
```

## 4. Установка systemd сервиса

```bash
# Скопируйте файл сервиса
cp m-rozg-bot.service /etc/systemd/system/

# Перезагрузите systemd
systemctl daemon-reload

# Запустите бота
systemctl start m-rozg-bot

# Включите автозапуск
systemctl enable m-rozg-bot

# Проверьте статус
systemctl status m-rozg-bot
```

## 5. Полезные команды

```bash
# Просмотр логов
journalctl -u m-rozg-bot -f

# Перезапуск бота
systemctl restart m-rozg-bot

# Остановка бота
systemctl stop m-rozg-bot

# Проверка статуса
systemctl status m-rozg-bot
```

## 6. Обновление бота

```bash
cd /opt/m_rozg_bot
git pull
systemctl restart m-rozg-bot