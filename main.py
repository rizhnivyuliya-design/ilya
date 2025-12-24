import os
import requests
import xml.etree.ElementTree as ET
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, CallbackContext
from dotenv import load_dotenv
import feedparser

# Загружаем переменные окружения из файла .env
load_dotenv()

# Получаем токены из переменных окружения
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TWOGIS_KEY = os.getenv("TWOGIS_KEY", "ваш_ключ_2gis_здесь")

# Состояния пользователя для обработки ввода
USER_STATES = {}


async def start(update: Update, context: CallbackContext):
    """Обработчик команды /start с клавиатурой"""
    keyboard = [
        ["📰 Новости", "📰 Новости RSS"],
        ["💱 Курс валют", "🗺 Поиск мест"],
        ["🚦 Дорожная ситуация", "❓ Помощь"]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

    await update.message.reply_text(
        "👋 Привет! Я информационный бот.\n"
        "Выберите интересующую вас информацию:",
        reply_markup=reply_markup
    )


async def help_command(update: Update, context: CallbackContext):
    """Обработчик команды /help"""
    help_text = (
        "ℹ️ *Доступные команды и функции:*\n\n"
        "*/start* - Главное меню с клавиатурой\n"
        "*/news* - Актуальная информация из 2ГИС\n"
        "*/realnews* - Новости из российских СМИ\n"
        "*/currency* - Курсы валют ЦБ РФ\n"
        "*/places <запрос>* - Поиск мест через 2ГИС\n"
        "*/traffic <город>* - Дорожная ситуация\n"
        "*/help* - Эта справка\n\n"
        "Или используйте кнопки меню ↓"
    )
    await update.message.reply_text(help_text, parse_mode='Markdown')


async def news(update: Update, context: CallbackContext):
    """Актуальная информация через 2ГИС API"""
    try:
        api_key = TWOGIS_KEY
        city = " ".join(context.args) if context.args else "Москва"

        # Ищем популярные/новые места в городе
        url = "https://catalog.api.2gis.ru/3.0/items"

        params = {
            'q': city,
            'fields': 'items.name,items.address,items.description,items.reviews,items.flags,items.point',
            'key': api_key,
            'page_size': 8,
            'sort': '-relevance'
        }

        response = requests.get(url, params=params, timeout=10)
        data = response.json()

        if data.get("meta", {}).get("code") == 200 and data.get("result", {}).get("items"):
            items = data["result"]["items"]

            news_text = f"📍 *Актуальная информация в {city}:*\n\n"

            for idx, item in enumerate(items[:6], 1):
                name = item.get('name', 'Без названия')
                address = item.get('address_name', 'Адрес не указан')
                description = item.get('description', '')
                flags = item.get('flags', [])
                reviews_count = item.get('reviews', {}).get('count', 0)

                # Выбираем эмодзи в зависимости от типа
                emoji = "📍"
                if 'новое' in flags or 'new' in flags:
                    emoji = "🆕"
                elif 'популярное' in flags or 'popular' in flags:
                    emoji = "🔥"

                news_text += f"{idx}. {emoji} *{name}*\n"
                news_text += f"   📍 {address}\n"

                if description and len(description) > 5:
                    if len(description) > 80:
                        description = description[:77] + "..."
                    news_text += f"   📝 {description}\n"

                if reviews_count > 0:
                    news_text += f"   💬 Отзывов: {reviews_count}\n"

                # Добавляем ссылку на 2ГИС
                lon = item.get('point', {}).get('lon')
                lat = item.get('point', {}).get('lat')
                if lon and lat:
                    news_text += f"   [🗺 Открыть в 2ГИС](https://2gis.ru/geo/{lon},{lat})\n"

                news_text += "\n"

            news_text += f"_Найдено мест: {len(items)}_"
            await update.message.reply_text(news_text, parse_mode='Markdown', disable_web_page_preview=True)

        else:
            await update.message.reply_text(
                f"ℹ️ Для города '{city}' пока нет информации.\n"
                f"Попробуйте команду /realnews для новостей."
            )

    except requests.exceptions.RequestException as e:
        await update.message.reply_text(f"⚠️ Ошибка подключения к 2ГИС: {str(e)}")
    except Exception as e:
        await update.message.reply_text(f"❌ Произошла ошибка: {str(e)}")


async def real_news(update: Update, context: CallbackContext):
    """Настоящие новости через RSS"""
    try:
        # RSS ленты российских новостных агентств
        feeds = [
            ("https://lenta.ru/rss/news", "Lenta.ru"),
            ("https://ria.ru/export/rss2/index.xml", "РИА Новости"),
            ("https://www.interfax.ru/rss.asp", "Интерфакс"),
            ("https://tass.ru/rss/v2.xml", "ТАСС"),
        ]

        all_news = []

        for feed_url, source in feeds:
            try:
                feed = feedparser.parse(feed_url)
                for entry in feed.entries[:3]:  # Берем 3 новости из каждого
                    title = entry.title
                    link = entry.link

                    # Очистка заголовка
                    clean_title = title[:100] + "..." if len(title) > 100 else title

                    all_news.append({
                        'title': clean_title,
                        'source': source,
                        'link': link
                    })

                    if len(all_news) >= 10:  # Максимум 10 новостей
                        break

            except Exception as e:
                print(f"Ошибка парсинга {source}: {e}")
                continue

        if all_news:
            news_text = "📰 *Последние новости России:*\n\n"

            for idx, news_item in enumerate(all_news, 1):
                news_text += f"{idx}. *{news_item['title']}*\n"
                news_text += f"   📰 {news_item['source']}\n"
                news_text += f"   [Читать]({news_item['link']})\n\n"

            await update.message.reply_text(news_text, parse_mode='Markdown', disable_web_page_preview=True)
        else:
            await update.message.reply_text("❌ Не удалось загрузить новости.")

    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")


async def currency(update: Update, context: CallbackContext):
    """Получение курсов валют от ЦБ РФ"""
    try:
        url = "https://www.cbr.ru/scripts/XML_daily.asp"
        response = requests.get(url, timeout=10)
        response.raise_for_status()

        response.encoding = 'windows-1251'
        root = ET.fromstring(response.text)

        currencies = {}
        target_currencies = ['USD', 'EUR', 'CNY', 'GBP', 'JPY']

        for valute in root.findall('Valute'):
            char_code = valute.find('CharCode').text
            if char_code in target_currencies:
                name = valute.find('Name').text
                value = valute.find('Value').text.replace(',', '.')
                nominal = valute.find('Nominal').text

                value_float = float(value)
                value_per_one = value_float / float(nominal) if int(nominal) > 1 else value_float

                currencies[char_code] = {
                    'name': name,
                    'value': value_per_one,
                    'nominal': nominal
                }

        currency_text = "💱 *Курсы валют ЦБ РФ:*\n\n"

        symbols = {
            'USD': '🇺🇸',
            'EUR': '🇪🇺',
            'CNY': '🇨🇳',
            'GBP': '🇬🇧',
            'JPY': '🇯🇵'
        }

        for code in target_currencies:
            if code in currencies:
                curr = currencies[code]
                symbol = symbols.get(code, '')
                currency_text += f"{symbol} *{code}* ({curr['name']}):\n"
                currency_text += f"   {curr['value']:.2f} ₽ за {curr['nominal']} единиц\n\n"

        date_str = root.attrib.get('Date', '')
        if date_str:
            currency_text += f"_Курсы на {date_str}_"

        await update.message.reply_text(currency_text, parse_mode='Markdown')

    except requests.exceptions.RequestException as e:
        await update.message.reply_text(f"⚠️ Ошибка подключения к серверу ЦБ РФ: {str(e)}")
    except ET.ParseError as e:
        await update.message.reply_text("❌ Ошибка обработки данных от ЦБ РФ")
    except Exception as e:
        await update.message.reply_text(f"❌ Произошла ошибка: {str(e)}")


async def places_command(update: Update, context: CallbackContext):
    """Обработчик команды /places для поиска мест"""
    if context.args:
        query = " ".join(context.args)
        await search_places(update, query)
    else:
        USER_STATES[update.effective_user.id] = 'awaiting_places_query'
        await update.message.reply_text(
            "🔍 *Введите запрос для поиска мест:*\n"
            "Например: `кафе Москва`, `аптека Санкт-Петербург`, `банкомат`",
            parse_mode='Markdown'
        )


async def traffic_command(update: Update, context: CallbackContext):
    """Обработчик команды /traffic для дорожной ситуации"""
    city = " ".join(context.args) if context.args else "Москва"
    await get_traffic_info(update, city)


async def get_traffic_info(update: Update, city: str):
    """Получение информации о дорожной ситуации"""
    try:
        api_key = TWOGIS_KEY

        search_url = "https://catalog.api.2gis.ru/3.0/items"
        search_params = {
            'q': f'{city} дорожная ситуация',
            'fields': 'items.name,items.address,items.description',
            'key': api_key,
            'page_size': 5
        }

        response = requests.get(search_url, params=search_params, timeout=10)
        data = response.json()

        traffic_text = f"🚦 *Дорожная ситуация в {city}:*\n\n"

        if data.get("meta", {}).get("code") == 200 and data.get("result", {}).get("items"):
            items = data["result"]["items"]

            for idx, item in enumerate(items, 1):
                name = item.get('name', 'Объект')
                address = item.get('address_name', 'Адрес не указан')
                description = item.get('description', '')

                if any(word in name.lower() for word in ['камера', 'видеонаблюдение']):
                    emoji = '📹'
                elif any(word in name.lower() for word in ['дтп', 'авария', 'происшествие']):
                    emoji = '🚨'
                elif any(word in name.lower() for word in ['пробка', 'затор', 'загруженность']):
                    emoji = '🚗'
                elif any(word in name.lower() for word in ['ремонт', 'ограничение']):
                    emoji = '🚧'
                else:
                    emoji = '📍'

                traffic_text += f"{idx}. {emoji} *{name}*\n"
                traffic_text += f"   📍 {address}\n"
                if description:
                    traffic_text += f"   ℹ️ {description[:100]}...\n"
                traffic_text += "\n"
        else:
            traffic_text += "ℹ️ Нет информации о текущих дорожных событиях.\n"

        traffic_text += "\n_Для детальной информации используйте карты 2ГИС._"

        await update.message.reply_text(traffic_text, parse_mode='Markdown')

    except requests.exceptions.RequestException as e:
        await update.message.reply_text(f"⚠️ Ошибка подключения к 2ГИС: {str(e)}")
    except Exception as e:
        await update.message.reply_text(f"❌ Произошла ошибка: {str(e)}")


async def search_places(update: Update, query: str):
    """Поиск мест через 2ГИС API"""
    try:
        api_key = TWOGIS_KEY
        url = f"https://catalog.api.2gis.ru/3.0/items"

        params = {
            'q': query,
            'fields': 'items.point,items.address,items.name,items.reviews,items.flags',
            'key': api_key,
            'page_size': 5
        }

        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        if data.get("meta", {}).get("code") == 200 and data.get("result", {}).get("items"):
            items = data["result"]["items"]

            map_text = f"🗺 *Результаты поиска для «{query}»:*\n\n"

            for idx, item in enumerate(items, 1):
                name = item.get('name', 'Без названия')
                address = item.get('address_name', 'Адрес не указан')

                lon = item.get('point', {}).get('lon')
                lat = item.get('point', {}).get('lat')

                reviews_count = item.get('reviews', {}).get('count', 0)
                reviews_text = f"💬 {reviews_count}" if reviews_count > 0 else ""

                flags = item.get('flags', [])
                flags_text = ""
                if flags:
                    flags_text = f" 🏷 {', '.join(flags[:2])}"

                map_text += f"{idx}. *{name}*\n"
                map_text += f"   📍 {address}\n"
                if reviews_text:
                    map_text += f"   {reviews_text}\n"
                if flags_text:
                    map_text += f"   {flags_text}\n"

                if lon and lat:
                    map_text += f"   [🗺 Открыть в 2ГИС](https://2gis.ru/geo/{lon},{lat})\n"

                map_text += "\n"

            await update.message.reply_text(map_text, parse_mode='Markdown', disable_web_page_preview=True)
        else:
            await update.message.reply_text(f"🔍 По запросу «{query}» ничего не найдено.")

    except requests.exceptions.RequestException as e:
        await update.message.reply_text(f"⚠️ Ошибка подключения к 2ГИС: {str(e)}")
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка при поиске мест: {str(e)}")


async def button_handler(update: Update, context: CallbackContext):
    """Обработчик нажатий на кнопки клавиатуры"""
    user_id = update.effective_user.id
    text = update.message.text

    if user_id in USER_STATES and USER_STATES[user_id] == 'awaiting_places_query':
        await search_places(update, text)
        USER_STATES.pop(user_id, None)

    elif user_id in USER_STATES and USER_STATES[user_id] == 'awaiting_traffic_city':
        await get_traffic_info(update, text)
        USER_STATES.pop(user_id, None)

    elif text == "📰 Новости":
        await news(update, context)  # 2ГИС версия
    elif text == "📰 Новости RSS":
        await real_news(update, context)  # RSS версия
    elif text == "💱 Курс валют":
        await currency(update, context)
    elif text == "🗺 Поиск мест":
        USER_STATES[user_id] = 'awaiting_places_query'
        await update.message.reply_text(
            "🔍 *Введите запрос для поиска мест:*\n"
            "Например: `кафе Москва`, `аптека`, `банкомат`",
            parse_mode='Markdown'
        )
    elif text == "🚦 Дорожная ситуация":
        USER_STATES[user_id] = 'awaiting_traffic_city'
        await update.message.reply_text(
            "🚗 *Введите город для проверки дорожной ситуации:*\n"
            "Например: `Москва`, `Санкт-Петербург`, `Новосибирск`",
            parse_mode='Markdown'
        )
    elif text == "❓ Помощь":
        await help_command(update, context)
    else:
        await search_places(update, text)


async def unknown_command(update: Update, context: CallbackContext):
    """Обработчик неизвестных команд"""
    await update.message.reply_text(
        "❓ Неизвестная команда.\n"
        "Введите /help для получения списка команд или используйте кнопки меню."
    )


def main():
    """Основная функция запуска бота"""
    if not TELEGRAM_TOKEN:
        print("❌ ОШИБКА: Не задан TELEGRAM_BOT_TOKEN!")
        print("Создайте файл .env со следующим содержанием:")
        print("TELEGRAM_BOT_TOKEN=ваш_токен_бота")
        print("TWOGIS_KEY=ваш_ключ_2gis")
        return

    if not TWOGIS_KEY or TWOGIS_KEY == "ваш_ключ_2gis_здесь":
        print("⚠️ ВНИМАНИЕ: Используется временный ключ 2ГИС.")
        print("Получите свой ключ на https://dev.2gis.ru")

    application = Application.builder().token(TELEGRAM_TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("news", news))
    application.add_handler(CommandHandler("realnews", real_news))
    application.add_handler(CommandHandler("currency", currency))
    application.add_handler(CommandHandler("places", places_command))
    application.add_handler(CommandHandler("traffic", traffic_command))

    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, button_handler))
    application.add_handler(MessageHandler(filters.COMMAND, unknown_command))

    print("🤖 Бот запущен...")
    print("ℹ️ Используется 2ГИС API и RSS ленты")
    print("⚠️ ВНИМАНИЕ: Замените TWOGIS_KEY в файле .env!")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()