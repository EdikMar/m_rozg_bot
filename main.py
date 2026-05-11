"""Точка входа приложения"""

import asyncio
import logging
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.exceptions import TelegramNetworkError
from aiohttp import web, ClientTimeout

from bot.config import settings
from bot.database.crud import db
from bot.handlers import user_handlers, admin_handlers
from bot.scheduler import Scheduler

Path("logs").mkdir(parents=True, exist_ok=True)

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/bot.log"),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


async def on_startup(bot: Bot, scheduler: Scheduler):
    """Действия при запуске бота"""
    logger.info("Бот запускается...")
    
    # Инициализация БД
    db.connect()
    logger.info("Подключение к базе данных установлено")
    
    # Запуск планировщика
    scheduler.start()
    
    # Устанавливаем webhook если указан URL
    if settings.is_webhook_mode:
        await bot.set_webhook(settings.WEBHOOK_URL)
        logger.info(f"Webhook установлен: {settings.WEBHOOK_URL}")
    else:
        try:
            await bot.delete_webhook()
            logger.info("Webhook удалён (режим polling)")
        except TelegramNetworkError as e:
            logger.warning(f"Не удалось удалить webhook (сетевая ошибка): {e}")
        except Exception as e:
            logger.warning(f"Не удалось удалить webhook: {e}")


async def on_shutdown(bot: Bot, scheduler: Scheduler):
    """Действия при остановке бота"""
    logger.info("Бот останавливается...")
    
    try:
        # Остановка планировщика
        scheduler.stop()
        
        # Закрываем подключение к БД
        await db.close()
        
        # Удаляем webhook с таймаутом
        try:
            await bot.delete_webhook()
        except Exception as e:
            logger.warning(f"Ошибка при удалении webhook: {e}")
        
        # Закрываем сессию с таймаутом
        try:
            await asyncio.wait_for(bot.session.close(), timeout=5.0)
        except asyncio.TimeoutError:
            logger.warning("Таймаут при закрытии сессии, принудительное завершение")
        except Exception as e:
            logger.warning(f"Ошибка при закрытии сессии: {e}")
        
        logger.info("Бот остановлен")
    except Exception as e:
        logger.error(f"Ошибка при остановке бота: {e}")


async def main():
    """Основная функция"""
    # Создаем бота и диспетчер
    bot = Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)
    
    # Создаем планировщик
    scheduler = Scheduler(bot)
    
    # Регистрируем роутеры
    dp.include_router(user_handlers.router)
    dp.include_router(admin_handlers.router)
    
    # Регистрируем хуки (aiogram определяет awaitability по async-def)
    async def _startup(bot: Bot):
        await on_startup(bot, scheduler)

    async def _shutdown(bot: Bot):
        await on_shutdown(bot, scheduler)

    dp.startup.register(_startup)
    dp.shutdown.register(_shutdown)
    
    try:
        if settings.is_webhook_mode:
            # Режим webhook
            app = web.Application()
            
            async def webhook_handler(request):
                update = await request.json()
                await dp.feed_update(bot, update)
                return web.Response()
            
            app.router.add_post('/webhook', webhook_handler)
            
            runner = web.AppRunner(app)
            await runner.setup()
            site = web.TCPSite(runner, '0.0.0.0', 8080)
            await site.start()
            
            logger.info("Webhook сервер запущен на порту 8080")
            
            # Запускаем опрос событий
            await dp.start_polling(bot)
        else:
            # Режим polling (для локальной разработки)
            logger.info("Запуск в режиме polling...")
            await dp.start_polling(bot)
    
    except KeyboardInterrupt:
        logger.info("Остановка по сигналу клавиатуры")
    finally:
        await on_shutdown(bot, scheduler)


if __name__ == "__main__":
    asyncio.run(main())
