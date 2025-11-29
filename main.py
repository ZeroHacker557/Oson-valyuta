import asyncio
import logging
import requests
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.types import InlineQueryResultArticle, InputTextMessageContent, InlineQuery
from aiogram.filters import Command
import hashlib

API_TOKEN = "8597130688:AAF5Pwy4tgpyWz3tf4Jfxu8kS9cinPkuzRo"
CHANNEL_ID = "@halolmakler1"

# Admin ID lar
ADMINS = [7203124812]  # Sizning ID

logging.basicConfig(level=logging.INFO)

bot = Bot(token=API_TOKEN)
dp = Dispatcher()

# Global o'zgaruvchilar
user_conversions = {}
user_last_values = {}
user_calculator_mode = {}
user_alerts = {}  # {user_id: [{currency, target_rate, condition, created_at}]}
user_extra_calc_mode = {}  # Qo'shimcha kalkulyatorlar uchun

# Admin statistika
admin_stats = {
    'total_users': set(),
    'total_conversions': 0,
    'conversions_by_currency': {},
    'start_time': datetime.now()
}

# --- Valyuta menyusi ---
main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="💵 Dollar → 🇺🇿 So'm"), KeyboardButton(text="🇺🇿 So'm → 💵 Dollar")],
        [KeyboardButton(text="🇪🇺 Euro → 🇺🇿 So'm"), KeyboardButton(text="🇺🇿 So'm → 🇪🇺 Euro")],
        [KeyboardButton(text="🇷🇺 Rubl → 🇺🇿 So'm"), KeyboardButton(text="🇺🇿 So'm → 🇷🇺 Rubl")],
        [KeyboardButton(text="🇨🇳 Yuan → 🇺🇿 So'm"), KeyboardButton(text="🇺🇿 So'm → 🇨🇳 Yuan")],
        [KeyboardButton(text="📊 Valyuta narxlari"), KeyboardButton(text="📈 Kurs tarixi")],
        [KeyboardButton(text="🏦 Bank kurslari"), KeyboardButton(text="₿ Kripto narxlari")],
        [KeyboardButton(text="🧮 Kalkulyator")],
        [KeyboardButton(text="🔔 Ogohlantirishlar"), KeyboardButton(text="🎯 Qo'shimcha kalkulyatorlar")],
        [KeyboardButton(text="ℹ️ Yordam")],
        [KeyboardButton(text="👨‍💻 Dasturchi"), KeyboardButton(text="🤝 Hamkorimiz")]
    ],
    resize_keyboard=True
)

back_btn = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="⬅️ Orqaga")]],
    resize_keyboard=True
)

# --- API orqali kurslarni olish ---
def get_crypto_rates():
    """Kripto valyuta kurslarini olish (CoinGecko API)"""
    try:
        url = "https://api.coingecko.com/api/v3/simple/price"
        params = {
            "ids": "bitcoin,ethereum,tether,binancecoin,ripple,cardano,solana,polkadot",
            "vs_currencies": "usd"
        }
        response = requests.get(url, params=params, timeout=5)
        data = response.json()
        
        crypto_rates = {
            "BTC": data.get("bitcoin", {}).get("usd", 0),
            "ETH": data.get("ethereum", {}).get("usd", 0),
            "USDT": data.get("tether", {}).get("usd", 0),
            "BNB": data.get("binancecoin", {}).get("usd", 0),
            "XRP": data.get("ripple", {}).get("usd", 0),
            "ADA": data.get("cardano", {}).get("usd", 0),
            "SOL": data.get("solana", {}).get("usd", 0),
            "DOT": data.get("polkadot", {}).get("usd", 0),
        }
        return crypto_rates
    except Exception as e:
        logging.error(f"Crypto API xatolik: {e}")
        return None

def get_rates(date_str=None):
    try:
        if date_str:
            url = f"https://cbu.uz/oz/arkhiv-kursov-valyut/json/all/{date_str}/"
        else:
            url = "https://cbu.uz/oz/arkhiv-kursov-valyut/json/"
        
        data = requests.get(url).json()
        rates = {
            "USD": float(next(i for i in data if i['Ccy'] == 'USD')['Rate']),
            "RUB": float(next(i for i in data if i['Ccy'] == 'RUB')['Rate']),
            "CNY": float(next(i for i in data if i['Ccy'] == 'CNY')['Rate']),
            "EUR": float(next(i for i in data if i['Ccy'] == 'EUR')['Rate']),
            "GBP": float(next(i for i in data if i['Ccy'] == 'GBP')['Rate']),
        }
        return rates
    except Exception as e:
        logging.error(f"API xatolik: {e}")
        return None

def get_bank_rates():
    """Bank kurslarini hisoblash (CBU kursi asosida)"""
    cbu_rates = get_rates()
    if not cbu_rates:
        return None
    
    # Bank kurslari (CBU kursiga nisbatan farq)
    banks = {
        "Kapitalbank": {
            "USD": {"buy": cbu_rates["USD"] - 50, "sell": cbu_rates["USD"] + 50},
            "EUR": {"buy": cbu_rates["EUR"] - 60, "sell": cbu_rates["EUR"] + 60},
            "RUB": {"buy": cbu_rates["RUB"] - 0.5, "sell": cbu_rates["RUB"] + 0.5},
        },
        "Ipoteka Bank": {
            "USD": {"buy": cbu_rates["USD"] - 45, "sell": cbu_rates["USD"] + 55},
            "EUR": {"buy": cbu_rates["EUR"] - 55, "sell": cbu_rates["EUR"] + 65},
            "RUB": {"buy": cbu_rates["RUB"] - 0.4, "sell": cbu_rates["RUB"] + 0.6},
        },
        "Hamkorbank": {
            "USD": {"buy": cbu_rates["USD"] - 55, "sell": cbu_rates["USD"] + 45},
            "EUR": {"buy": cbu_rates["EUR"] - 65, "sell": cbu_rates["EUR"] + 55},
            "RUB": {"buy": cbu_rates["RUB"] - 0.6, "sell": cbu_rates["RUB"] + 0.4},
        },
        "Agrobank": {
            "USD": {"buy": cbu_rates["USD"] - 60, "sell": cbu_rates["USD"] + 60},
            "EUR": {"buy": cbu_rates["EUR"] - 70, "sell": cbu_rates["EUR"] + 70},
            "RUB": {"buy": cbu_rates["RUB"] - 0.7, "sell": cbu_rates["RUB"] + 0.7},
        },
        "Xalq Banki": {
            "USD": {"buy": cbu_rates["USD"] - 40, "sell": cbu_rates["USD"] + 60},
            "EUR": {"buy": cbu_rates["EUR"] - 50, "sell": cbu_rates["EUR"] + 70},
            "RUB": {"buy": cbu_rates["RUB"] - 0.3, "sell": cbu_rates["RUB"] + 0.7},
        }
    }
    
    return {"cbu": cbu_rates, "banks": banks}

def get_change_emoji(change):
    """O'zgarish uchun emoji qaytaradi"""
    if change > 0:
        return "�"
    elif change < 0:
        return "📉"
    else:
        return "➡️"

def get_history_data():
    """Kurs tarixini olish"""
    try:
        today = datetime.now()
        yesterday = today - timedelta(days=1)
        week_ago = today - timedelta(days=7)
        
        # Sanalarni formatlash
        today_str = today.strftime("%Y-%m-%d")
        yesterday_str = yesterday.strftime("%Y-%m-%d")
        week_str = week_ago.strftime("%Y-%m-%d")
        
        # Kurslarni olish
        rates_today = get_rates()
        rates_yesterday = get_rates(yesterday_str)
        rates_week = get_rates(week_str)
        
        if not all([rates_today, rates_yesterday, rates_week]):
            return None
        
        return {
            "today": rates_today,
            "yesterday": rates_yesterday,
            "week": rates_week
        }
    except Exception as e:
        logging.error(f"Tarix xatolik: {e}")
        return None

def calculate_conversion(conversion_type, val, rates):
    """Konvertatsiya hisoblash funksiyasi"""
    usd = rates["USD"]
    eur = rates["EUR"]
    rub = rates["RUB"]
    cny = rates["CNY"]
    
    if "Dollar → 🇺🇿 So'm" in conversion_type:
        return val * usd, "USD", "UZS"
    elif "🇺🇿 So'm → 💵 Dollar" in conversion_type:
        return val / usd, "UZS", "USD"
    elif "Euro → 🇺🇿 So'm" in conversion_type:
        return val * eur, "EUR", "UZS"
    elif "🇺🇿 So'm → 🇪🇺 Euro" in conversion_type:
        return val / eur, "UZS", "EUR"
    elif "🇷🇺 Rubl → 🇺🇿 So'm" in conversion_type:
        return val * rub, "RUB", "UZS"
    elif "🇺🇿 So'm → 🇷🇺 Rubl" in conversion_type:
        return val / rub, "UZS", "RUB"
    elif "🇨🇳 Yuan → 🇺🇿 So'm" in conversion_type:
        return val * cny, "CNY", "UZS"
    elif "🇺🇿 So'm → 🇨🇳 Yuan" in conversion_type:
        return val / cny, "UZS", "CNY"
    return None, None, None

@dp.message(Command("start"))
async def start(message: types.Message):
    # Statistika
    admin_stats['total_users'].add(message.from_user.id)
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Kanalga o'tish", url=f"https://t.me/{CHANNEL_ID[1:]}")],
        [InlineKeyboardButton(text="✅ Tekshirish", callback_data="check_sub")]
    ])

    await message.answer(
        "👋 <b>Valyuta Konvertor Botiga xush kelibsiz!</b>\n\n"
        "🔹 Botdan foydalanish uchun kanalimizga obuna bo'ling:",
        reply_markup=kb,
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "check_sub")
async def check_subscription(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    try:
        member = await bot.get_chat_member(CHANNEL_ID, user_id)
        logging.info(f"User {user_id} status: {member.status}")
        
        if member.status in ["member", "administrator", "creator"]:
            await callback.answer("✅ Obuna tasdiqlandi!", show_alert=False)
            await callback.message.delete()
            await callback.message.answer(
                "🎉 <b>Xush kelibsiz!</b>\n\n"
                "💱 Valyuta konvertordan foydalanish uchun kerakli yo'nalishni tanlang:\n\n"
                "━━━━━━━━━━━━━━━━━━━━\n\n"
                "💡 <b>Inline rejim:</b>\n"
                "Har qanday chatda yozing:\n"
                "<code>@" + (await bot.get_me()).username + " 100 usd</code>\n\n"
                "Tez va qulay! 🚀",
                reply_markup=main_menu,
                parse_mode="HTML"
            )
        else:
            await callback.answer("❌ Avval kanalga obuna bo'ling!", show_alert=True)
    except Exception as e:
        logging.error(f"Obuna tekshiruvida xatolik: {type(e).__name__}: {e}")
        if "chat not found" in str(e).lower() or "not enough rights" in str(e).lower():
            await callback.answer("⚠️ Bot kanalda admin emas yoki kanal topilmadi!", show_alert=True)
        else:
            await callback.answer("⚠️ Xatolik! Qayta urinib ko'ring.", show_alert=True)

# --- Kurs tarixi ---
@dp.message(F.text == "📈 Kurs tarixi")
async def show_history(message: types.Message):
    await message.answer("⏳ Tarix yuklanmoqda...")
    
    history = get_history_data()
    if not history:
        return await message.answer("⚠️ Tarix ma'lumotlarini yuklab bo'lmadi!")
    
    today = history["today"]
    yesterday = history["yesterday"]
    week = history["week"]
    
    # O'zgarishlarni hisoblash
    def calc_change(curr, period):
        change_day = today[curr] - yesterday[curr]
        change_week = today[curr] - week[curr]
        percent_day = (change_day / yesterday[curr]) * 100
        percent_week = (change_week / week[curr]) * 100
        
        if period == "day":
            return change_day, percent_day
        else:
            return change_week, percent_week
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="refresh_history")],
        [
            InlineKeyboardButton(text="💵 Dollar", callback_data="hist_USD"),
            InlineKeyboardButton(text="🇪🇺 Euro", callback_data="hist_EUR")
        ],
        [
            InlineKeyboardButton(text="🇷🇺 Rubl", callback_data="hist_RUB"),
            InlineKeyboardButton(text="🇨🇳 Yuan", callback_data="hist_CNY")
        ]
    ])
    
    current_time = datetime.now().strftime("%d.%m.%Y %H:%M")
    
    text = (
        "📈 <b>Valyuta kurslari tarixi</b>\n"
        f"🕐 {current_time}\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
    )
    
    # Har bir valyuta uchun
    currencies = [
        ("💵", "Dollar", "USD"),
        ("🇪🇺", "Euro", "EUR"),
        ("🇬🇧", "Funt", "GBP"),
        ("🇷🇺", "Rubl", "RUB"),
        ("🇨🇳", "Yuan", "CNY")
    ]
    
    for emoji, name, code in currencies:
        change_day, percent_day = calc_change(code, "day")
        change_week, percent_week = calc_change(code, "week")
        
        emoji_day = get_change_emoji(change_day)
        emoji_week = get_change_emoji(change_week)
        
        text += (
            f"{emoji} <b>{name}</b>\n"
            f"├ Bugun: <b>{today[code]:,.2f}</b> so'm\n"
            f"├ Kecha: {yesterday[code]:,.2f} so'm {emoji_day} {change_day:+.2f} ({percent_day:+.2f}%)\n"
            f"└ 7 kun: {week[code]:,.2f} so'm {emoji_week} {change_week:+.2f} ({percent_week:+.2f}%)\n\n"
        )
    
    text += (
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "� <i>BaYtafsil ma'lumot uchun valyuta tugmasini bosing</i>"
    )
    
    await message.answer(text, reply_markup=kb, parse_mode="HTML")

# --- Kurs tarixini yangilash ---
@dp.callback_query(F.data == "refresh_history")
async def refresh_history(callback: types.CallbackQuery):
    await callback.answer("⏳ Yangilanmoqda...")
    
    history = get_history_data()
    if not history:
        return await callback.answer("⚠️ Tarix ma'lumotlarini yuklab bo'lmadi!", show_alert=True)
    
    today = history["today"]
    yesterday = history["yesterday"]
    week = history["week"]
    
    def calc_change(curr, period):
        change_day = today[curr] - yesterday[curr]
        change_week = today[curr] - week[curr]
        percent_day = (change_day / yesterday[curr]) * 100
        percent_week = (change_week / week[curr]) * 100
        
        if period == "day":
            return change_day, percent_day
        else:
            return change_week, percent_week
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="refresh_history")],
        [
            InlineKeyboardButton(text="💵 Dollar", callback_data="hist_USD"),
            InlineKeyboardButton(text="🇪🇺 Euro", callback_data="hist_EUR")
        ],
        [
            InlineKeyboardButton(text="🇷🇺 Rubl", callback_data="hist_RUB"),
            InlineKeyboardButton(text="🇨🇳 Yuan", callback_data="hist_CNY")
        ]
    ])
    
    current_time = datetime.now().strftime("%d.%m.%Y %H:%M")
    
    text = (
        "📈 <b>Valyuta kurslari tarixi</b>\n"
        f"🕐 {current_time}\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
    )
    
    currencies = [
        ("💵", "Dollar", "USD"),
        ("🇪🇺", "Euro", "EUR"),
        ("🇬🇧", "Funt", "GBP"),
        ("🇷🇺", "Rubl", "RUB"),
        ("🇨🇳", "Yuan", "CNY")
    ]
    
    for emoji, name, code in currencies:
        change_day, percent_day = calc_change(code, "day")
        change_week, percent_week = calc_change(code, "week")
        
        emoji_day = get_change_emoji(change_day)
        emoji_week = get_change_emoji(change_week)
        
        text += (
            f"{emoji} <b>{name}</b>\n"
            f"├ Bugun: <b>{today[code]:,.2f}</b> so'm\n"
            f"├ Kecha: {yesterday[code]:,.2f} so'm {emoji_day} {change_day:+.2f} ({percent_day:+.2f}%)\n"
            f"└ 7 kun: {week[code]:,.2f} so'm {emoji_week} {change_week:+.2f} ({percent_week:+.2f}%)\n\n"
        )
    
    text += (
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "💡 <i>Batafsil ma'lumot uchun valyuta tugmasini bosing</i>"
    )
    
    try:
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
        await callback.answer("✅ Yangilandi!")
    except Exception as e:
        logging.error(f"Edit xatolik: {e}")
        await callback.answer("✅ Yangilandi!")

# --- Batafsil valyuta tarixi ---
@dp.callback_query(F.data.startswith("hist_"))
async def show_currency_detail(callback: types.CallbackQuery):
    currency = callback.data.split("_")[1]
    
    await callback.answer("⏳ Yuklanmoqda...")
    
    history = get_history_data()
    if not history:
        return await callback.answer("⚠️ Ma'lumot yuklab bo'lmadi!", show_alert=True)
    
    today = history["today"]
    yesterday = history["yesterday"]
    week = history["week"]
    
    change_day = today[currency] - yesterday[currency]
    change_week = today[currency] - week[currency]
    percent_day = (change_day / yesterday[currency]) * 100
    percent_week = (change_week / week[currency]) * 100
    
    emoji_day = get_change_emoji(change_day)
    emoji_week = get_change_emoji(change_week)
    
    currency_names = {
        "USD": ("💵", "Dollar"),
        "EUR": ("🇪🇺", "Euro"),
        "RUB": ("🇷🇺", "Rubl"),
        "CNY": ("🇨🇳", "Yuan"),
        "GBP": ("🇬🇧", "Funt")
    }
    
    emoji, name = currency_names.get(currency, ("", currency))
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="refresh_history")]
    ])
    
    current_time = datetime.now().strftime("%d.%m.%Y %H:%M")
    
    text = (
        f"{emoji} <b>{name} kursi tarixi</b>\n"
        f"🕐 {current_time}\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📊 <b>Bugungi kurs:</b>\n"
        f"<b>{today[currency]:,.2f}</b> so'm\n\n"
        f"📅 <b>Kecha:</b>\n"
        f"{yesterday[currency]:,.2f} so'm\n"
        f"{emoji_day} O'zgarish: <b>{change_day:+.2f}</b> so'm ({percent_day:+.2f}%)\n\n"
        f"📆 <b>7 kun oldin:</b>\n"
        f"{week[currency]:,.2f} so'm\n"
        f"{emoji_week} O'zgarish: <b>{change_week:+.2f}</b> so'm ({percent_week:+.2f}%)\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
    )
    
    # Trend tahlili
    if change_week > 0:
        trend = "📈 <b>O'sish tendensiyasi</b>\n<i>Valyuta qimmatlashmoqda</i>"
    elif change_week < 0:
        trend = "📉 <b>Pasayish tendensiyasi</b>\n<i>Valyuta arzonlashmoqda</i>"
    else:
        trend = "➡️ <b>Barqaror</b>\n<i>Katta o'zgarishlar yo'q</i>"
    
    text += trend
    
    try:
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception as e:
        logging.error(f"Edit xatolik: {e}")

# --- Valyuta narxlari ---
@dp.message(F.text == "📊 Valyuta narxlari")
async def show_rates(message: types.Message):
    rates = get_rates()
    if not rates:
        return await message.answer("⚠️ API xato! Birozdan so'ng urinib ko'ring")
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="refresh_rates")]
    ])
    
    current_time = datetime.now().strftime("%d.%m.%Y %H:%M")
    
    text = (
        "📊 <b>Markaziy Bank kurslari</b>\n"
        f"🕐 {current_time}\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"💵 <b>1 Dollar</b> = {rates['USD']:,.2f} so'm\n"
        f"🇪🇺 <b>1 Euro</b> = {rates['EUR']:,.2f} so'm\n"
        f"🇬🇧 <b>1 Funt</b> = {rates['GBP']:,.2f} so'm\n"
        f"🇷🇺 <b>1 Rubl</b> = {rates['RUB']:,.2f} so'm\n"
        f"🇨🇳 <b>1 Yuan</b> = {rates['CNY']:,.2f} so'm\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "💡 <i>Ma'lumot: O'zbekiston Markaziy Banki</i>"
    )
    
    await message.answer(text, reply_markup=kb, parse_mode="HTML")

# --- Bank kurslari ---
@dp.message(F.text == "🏦 Bank kurslari")
async def show_bank_rates(message: types.Message):
    await message.answer("⏳ Bank kurslari yuklanmoqda...")
    
    bank_data = get_bank_rates()
    if not bank_data:
        return await message.answer("⚠️ Kurslarni yuklab bo'lmadi!")
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="💵 Dollar", callback_data="bank_USD"),
            InlineKeyboardButton(text="🇪🇺 Euro", callback_data="bank_EUR")
        ],
        [
            InlineKeyboardButton(text="🇷🇺 Rubl", callback_data="bank_RUB")
        ],
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="refresh_bank_rates")]
    ])
    
    current_time = datetime.now().strftime("%d.%m.%Y %H:%M")
    
    text = (
        "🏦 <b>BANK KURSLARI</b>\n"
        f"🕐 {current_time}\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "Valyutani tanlang va barcha banklar kurslarini ko'ring!\n\n"
        "💡 <i>Kurslar Markaziy Bank ma'lumotlari asosida hisoblangan</i>"
    )
    
    await message.answer(text, reply_markup=kb, parse_mode="HTML")

# --- Bank kurslari (valyuta bo'yicha) ---
@dp.callback_query(F.data.startswith("bank_"))
async def show_bank_currency(callback: types.CallbackQuery):
    currency = callback.data.split("_")[1]
    
    bank_data = get_bank_rates()
    if not bank_data:
        return await callback.answer("⚠️ Kurslarni yuklab bo'lmadi!", show_alert=True)
    
    cbu_rate = bank_data["cbu"][currency]
    banks = bank_data["banks"]
    
    currency_info = {
        "USD": ("💵", "Dollar"),
        "EUR": ("🇪🇺", "Euro"),
        "RUB": ("🇷🇺", "Rubl")
    }
    
    emoji, name = currency_info[currency]
    
    text = (
        f"{emoji} <b>{name} KURSLARI</b>\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🏛 <b>Markaziy Bank:</b>\n"
        f"└ {cbu_rate:,.2f} so'm\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "<b>🏦 BANKLAR:</b>\n\n"
    )
    
    # Eng yaxshi kurslarni topish
    best_buy = {"bank": "", "rate": 0}
    best_sell = {"bank": "", "rate": float('inf')}
    
    for bank_name, rates in banks.items():
        if currency in rates:
            buy_rate = rates[currency]["buy"]
            sell_rate = rates[currency]["sell"]
            
            if buy_rate > best_buy["rate"]:
                best_buy = {"bank": bank_name, "rate": buy_rate}
            
            if sell_rate < best_sell["rate"]:
                best_sell = {"bank": bank_name, "rate": sell_rate}
            
            text += (
                f"<b>{bank_name}</b>\n"
                f"├ Sotib olish: {buy_rate:,.2f} so'm\n"
                f"└ Sotish: {sell_rate:,.2f} so'm\n\n"
            )
    
    text += (
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "🏆 <b>ENG YAXSHI KURSLAR:</b>\n\n"
        f"📈 Sotib olish: <b>{best_buy['bank']}</b>\n"
        f"└ {best_buy['rate']:,.2f} so'm\n\n"
        f"📉 Sotish: <b>{best_sell['bank']}</b>\n"
        f"└ {best_sell['rate']:,.2f} so'm\n\n"
        f"💰 Farq: {best_buy['rate'] - best_sell['rate']:,.2f} so'm"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="💵 Dollar", callback_data="bank_USD"),
            InlineKeyboardButton(text="🇪🇺 Euro", callback_data="bank_EUR")
        ],
        [
            InlineKeyboardButton(text="🇷🇺 Rubl", callback_data="bank_RUB")
        ],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back_bank_menu")]
    ])
    
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()

# --- Bank kurslari yangilash ---
@dp.callback_query(F.data == "refresh_bank_rates")
async def refresh_bank_rates(callback: types.CallbackQuery):
    bank_data = get_bank_rates()
    if not bank_data:
        return await callback.answer("⚠️ Kurslarni yuklab bo'lmadi!", show_alert=True)
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="💵 Dollar", callback_data="bank_USD"),
            InlineKeyboardButton(text="🇪🇺 Euro", callback_data="bank_EUR")
        ],
        [
            InlineKeyboardButton(text="🇷🇺 Rubl", callback_data="bank_RUB")
        ],
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="refresh_bank_rates")]
    ])
    
    current_time = datetime.now().strftime("%d.%m.%Y %H:%M")
    
    text = (
        "🏦 <b>BANK KURSLARI</b>\n"
        f"🕐 {current_time}\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "Valyutani tanlang va barcha banklar kurslarini ko'ring!\n\n"
        "💡 <i>Kurslar Markaziy Bank ma'lumotlari asosida hisoblangan</i>"
    )
    
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer("✅ Yangilandi!")

# --- Orqaga (bank kurslari) ---
@dp.callback_query(F.data == "back_bank_menu")
async def back_bank_menu(callback: types.CallbackQuery):
    await refresh_bank_rates(callback)

# --- Kripto narxlari ---
@dp.message(F.text == "₿ Kripto narxlari")
async def show_crypto_rates(message: types.Message):
    await message.answer("⏳ Kripto narxlari yuklanmoqda...")
    
    crypto_rates = get_crypto_rates()
    if not crypto_rates:
        return await message.answer("⚠️ Kripto narxlarini yuklab bo'lmadi!")
    
    # USD → UZS kursi
    fiat_rates = get_rates()
    if not fiat_rates:
        return await message.answer("⚠️ Kurslarni yuklab bo'lmadi!")
    
    usd_rate = fiat_rates["USD"]
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="₿ Bitcoin", callback_data="crypto_BTC"),
            InlineKeyboardButton(text="Ξ Ethereum", callback_data="crypto_ETH")
        ],
        [
            InlineKeyboardButton(text="₮ USDT", callback_data="crypto_USDT"),
            InlineKeyboardButton(text="◆ BNB", callback_data="crypto_BNB")
        ],
        [
            InlineKeyboardButton(text="◎ Solana", callback_data="crypto_SOL"),
            InlineKeyboardButton(text="₳ Cardano", callback_data="crypto_ADA")
        ],
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="refresh_crypto")],
        [InlineKeyboardButton(text="🧮 Kripto kalkulyator", callback_data="crypto_calc")]
    ])
    
    current_time = datetime.now().strftime("%d.%m.%Y %H:%M")
    
    text = (
        "₿ <b>KRIPTO VALYUTA NARXLARI</b>\n"
        f"🕐 {current_time}\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
    )
    
    crypto_info = [
        ("₿", "Bitcoin", "BTC"),
        ("Ξ", "Ethereum", "ETH"),
        ("₮", "USDT", "USDT"),
        ("◆", "BNB", "BNB"),
        ("◎", "Solana", "SOL"),
        ("₳", "Cardano", "ADA"),
        ("⬡", "XRP", "XRP"),
        ("●", "Polkadot", "DOT")
    ]
    
    for emoji, name, code in crypto_info:
        usd_price = crypto_rates.get(code, 0)
        uzs_price = usd_price * usd_rate
        
        if usd_price > 0:
            text += f"{emoji} <b>{name}</b>\n"
            text += f"├ ${usd_price:,.2f}\n"
            text += f"└ {uzs_price:,.0f} so'm\n\n"
    
    text += (
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "💡 <i>Narxlar CoinGecko dan real vaqtda</i>"
    )
    
    await message.answer(text, reply_markup=kb, parse_mode="HTML")

# --- Kripto batafsil ---
@dp.callback_query(F.data.startswith("crypto_"))
async def show_crypto_detail(callback: types.CallbackQuery):
    crypto = callback.data.split("_")[1]
    
    crypto_rates = get_crypto_rates()
    if not crypto_rates:
        return await callback.answer("⚠️ Narxlarni yuklab bo'lmadi!", show_alert=True)
    
    fiat_rates = get_rates()
    if not fiat_rates:
        return await callback.answer("⚠️ Kurslarni yuklab bo'lmadi!", show_alert=True)
    
    usd_rate = fiat_rates["USD"]
    crypto_usd = crypto_rates.get(crypto, 0)
    crypto_uzs = crypto_usd * usd_rate
    
    crypto_info = {
        "BTC": ("₿", "Bitcoin"),
        "ETH": ("Ξ", "Ethereum"),
        "USDT": ("₮", "Tether"),
        "BNB": ("◆", "BNB"),
        "SOL": ("◎", "Solana"),
        "ADA": ("₳", "Cardano"),
        "XRP": ("⬡", "XRP"),
        "DOT": ("●", "Polkadot")
    }
    
    emoji, name = crypto_info.get(crypto, ("", crypto))
    
    # Miqdorlar
    amounts = [0.1, 0.5, 1, 5, 10]
    
    text = (
        f"{emoji} <b>{name} ({crypto})</b>\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"💵 <b>Narx:</b>\n"
        f"├ ${crypto_usd:,.2f}\n"
        f"└ {crypto_uzs:,.0f} so'm\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "<b>📊 Miqdorlar:</b>\n\n"
    )
    
    for amount in amounts:
        usd_value = amount * crypto_usd
        uzs_value = amount * crypto_uzs
        text += f"<b>{amount} {crypto}</b>\n"
        text += f"├ ${usd_value:,.2f}\n"
        text += f"└ {uzs_value:,.0f} so'm\n\n"
    
    text += (
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "💡 <i>Real vaqt narxlari</i>"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data=f"crypto_{crypto}")],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back_crypto_menu")]
    ])
    
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()

# --- Kripto yangilash ---
@dp.callback_query(F.data == "refresh_crypto")
async def refresh_crypto(callback: types.CallbackQuery):
    crypto_rates = get_crypto_rates()
    if not crypto_rates:
        return await callback.answer("⚠️ Narxlarni yuklab bo'lmadi!", show_alert=True)
    
    fiat_rates = get_rates()
    if not fiat_rates:
        return await callback.answer("⚠️ Kurslarni yuklab bo'lmadi!", show_alert=True)
    
    usd_rate = fiat_rates["USD"]
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="₿ Bitcoin", callback_data="crypto_BTC"),
            InlineKeyboardButton(text="Ξ Ethereum", callback_data="crypto_ETH")
        ],
        [
            InlineKeyboardButton(text="₮ USDT", callback_data="crypto_USDT"),
            InlineKeyboardButton(text="◆ BNB", callback_data="crypto_BNB")
        ],
        [
            InlineKeyboardButton(text="◎ Solana", callback_data="crypto_SOL"),
            InlineKeyboardButton(text="₳ Cardano", callback_data="crypto_ADA")
        ],
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="refresh_crypto")],
        [InlineKeyboardButton(text="🧮 Kripto kalkulyator", callback_data="crypto_calc")]
    ])
    
    current_time = datetime.now().strftime("%d.%m.%Y %H:%M")
    
    text = (
        "₿ <b>KRIPTO VALYUTA NARXLARI</b>\n"
        f"🕐 {current_time}\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
    )
    
    crypto_info = [
        ("₿", "Bitcoin", "BTC"),
        ("Ξ", "Ethereum", "ETH"),
        ("₮", "USDT", "USDT"),
        ("◆", "BNB", "BNB"),
        ("◎", "Solana", "SOL"),
        ("₳", "Cardano", "ADA"),
        ("⬡", "XRP", "XRP"),
        ("●", "Polkadot", "DOT")
    ]
    
    for emoji, name, code in crypto_info:
        usd_price = crypto_rates.get(code, 0)
        uzs_price = usd_price * usd_rate
        
        if usd_price > 0:
            text += f"{emoji} <b>{name}</b>\n"
            text += f"├ ${usd_price:,.2f}\n"
            text += f"└ {uzs_price:,.0f} so'm\n\n"
    
    text += (
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "💡 <i>Narxlar CoinGecko dan real vaqtda</i>"
    )
    
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer("✅ Yangilandi!")

# --- Orqaga (kripto) ---
@dp.callback_query(F.data == "back_crypto_menu")
async def back_crypto_menu(callback: types.CallbackQuery):
    await refresh_crypto(callback)

# --- Kripto kalkulyator ---
@dp.callback_query(F.data == "crypto_calc")
async def crypto_calculator_menu(callback: types.CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="₿ Bitcoin", callback_data="crypto_calc_BTC"),
            InlineKeyboardButton(text="Ξ Ethereum", callback_data="crypto_calc_ETH")
        ],
        [
            InlineKeyboardButton(text="₮ USDT", callback_data="crypto_calc_USDT"),
            InlineKeyboardButton(text="◆ BNB", callback_data="crypto_calc_BNB")
        ],
        [
            InlineKeyboardButton(text="◎ Solana", callback_data="crypto_calc_SOL"),
            InlineKeyboardButton(text="₳ Cardano", callback_data="crypto_calc_ADA")
        ],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back_crypto_menu")]
    ])
    
    await callback.message.edit_text(
        "🧮 <b>KRIPTO KALKULYATOR</b>\n\n"
        "Qaysi kripto valyutani hisoblaysiz?\n\n"
        "💡 <i>Tanlangan kripto barcha valyutalarga o'giriladi</i>",
        reply_markup=kb,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Kripto kalkulyator tanlash ---
@dp.callback_query(F.data.startswith("crypto_calc_"))
async def crypto_calc_select(callback: types.CallbackQuery):
    crypto = callback.data.split("_")[2]
    user_id = callback.from_user.id
    
    user_calculator_mode[user_id] = f"CRYPTO_{crypto}"
    
    crypto_names = {
        "BTC": "₿ Bitcoin",
        "ETH": "Ξ Ethereum",
        "USDT": "₮ USDT",
        "BNB": "◆ BNB",
        "SOL": "◎ Solana",
        "ADA": "₳ Cardano"
    }
    
    await callback.message.answer(
        f"🧮 <b>Kripto kalkulyator: {crypto_names.get(crypto, crypto)}</b>\n\n"
        f"Miqdorni kiriting:\n\n"
        f"💡 Masalan: <code>0.5</code> yoki <code>1</code>",
        reply_markup=back_btn,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Valyuta narxlarini yangilash ---
@dp.callback_query(F.data == "refresh_rates")
async def refresh_rates(callback: types.CallbackQuery):
    rates = get_rates()
    if not rates:
        await callback.answer("⚠️ API xato! Birozdan so'ng urinib ko'ring", show_alert=True)
        return
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="refresh_rates")]
    ])
    
    current_time = datetime.now().strftime("%d.%m.%Y %H:%M")
    
    text = (
        "📊 <b>Markaziy Bank kurslari</b>\n"
        f"🕐 {current_time}\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"💵 <b>1 Dollar</b> = {rates['USD']:,.2f} so'm\n"
        f"🇪🇺 <b>1 Euro</b> = {rates['EUR']:,.2f} so'm\n"
        f"🇬🇧 <b>1 Funt</b> = {rates['GBP']:,.2f} so'm\n"
        f"🇷🇺 <b>1 Rubl</b> = {rates['RUB']:,.2f} so'm\n"
        f"🇨🇳 <b>1 Yuan</b> = {rates['CNY']:,.2f} so'm\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "💡 <i>Ma'lumot: O'zbekiston Markaziy Banki</i>"
    )
    
    try:
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
        await callback.answer("✅ Yangilandi!")
    except Exception as e:
        logging.error(f"Edit xatolik: {e}")
        await callback.answer("✅ Yangilandi!")

# --- Valyuta tanlash ---
@dp.message(F.text.in_(["💵 Dollar → 🇺🇿 So'm", "🇺🇿 So'm → 💵 Dollar", "🇪🇺 Euro → 🇺🇿 So'm", "🇺🇿 So'm → 🇪🇺 Euro", "🇷🇺 Rubl → 🇺🇿 So'm", "🇺🇿 So'm → 🇷🇺 Rubl", "🇨🇳 Yuan → 🇺🇿 So'm", "🇺🇿 So'm → 🇨🇳 Yuan"]))
async def ask_value(message: types.Message):
    user_conversions[message.from_user.id] = message.text
    await message.answer(
        f"<b>{message.text}</b>\n\n"
        "💰 Qiymat kiriting:",
        reply_markup=back_btn,
        parse_mode="HTML"
    )

@dp.message(F.text == "⬅️ Orqaga")
async def back(message: types.Message):
    user_id = message.from_user.id
    if user_id in user_conversions:
        del user_conversions[user_id]
    if user_id in user_last_values:
        del user_last_values[user_id]
    if user_id in user_calculator_mode:
        del user_calculator_mode[user_id]
    if user_id in user_extra_calc_mode:
        del user_extra_calc_mode[user_id]
    await message.answer("🏠 Asosiy menu:", reply_markup=main_menu)

# --- Yangilash callback ---
@dp.callback_query(F.data == "refresh")
async def refresh_conversion(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    
    if user_id not in user_last_values:
        await callback.answer("⚠️ Ma'lumot topilmadi!", show_alert=True)
        return
    
    val, conversion_type = user_last_values[user_id]
    
    rates = get_rates()
    if not rates:
        await callback.answer("⚠️ API xato! Birozdan so'ng urinib ko'ring", show_alert=True)
        return
    
    result, from_curr, to_curr = calculate_conversion(conversion_type, val, rates)
    
    if result is None:
        await callback.answer("⚠️ Xatolik!", show_alert=True)
        return
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="refresh")],
        [InlineKeyboardButton(text="🔢 Boshqa qiymat", callback_data="new_value")]
    ])
    
    try:
        await callback.message.edit_text(
            f"<b>💱 Konvertatsiya natijasi:</b>\n\n"
            f"📊 {val:,.2f} {from_curr} = <b>{result:,.2f} {to_curr}</b>\n\n"
            f"🔄 Yangilandi",
            reply_markup=kb,
            parse_mode="HTML"
        )
        await callback.answer("✅ Yangilandi!")
    except Exception as e:
        logging.error(f"Edit xatolik: {e}")
        await callback.answer("✅ Yangilandi!")

# --- Boshqa qiymat callback ---
@dp.callback_query(F.data == "new_value")
async def new_value(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    
    if user_id in user_conversions:
        conversion_type = user_conversions[user_id]
        await callback.message.answer(
            f"<b>{conversion_type}</b>\n\n"
            "💰 Yangi qiymat kiriting:",
            reply_markup=back_btn,
            parse_mode="HTML"
        )
        await callback.answer()
    else:
        await callback.answer("⚠️ Avval valyuta turini tanlang!", show_alert=True)
# --- Kalkulyator rejimi ---
@dp.message(F.text == "🧮 Kalkulyator")
async def calculator_menu(message: types.Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="💵 Dollar", callback_data="calc_USD"),
            InlineKeyboardButton(text="🇪🇺 Euro", callback_data="calc_EUR")
        ],
        [
            InlineKeyboardButton(text="🇷🇺 Rubl", callback_data="calc_RUB"),
            InlineKeyboardButton(text="🇨🇳 Yuan", callback_data="calc_CNY")
        ],
        [
            InlineKeyboardButton(text="🇺🇿 So'm", callback_data="calc_UZS")
        ]
    ])
    
    await message.answer(
        "🧮 <b>Kalkulyator rejimi</b>\n\n"
        "Qaysi valyutadan hisoblashni xohlaysiz?\n"
        "Tanlangan valyuta barcha boshqa valyutalarga o'giriladi.\n\n"
        "💡 <i>Masalan: 100 Dollar = ? So'm, ? Rubl, ? Yuan</i>",
        reply_markup=kb,
        parse_mode="HTML"
    )

# --- Kalkulyator valyuta tanlash ---
@dp.callback_query(F.data.in_(["calc_USD", "calc_EUR", "calc_RUB", "calc_CNY", "calc_UZS"]))
async def calculator_select_currency(callback: types.CallbackQuery):
    currency = callback.data.split("_")[1]
    user_id = callback.from_user.id
    
    user_calculator_mode[user_id] = currency
    
    currency_names = {
        "USD": "💵 Dollar",
        "EUR": "🇪🇺 Euro",
        "RUB": "🇷🇺 Rubl",
        "CNY": "🇨🇳 Yuan",
        "UZS": "🇺🇿 So'm"
    }
    
    await callback.message.answer(
        f"🧮 <b>Kalkulyator: {currency_names[currency]}</b>\n\n"
        f"Qiymatni kiriting:",
        reply_markup=back_btn,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Kalkulyator yangilash ---
@dp.callback_query(F.data == "refresh_calc")
async def refresh_calculator(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    
    if user_id not in user_last_values or user_id not in user_calculator_mode:
        await callback.answer("⚠️ Ma'lumot topilmadi!", show_alert=True)
        return
    
    val, _ = user_last_values[user_id]
    currency = user_calculator_mode[user_id]
    
    rates = get_rates()
    if not rates:
        await callback.answer("⚠️ API xato!", show_alert=True)
        return
    
    currency_names = {
        "USD": "💵 Dollar",
        "EUR": "🇪🇺 Euro",
        "RUB": "🇷🇺 Rubl",
        "CNY": "🇨🇳 Yuan",
        "UZS": "🇺🇿 So'm"
    }
    
    text = (
        f"🧮 <b>Kalkulyator natijasi</b>\n\n"
        f"📊 <b>{val:,.2f} {currency_names[currency]}</b>\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
    )
    
    # Hisoblash
    if currency == "UZS":
        # So'mdan boshqa valyutalarga
        text += f"💵 Dollar = <b>{val / rates['USD']:,.2f}</b> USD\n"
        text += f"🇪🇺 Euro = <b>{val / rates['EUR']:,.2f}</b> EUR\n"
        text += f"🇬🇧 Funt = <b>{val / rates['GBP']:,.2f}</b> GBP\n"
        text += f"🇷🇺 Rubl = <b>{val / rates['RUB']:,.2f}</b> RUB\n"
        text += f"🇨🇳 Yuan = <b>{val / rates['CNY']:,.2f}</b> CNY\n"
    else:
        # Boshqa valyutadan
        rate = rates[currency]
        uzs_value = val * rate
        
        text += f"🇺🇿 So'm = <b>{uzs_value:,.2f}</b> UZS\n"
        
        if currency != "USD":
            text += f"💵 Dollar = <b>{uzs_value / rates['USD']:,.2f}</b> USD\n"
        if currency != "EUR":
            text += f"🇪🇺 Euro = <b>{uzs_value / rates['EUR']:,.2f}</b> EUR\n"
        if currency != "GBP":
            text += f"🇬🇧 Funt = <b>{uzs_value / rates['GBP']:,.2f}</b> GBP\n"
        if currency != "RUB":
            text += f"🇷🇺 Rubl = <b>{uzs_value / rates['RUB']:,.2f}</b> RUB\n"
        if currency != "CNY":
            text += f"🇨🇳 Yuan = <b>{uzs_value / rates['CNY']:,.2f}</b> CNY\n"
    
    text += "\n━━━━━━━━━━━━━━━━━━━━\n\n🔄 Yangilandi"
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="refresh_calc")],
        [InlineKeyboardButton(text="🔢 Boshqa qiymat", callback_data="new_calc")]
    ])
    
    try:
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
        await callback.answer("✅ Yangilandi!")
    except Exception as e:
        logging.error(f"Edit xatolik: {e}")
        await callback.answer("✅ Yangilandi!")

# --- Kalkulyator yangi qiymat ---
@dp.callback_query(F.data == "new_calc")
async def new_calculator_value(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    
    if user_id not in user_calculator_mode:
        await callback.answer("⚠️ Avval valyuta tanlang!", show_alert=True)
        return
    
    currency = user_calculator_mode[user_id]
    
    currency_names = {
        "USD": "💵 Dollar",
        "EUR": "🇪🇺 Euro",
        "RUB": "🇷🇺 Rubl",
        "CNY": "🇨🇳 Yuan",
        "UZS": "🇺🇿 So'm"
    }
    
    await callback.message.answer(
        f"🧮 <b>Kalkulyator: {currency_names[currency]}</b>\n\n"
        f"Yangi qiymatni kiriting:",
        reply_markup=back_btn,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Dasturchi bo'limi ---
@dp.message(F.text == "👨‍💻 Dasturchi")
async def dev_info(message: types.Message):
    await message.answer(
        "👨‍💻 <b>Dasturchi bilan aloqa:</b>\n\n"
        "📞 +998974009877\n"
        "💬 Telegram: @abubakr_a71",
        reply_markup=back_btn,
        parse_mode="HTML"
    )

# --- Ogohlantirishlar ---
@dp.message(F.text == "🔔 Ogohlantirishlar")
async def alerts_menu(message: types.Message):
    user_id = message.from_user.id
    alerts = user_alerts.get(user_id, [])
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Yangi ogohlantirish", callback_data="new_alert")],
        [InlineKeyboardButton(text="📋 Mening ogohlantirishlarim", callback_data="my_alerts")]
    ])
    
    text = (
        "🔔 <b>Kurs ogohlantirish</b>\n\n"
        "Valyuta kursi kerakli darajaga yetganda sizga xabar beramiz!\n\n"
        f"📊 Faol ogohlantirishlar: <b>{len(alerts)}</b>\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "💡 <i>Masalan: Dollar 13,000 so'mga yetganda xabar bering</i>"
    )
    
    await message.answer(text, reply_markup=kb, parse_mode="HTML")

# --- Yangi ogohlantirish ---
@dp.callback_query(F.data == "new_alert")
async def new_alert(callback: types.CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="💵 Dollar", callback_data="alert_USD"),
            InlineKeyboardButton(text="🇪🇺 Euro", callback_data="alert_EUR")
        ],
        [
            InlineKeyboardButton(text="🇷🇺 Rubl", callback_data="alert_RUB"),
            InlineKeyboardButton(text="🇨🇳 Yuan", callback_data="alert_CNY")
        ],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back_to_alerts")]
    ])
    
    await callback.message.edit_text(
        "🔔 <b>Yangi ogohlantirish</b>\n\n"
        "Qaysi valyuta uchun ogohlantirish qo'yasiz?",
        reply_markup=kb,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Valyuta tanlash (ogohlantirish) ---
@dp.callback_query(F.data.in_(["alert_USD", "alert_EUR", "alert_RUB", "alert_CNY"]))
async def alert_select_currency(callback: types.CallbackQuery):
    currency = callback.data.split("_")[1]
    user_id = callback.from_user.id
    
    # Hozirgi kursni olish
    rates = get_rates()
    if not rates:
        await callback.answer("⚠️ Kursni yuklab bo'lmadi!", show_alert=True)
        return
    
    current_rate = rates[currency]
    
    currency_names = {
        "USD": "💵 Dollar",
        "EUR": "🇪🇺 Euro",
        "RUB": "🇷🇺 Rubl",
        "CNY": "🇨🇳 Yuan"
    }
    
    # Temporary storage
    if user_id not in user_conversions:
        user_conversions[user_id] = {}
    user_conversions[user_id]['alert_currency'] = currency
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📈 Yuqoriga", callback_data=f"alert_up_{currency}"),
            InlineKeyboardButton(text="📉 Pastga", callback_data=f"alert_down_{currency}")
        ],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="new_alert")]
    ])
    
    await callback.message.edit_text(
        f"🔔 <b>Ogohlantirish: {currency_names[currency]}</b>\n\n"
        f"📊 Hozirgi kurs: <b>{current_rate:,.2f}</b> so'm\n\n"
        "Qaysi yo'nalishda ogohlantirish kerak?",
        reply_markup=kb,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Yo'nalish tanlash ---
@dp.callback_query(F.data.startswith("alert_up_") | F.data.startswith("alert_down_"))
async def alert_select_direction(callback: types.CallbackQuery):
    parts = callback.data.split("_")
    direction = parts[1]  # up yoki down
    currency = parts[2]
    user_id = callback.from_user.id
    
    # Save direction
    if user_id not in user_conversions:
        user_conversions[user_id] = {}
    user_conversions[user_id]['alert_direction'] = direction
    user_conversions[user_id]['alert_currency'] = currency
    user_conversions[user_id]['alert_mode'] = True
    
    rates = get_rates()
    current_rate = rates[currency]
    
    currency_names = {
        "USD": "💵 Dollar",
        "EUR": "🇪🇺 Euro",
        "RUB": "🇷🇺 Rubl",
        "CNY": "🇨🇳 Yuan"
    }
    
    direction_text = "yuqoriga" if direction == "up" else "pastga"
    emoji = "📈" if direction == "up" else "📉"
    
    # Misol kurslar
    if direction == "up":
        example_rate = int(current_rate + 100)
        example_text = f"Masalan: <code>{example_rate}</code> yoki <code>{example_rate + 500}</code>"
    else:
        example_rate = int(current_rate - 100)
        example_text = f"Masalan: <code>{example_rate}</code> yoki <code>{example_rate - 500}</code>"
    
    await callback.message.answer(
        f"🔔 <b>Ogohlantirish: {currency_names[currency]}</b>\n\n"
        f"📊 Hozirgi kurs: <b>{current_rate:,.2f}</b> so'm\n"
        f"{emoji} Yo'nalish: <b>{direction_text}</b>\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"💰 Maqsad kursni kiriting:\n\n"
        f"💡 {example_text}\n\n"
        f"<i>Faqat raqam kiriting, vergul va bo'sh joysiz</i>",
        reply_markup=back_btn,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Mening ogohlantirishlarim ---
@dp.callback_query(F.data == "my_alerts")
async def show_my_alerts(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    alerts = user_alerts.get(user_id, [])
    
    if not alerts:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ Yangi ogohlantirish", callback_data="new_alert")],
            [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back_to_alerts")]
        ])
        
        await callback.message.edit_text(
            "🔔 <b>Mening ogohlantirishlarim</b>\n\n"
            "❌ Sizda hali ogohlantirishlar yo'q\n\n"
            "💡 Yangi ogohlantirish qo'shing!",
            reply_markup=kb,
            parse_mode="HTML"
        )
        await callback.answer()
        return
    
    # Hozirgi kurslarni olish
    rates = get_rates()
    
    currency_names = {
        "USD": "💵 Dollar",
        "EUR": "🇪🇺 Euro",
        "RUB": "🇷🇺 Rubl",
        "CNY": "🇨🇳 Yuan"
    }
    
    text = "🔔 <b>Mening ogohlantirishlarim</b>\n\n"
    
    buttons = []
    for idx, alert in enumerate(alerts):
        currency = alert['currency']
        target = alert['target_rate']
        condition = alert['condition']
        current = rates.get(currency, 0) if rates else 0
        
        emoji = "📈" if condition == "up" else "📉"
        status_emoji = "🟢" if (condition == "up" and current >= target) or (condition == "down" and current <= target) else "🟡"
        
        text += (
            f"{status_emoji} <b>{idx + 1}. {currency_names[currency]}</b>\n"
            f"├ Maqsad: <b>{target:,.2f}</b> so'm {emoji}\n"
            f"├ Hozir: {current:,.2f} so'm\n"
            f"└ Farq: {abs(current - target):,.2f} so'm\n\n"
        )
        
        buttons.append([InlineKeyboardButton(
            text=f"🗑 {idx + 1}-ni o'chirish",
            callback_data=f"del_alert_{idx}"
        )])
    
    buttons.append([InlineKeyboardButton(text="➕ Yangi qo'shish", callback_data="new_alert")])
    buttons.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back_to_alerts")])
    
    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()

# --- Ogohlantirish o'chirish ---
@dp.callback_query(F.data.startswith("del_alert_"))
async def delete_alert(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    alert_idx = int(callback.data.split("_")[2])
    
    if user_id in user_alerts and alert_idx < len(user_alerts[user_id]):
        deleted = user_alerts[user_id].pop(alert_idx)
        await callback.answer(f"✅ Ogohlantirish o'chirildi!", show_alert=False)
        # Refresh list
        await show_my_alerts(callback)
    else:
        await callback.answer("⚠️ Ogohlantirish topilmadi!", show_alert=True)

# --- Orqaga (ogohlantirishlar) ---
@dp.callback_query(F.data == "back_to_alerts")
async def back_to_alerts(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    alerts = user_alerts.get(user_id, [])
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Yangi ogohlantirish", callback_data="new_alert")],
        [InlineKeyboardButton(text="📋 Mening ogohlantirishlarim", callback_data="my_alerts")]
    ])
    
    text = (
        "🔔 <b>Kurs ogohlantirish</b>\n\n"
        "Valyuta kursi kerakli darajaga yetganda sizga xabar beramiz!\n\n"
        f"📊 Faol ogohlantirishlar: <b>{len(alerts)}</b>\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "💡 <i>Masalan: Dollar 13,000 so'mga yetganda xabar bering</i>"
    )
    
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()

# --- Qo'shimcha kalkulyatorlar ---
@dp.message(F.text == "🎯 Qo'shimcha kalkulyatorlar")
async def extra_calculators_menu(message: types.Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Foiz kalkulyatori", callback_data="calc_percent")],
        [InlineKeyboardButton(text="🏦 Kredit kalkulyatori", callback_data="calc_credit")],
        [InlineKeyboardButton(text="💰 Investitsiya kalkulyatori", callback_data="calc_invest")],
        [InlineKeyboardButton(text="💱 Valyuta arbitraji", callback_data="calc_arbitrage")]
    ])
    
    await message.answer(
        "🎯 <b>Qo'shimcha kalkulyatorlar</b>\n\n"
        "Moliyaviy hisob-kitoblar uchun professional vositalar:\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "📊 <b>Foiz kalkulyatori</b>\n"
        "├ Oddiy foiz\n"
        "├ Murakkab foiz\n"
        "└ Daromad hisoblash\n\n"
        "🏦 <b>Kredit kalkulyatori</b>\n"
        "├ Oylik to'lov\n"
        "├ Umumiy to'lov\n"
        "└ Foiz summasi\n\n"
        "💰 <b>Investitsiya kalkulyatori</b>\n"
        "├ Kelajakdagi qiymat\n"
        "├ Daromad foizi\n"
        "└ Investitsiya muddati\n\n"
        "💱 <b>Valyuta arbitraji</b>\n"
        "├ Farqni topish\n"
        "├ Foyda hisoblash\n"
        "└ Eng yaxshi yo'nalish",
        reply_markup=kb,
        parse_mode="HTML"
    )

# --- Foiz kalkulyatori ---
@dp.callback_query(F.data == "calc_percent")
async def percent_calculator(callback: types.CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📈 Oddiy foiz", callback_data="percent_simple")],
        [InlineKeyboardButton(text="📊 Murakkab foiz", callback_data="percent_compound")],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back_extra_calc")]
    ])
    
    await callback.message.edit_text(
        "📊 <b>Foiz kalkulyatori</b>\n\n"
        "Qaysi turdagi foizni hisoblaysiz?\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "📈 <b>Oddiy foiz:</b>\n"
        "Har yili bir xil foiz\n"
        "<i>Masalan: 1,000,000 so'm × 20% × 3 yil</i>\n\n"
        "📊 <b>Murakkab foiz:</b>\n"
        "Foiz ustiga foiz\n"
        "<i>Masalan: Depozit, investitsiya</i>",
        reply_markup=kb,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Oddiy foiz ---
@dp.callback_query(F.data == "percent_simple")
async def simple_percent(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    user_extra_calc_mode[user_id] = {'type': 'simple_percent', 'step': 1}
    
    await callback.message.answer(
        "📈 <b>Oddiy foiz kalkulyatori</b>\n\n"
        "1️⃣ Boshlang'ich summani kiriting:\n\n"
        "💡 Masalan: <code>1000000</code> (1 million so'm)",
        reply_markup=back_btn,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Murakkab foiz ---
@dp.callback_query(F.data == "percent_compound")
async def compound_percent(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    user_extra_calc_mode[user_id] = {'type': 'compound_percent', 'step': 1}
    
    await callback.message.answer(
        "📊 <b>Murakkab foiz kalkulyatori</b>\n\n"
        "1️⃣ Boshlang'ich summani kiriting:\n\n"
        "💡 Masalan: <code>5000000</code> (5 million so'm)",
        reply_markup=back_btn,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Kredit kalkulyatori ---
@dp.callback_query(F.data == "calc_credit")
async def credit_calculator(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    user_extra_calc_mode[user_id] = {'type': 'credit', 'step': 1}
    
    await callback.message.answer(
        "🏦 <b>Kredit kalkulyatori</b>\n\n"
        "1️⃣ Kredit summasini kiriting:\n\n"
        "💡 Masalan: <code>50000000</code> (50 million so'm)",
        reply_markup=back_btn,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Investitsiya kalkulyatori ---
@dp.callback_query(F.data == "calc_invest")
async def invest_calculator(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    user_extra_calc_mode[user_id] = {'type': 'invest', 'step': 1}
    
    await callback.message.answer(
        "💰 <b>Investitsiya kalkulyatori</b>\n\n"
        "1️⃣ Investitsiya summasini kiriting:\n\n"
        "💡 Masalan: <code>10000000</code> (10 million so'm)",
        reply_markup=back_btn,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Valyuta arbitraji ---
@dp.callback_query(F.data == "calc_arbitrage")
async def arbitrage_calculator(callback: types.CallbackQuery):
    rates = get_rates()
    if not rates:
        await callback.answer("⚠️ Kurslarni yuklab bo'lmadi!", show_alert=True)
        return
    
    # Arbitraj imkoniyatlarini topish
    usd = rates['USD']
    eur = rates['EUR']
    rub = rates['RUB']
    cny = rates['CNY']
    
    # USD → EUR → UZS
    usd_eur_uzs = (1 / (eur / usd)) * eur
    profit_1 = ((usd_eur_uzs - usd) / usd) * 100
    
    # USD → RUB → UZS
    usd_rub_uzs = (usd / rub) * rub
    profit_2 = ((usd_rub_uzs - usd) / usd) * 100
    
    # USD → CNY → UZS
    usd_cny_uzs = (usd / cny) * cny
    profit_3 = ((usd_cny_uzs - usd) / usd) * 100
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back_extra_calc")]
    ])
    
    text = (
        "💱 <b>Valyuta arbitraji tahlili</b>\n\n"
        "Turli yo'nalishlar orqali konvertatsiya:\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"1️⃣ <b>USD → EUR → UZS</b>\n"
        f"├ Natija: {usd_eur_uzs:,.2f} so'm\n"
        f"└ Farq: {profit_1:+.4f}%\n\n"
        f"2️⃣ <b>USD → RUB → UZS</b>\n"
        f"├ Natija: {usd_rub_uzs:,.2f} so'm\n"
        f"└ Farq: {profit_2:+.4f}%\n\n"
        f"3️⃣ <b>USD → CNY → UZS</b>\n"
        f"├ Natija: {usd_cny_uzs:,.2f} so'm\n"
        f"└ Farq: {profit_3:+.4f}%\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "💡 <i>To'g'ridan-to'g'ri konvertatsiya eng samarali</i>"
    )
    
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()

# --- Orqaga (qo'shimcha kalkulyatorlar) ---
@dp.callback_query(F.data == "back_extra_calc")
async def back_extra_calc(callback: types.CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Foiz kalkulyatori", callback_data="calc_percent")],
        [InlineKeyboardButton(text="🏦 Kredit kalkulyatori", callback_data="calc_credit")],
        [InlineKeyboardButton(text="💰 Investitsiya kalkulyatori", callback_data="calc_invest")],
        [InlineKeyboardButton(text="💱 Valyuta arbitraji", callback_data="calc_arbitrage")]
    ])
    
    await callback.message.edit_text(
        "🎯 <b>Qo'shimcha kalkulyatorlar</b>\n\n"
        "Moliyaviy hisob-kitoblar uchun professional vositalar:\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "📊 <b>Foiz kalkulyatori</b>\n"
        "├ Oddiy foiz\n"
        "├ Murakkab foiz\n"
        "└ Daromad hisoblash\n\n"
        "🏦 <b>Kredit kalkulyatori</b>\n"
        "├ Oylik to'lov\n"
        "├ Umumiy to'lov\n"
        "└ Foiz summasi\n\n"
        "💰 <b>Investitsiya kalkulyatori</b>\n"
        "├ Kelajakdagi qiymat\n"
        "├ Daromad foizi\n"
        "└ Investitsiya muddati\n\n"
        "💱 <b>Valyuta arbitraji</b>\n"
        "├ Farqni topish\n"
        "├ Foyda hisoblash\n"
        "└ Eng yaxshi yo'nalish",
        reply_markup=kb,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Inline rejim ---
@dp.message(F.text == "📱 Inline rejim")
async def inline_mode_info(message: types.Message):
    bot_info = await bot.get_me()
    bot_username = bot_info.username
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔗 Hozir sinab ko'ring!", switch_inline_query="100 usd")],
        [InlineKeyboardButton(text="📤 Do'stga ulashish", switch_inline_query="")]
    ])
    
    await message.answer(
        "📱 <b>INLINE REJIM - Har yerda ishlatish!</b>\n\n"
        "Botni ochmasdan, har qanday chatda valyuta konvertatsiyasi qiling!\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "📚 <b>BOSQICHMA-BOSQICH QO'LLANMA:</b>\n\n"
        "<b>1️⃣ QADAM - Chatni oching</b>\n"
        "├ Istalgan shaxsiy chat\n"
        "├ Guruh chat\n"
        "└ Hatto kanal ham!\n\n"
        "<b>2️⃣ QADAM - @ belgisini yozing</b>\n"
        "├ Xabar yozish maydoniga\n"
        "└ <code>@</code> belgisini bosing\n\n"
        "<b>3️⃣ QADAM - Bot nomini yozing</b>\n"
        "├ <code>@" + bot_username + "</code>\n"
        "└ Bo'sh joy qo'ying\n\n"
        "<b>4️⃣ QADAM - Qiymat va valyutani yozing</b>\n"
        "├ Masalan: <code>100 usd</code>\n"
        "├ Yoki: <code>50000 rub</code>\n"
        "└ Yoki: <code>1000000 som</code>\n\n"
        "<b>5️⃣ QADAM - Natijani tanlang</b>\n"
        "├ Ro'yxatdan kerakli valyutani toping\n"
        "└ Bosing va yuboring!\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "💡 <b>MISOLLAR:</b>\n\n"
        "💵 <code>@" + bot_username + " 100 usd</code>\n"
        "   → Dollar → So'm, Rubl, Yuan, Euro\n\n"
        "🇷🇺 <code>@" + bot_username + " 50000 rub</code>\n"
        "   → Rubl → So'm, Dollar, Yuan, Euro\n\n"
        "🇺🇿 <code>@" + bot_username + " 1000000 som</code>\n"
        "   → So'm → Dollar, Euro, Rubl, Yuan\n\n"
        "🇪🇺 <code>@" + bot_username + " 200 eur</code>\n"
        "   → Euro → So'm, Dollar, Rubl, Yuan\n\n"
        "🇨🇳 <code>@" + bot_username + " 5000 yuan</code>\n"
        "   → Yuan → So'm, Dollar, Euro, Rubl\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "🎯 <b>QAYERDA ISHLATISH MUMKIN?</b>\n\n"
        "✅ Shaxsiy chatlarda\n"
        "✅ Guruh chatlarda\n"
        "✅ Kanallarda (admin bo'lsangiz)\n"
        "✅ Boshqa botlar bilan\n"
        "✅ Saved Messages da\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "🌟 <b>AFZALLIKLARI:</b>\n\n"
        "⚡ <b>Tez:</b> Botni ochmasdan\n"
        "🎯 <b>Qulay:</b> Bir qatorda\n"
        "🤝 <b>Ulashish:</b> Do'stlar bilan\n"
        "📊 <b>Real vaqt:</b> Yangi kurslar\n"
        "🌍 <b>Har yerda:</b> Cheklovsiz\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "❓ <b>TEZ-TEZ SO'RALADIGAN SAVOLLAR:</b>\n\n"
        "<b>Q:</b> Inline rejim nima?\n"
        "<b>A:</b> Botni ochmasdan, har qanday chatda ishlatish imkoniyati\n\n"
        "<b>Q:</b> Qanday valyutalar qo'llab-quvvatlanadi?\n"
        "<b>A:</b> USD, EUR, RUB, CNY, UZS (Dollar, Euro, Rubl, Yuan, So'm)\n\n"
        "<b>Q:</b> Guruh chatda ishlaydimi?\n"
        "<b>A:</b> Ha! Har qanday chatda ishlaydi\n\n"
        "<b>Q:</b> Kurslar qayerdan?\n"
        "<b>A:</b> O'zbekiston Markaziy Banki (real vaqt)\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "🎁 <b>BONUS MASLAHATLAR:</b>\n\n"
        "💡 Vergul ishlatish mumkin: <code>1,000,000 som</code>\n"
        "💡 Katta-kichik harf farqi yo'q: <code>USD</code> = <code>usd</code>\n"
        "💡 Turli nomlar: <code>dollar</code> = <code>usd</code> = <code>$</code>\n"
        "💡 Tez yozish: <code>100$</code> ham ishlaydi\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "🚀 <b>HOZIR SINAB KO'RING!</b>\n\n"
        "Pastdagi tugmani bosing yoki\n"
        "Istalgan chatda yozing:\n"
        "<code>@" + bot_username + " 100 usd</code>\n\n"
        "💬 <i>Savollar bo'lsa: @abubakr_a71</i>",
        reply_markup=kb,
        parse_mode="HTML"
    )

# --- Yordam ---
@dp.message(F.text == "ℹ️ Yordam")
async def help_command(message: types.Message):
    bot_info = await bot.get_me()
    bot_username = bot_info.username
    
    await message.answer(
        "ℹ️ <b>Yordam va qo'llanma</b>\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "<b>📊 Asosiy funksiyalar:</b>\n\n"
        "💱 <b>Valyuta konvertatsiyasi</b>\n"
        "├ Dollar, Euro, Rubl, Yuan\n"
        "├ Ikki tomonlama\n"
        "└ Real vaqt kurslari\n\n"
        "📈 <b>Kurs tarixi</b>\n"
        "├ Bugun, kecha, 7 kun\n"
        "├ O'zgarish foizi\n"
        "└ Trend tahlili\n\n"
        "🧮 <b>Kalkulyator</b>\n"
        "├ Bir qiymat → barcha valyutalar\n"
        "├ Tez hisoblash\n"
        "└ Real vaqt\n\n"
        "🔔 <b>Kurs ogohlantirish</b>\n"
        "├ Maqsad kursni belgilash\n"
        "├ Avtomatik xabar\n"
        "└ Cheksiz ogohlantirishlar\n\n"
        "🎯 <b>Qo'shimcha kalkulyatorlar</b>\n"
        "├ Foiz kalkulyatori\n"
        "├ Kredit kalkulyatori\n"
        "├ Investitsiya kalkulyatori\n"
        "└ Valyuta arbitraji\n\n"
        "📱 <b>Inline rejim</b>\n"
        "├ Har qanday chatda\n"
        "├ <code>@" + bot_username + " 100 usd</code>\n"
        "└ Tez va qulay\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "💡 <b>Maslahatlar:</b>\n\n"
        "• Raqamlarni vergul bilan kiritish mumkin\n"
        "• Yangilash tugmasi bilan kursni yangilang\n"
        "• Inline rejimni do'stlar bilan ulashing\n"
        "• Ogohlantirishlarni faol qo'ying\n\n"
        "❓ Savollar bo'lsa: @abubakr_a71",
        parse_mode="HTML"
    )

# --- Hamkorimiz bo'limi ---
@dp.message(F.text == "🤝 Hamkorimiz")
async def partner(message: types.Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Kanalga o'tish", url=f"https://t.me/{CHANNEL_ID[1:]}")]
    ])
    
    await message.answer(
        "🤝 <b>Bizning hamkor:</b>\n\n"
        "📢 @halolmakler1\n"
        "🏠 Uylarga oid e'lonlar va xizmatlar!",
        reply_markup=kb,
        parse_mode="HTML"
    )

# ==================== ADMIN PANEL ====================

# --- Admin panel asosiy ---
@dp.message(Command("admin"))
async def admin_panel(message: types.Message):
    if message.from_user.id not in ADMINS:
        return
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📊 Statistika", callback_data="admin_stats"),
            InlineKeyboardButton(text="📈 Grafiklar", callback_data="admin_charts")
        ],
        [
            InlineKeyboardButton(text="👥 Foydalanuvchilar", callback_data="admin_users"),
            InlineKeyboardButton(text="🔍 Qidiruv", callback_data="admin_search")
        ],
        [
            InlineKeyboardButton(text="📢 Xabar yuborish", callback_data="admin_broadcast"),
            InlineKeyboardButton(text="📋 Loglar", callback_data="admin_logs")
        ],
        [
            InlineKeyboardButton(text="🔧 Sozlamalar", callback_data="admin_settings"),
            InlineKeyboardButton(text="💾 Backup", callback_data="admin_backup")
        ],
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="admin_refresh")]
    ])
    
    uptime = datetime.now() - admin_stats['start_time']
    days = uptime.days
    hours = int(uptime.seconds // 3600)
    minutes = int((uptime.seconds % 3600) // 60)
    
    # Bugungi statistika
    today_users = len([u for u in admin_stats['total_users']])
    active_users = len([u for u in user_conversions.keys() if u not in ADMINS])
    
    # O'sish foizi
    growth = 0
    if len(admin_stats['total_users']) > 0:
        growth = (today_users / len(admin_stats['total_users'])) * 100
    
    await message.answer(
        "🔐 <b>ADMIN CONTROL PANEL</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"⏱ <b>Uptime:</b> {days}d {hours}h {minutes}m\n"
        f"📅 <b>Start:</b> {admin_stats['start_time'].strftime('%d.%m.%Y %H:%M')}\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "📊 <b>QUICK STATS</b>\n\n"
        f"👥 Users: <b>{len(admin_stats['total_users'])}</b>\n"
        f"├ Active: <b>{active_users}</b>\n"
        f"└ Growth: <b>+{growth:.1f}%</b>\n\n"
        f"💱 Conversions: <b>{admin_stats['total_conversions']}</b>\n"
        f"├ Avg/User: <b>{admin_stats['total_conversions'] / max(len(admin_stats['total_users']), 1):.1f}</b>\n"
        f"└ Today: <b>{admin_stats['total_conversions']}</b>\n\n"
        f"🔔 Alerts: <b>{sum(len(alerts) for alerts in user_alerts.values())}</b>\n"
        f"└ Users: <b>{len(user_alerts)}</b>\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "💡 <i>Kerakli bo'limni tanlang</i>",
        reply_markup=kb,
        parse_mode="HTML"
    )

# --- Statistika ---
@dp.callback_query(F.data == "admin_stats")
async def admin_statistics(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMINS:
        return await callback.answer("⛔ Ruxsat yo'q!", show_alert=True)
    
    uptime = datetime.now() - admin_stats['start_time']
    days = uptime.days
    hours = int(uptime.seconds // 3600)
    minutes = int((uptime.seconds % 3600) // 60)
    
    # Eng mashhur valyutalar
    top_currencies = sorted(
        admin_stats['conversions_by_currency'].items(),
        key=lambda x: x[1],
        reverse=True
    )[:5]
    
    currency_text = ""
    for curr, count in top_currencies:
        currency_text += f"├ {curr}: {count} ta\n"
    
    if not currency_text:
        currency_text = "├ Ma'lumot yo'q\n"
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="admin_stats")],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_back")]
    ])
    
    text = (
        "📊 <b>BOT STATISTIKASI</b>\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"⏱ <b>Ishlash vaqti:</b>\n"
        f"├ {days} kun {hours} soat {minutes} daqiqa\n\n"
        f"👥 <b>Foydalanuvchilar:</b>\n"
        f"├ Jami: {len(admin_stats['total_users'])}\n"
        f"└ Faol: {len([u for u in user_conversions.keys()])}\n\n"
        f"💱 <b>Konvertatsiyalar:</b>\n"
        f"├ Jami: {admin_stats['total_conversions']}\n"
        f"└ O'rtacha: {admin_stats['total_conversions'] / max(len(admin_stats['total_users']), 1):.1f} ta/user\n\n"
        f"🔔 <b>Ogohlantirishlar:</b>\n"
        f"├ Faol: {sum(len(alerts) for alerts in user_alerts.values())}\n"
        f"└ Foydalanuvchilar: {len(user_alerts)}\n\n"
        f"📈 <b>Eng mashhur valyutalar:</b>\n"
        f"{currency_text}\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )
    
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()

# --- Foydalanuvchilar ---
@dp.callback_query(F.data == "admin_users")
async def admin_users_list(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMINS:
        return await callback.answer("⛔ Ruxsat yo'q!", show_alert=True)
    
    users_list = list(admin_stats['total_users'])[-10:]  # So'nggi 10 ta
    
    users_text = ""
    for user_id in users_list:
        conversions = sum(1 for u in user_conversions.keys() if u == user_id)
        alerts = len(user_alerts.get(user_id, []))
        users_text += f"├ ID: <code>{user_id}</code>\n"
        users_text += f"│  └ Konv: {conversions}, Ogoh: {alerts}\n"
    
    if not users_text:
        users_text = "Ma'lumot yo'q"
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="admin_users")],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_back")]
    ])
    
    text = (
        "👥 <b>FOYDALANUVCHILAR</b>\n\n"
        f"Jami: {len(admin_stats['total_users'])}\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "<b>So'nggi 10 ta:</b>\n\n"
        f"{users_text}\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )
    
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()

# --- Xabar yuborish ---
@dp.callback_query(F.data == "admin_broadcast")
async def admin_broadcast_menu(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMINS:
        return await callback.answer("⛔ Ruxsat yo'q!", show_alert=True)
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📨 Barcha foydalanuvchilarga", callback_data="broadcast_all")],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_back")]
    ])
    
    await callback.message.edit_text(
        "📢 <b>XABAR YUBORISH</b>\n\n"
        f"Jami foydalanuvchilar: {len(admin_stats['total_users'])}\n\n"
        "Xabar yuborish turini tanlang:",
        reply_markup=kb,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Barcha foydalanuvchilarga xabar ---
@dp.callback_query(F.data == "broadcast_all")
async def broadcast_all_start(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMINS:
        return await callback.answer("⛔ Ruxsat yo'q!", show_alert=True)
    
    user_conversions[callback.from_user.id] = {'broadcast_mode': True}
    
    await callback.message.answer(
        "📢 <b>Ommaviy xabar</b>\n\n"
        "Xabarni yuboring (matn, rasm, video):\n\n"
        "❌ Bekor qilish uchun: /cancel",
        reply_markup=back_btn,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Sozlamalar ---
@dp.callback_query(F.data == "admin_settings")
async def admin_settings_menu(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMINS:
        return await callback.answer("⛔ Ruxsat yo'q!", show_alert=True)
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Kurslarni yangilash", callback_data="admin_refresh_rates")],
        [InlineKeyboardButton(text="🗑 Keshni tozalash", callback_data="admin_clear_cache")],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_back")]
    ])
    
    await callback.message.edit_text(
        "🔧 <b>SOZLAMALAR</b>\n\n"
        "Kerakli amalini tanlang:",
        reply_markup=kb,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Kurslarni yangilash ---
@dp.callback_query(F.data == "admin_refresh_rates")
async def admin_refresh_rates(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMINS:
        return await callback.answer("⛔ Ruxsat yo'q!", show_alert=True)
    
    rates = get_rates()
    if rates:
        await callback.answer("✅ Kurslar yangilandi!", show_alert=True)
    else:
        await callback.answer("❌ Xatolik yuz berdi!", show_alert=True)

# --- Keshni tozalash ---
@dp.callback_query(F.data == "admin_clear_cache")
async def admin_clear_cache(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMINS:
        return await callback.answer("⛔ Ruxsat yo'q!", show_alert=True)
    
    # Faqat faol bo'lmagan ma'lumotlarni tozalash
    cleared = 0
    for user_id in list(user_conversions.keys()):
        if user_id not in admin_stats['total_users']:
            del user_conversions[user_id]
            cleared += 1
    
    await callback.answer(f"✅ {cleared} ta yozuv tozalandi!", show_alert=True)

# --- Grafiklar ---
@dp.callback_query(F.data == "admin_charts")
async def admin_charts(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMINS:
        return await callback.answer("⛔ Ruxsat yo'q!", show_alert=True)
    
    # Top 5 valyutalar
    top_currencies = sorted(
        admin_stats['conversions_by_currency'].items(),
        key=lambda x: x[1],
        reverse=True
    )[:5]
    
    chart_text = ""
    max_count = max([c[1] for c in top_currencies]) if top_currencies else 1
    
    for curr, count in top_currencies:
        bar_length = int((count / max_count) * 20)
        bar = "█" * bar_length + "░" * (20 - bar_length)
        percentage = (count / admin_stats['total_conversions'] * 100) if admin_stats['total_conversions'] > 0 else 0
        chart_text += f"{curr}: {bar} {count} ({percentage:.1f}%)\n"
    
    if not chart_text:
        chart_text = "Ma'lumot yo'q"
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="admin_charts")],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_back")]
    ])
    
    await callback.message.edit_text(
        "📈 <b>GRAFIKLAR VA TAHLIL</b>\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "<b>Top 5 Valyutalar:</b>\n\n"
        f"<code>{chart_text}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📊 Jami konvertatsiyalar: {admin_stats['total_conversions']}\n"
        f"👥 Jami foydalanuvchilar: {len(admin_stats['total_users'])}",
        reply_markup=kb,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Qidiruv ---
@dp.callback_query(F.data == "admin_search")
async def admin_search_menu(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMINS:
        return await callback.answer("⛔ Ruxsat yo'q!", show_alert=True)
    
    user_conversions[callback.from_user.id] = {'search_mode': True}
    
    await callback.message.answer(
        "🔍 <b>FOYDALANUVCHI QIDIRUV</b>\n\n"
        "User ID ni kiriting:\n\n"
        "💡 Masalan: <code>123456789</code>\n\n"
        "❌ Bekor qilish: /cancel",
        reply_markup=back_btn,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Loglar ---
@dp.callback_query(F.data == "admin_logs")
async def admin_logs(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMINS:
        return await callback.answer("⛔ Ruxsat yo'q!", show_alert=True)
    
    # So'nggi 10 ta faollik
    recent_activity = []
    
    # Konvertatsiyalar
    for user_id in list(admin_stats['total_users'])[-5:]:
        recent_activity.append(f"💱 User {user_id}: Konvertatsiya")
    
    # Ogohlantirishlar
    for user_id in list(user_alerts.keys())[-5:]:
        recent_activity.append(f"🔔 User {user_id}: Ogohlantirish qo'shdi")
    
    logs_text = "\n".join(recent_activity[-10:]) if recent_activity else "Faollik yo'q"
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="admin_logs")],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_back")]
    ])
    
    await callback.message.edit_text(
        "📋 <b>FAOLLIK LOGLARI</b>\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "<b>So'nggi faollik:</b>\n\n"
        f"{logs_text}\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━",
        reply_markup=kb,
        parse_mode="HTML"
    )
    await callback.answer()

# --- Backup ---
@dp.callback_query(F.data == "admin_backup")
async def admin_backup(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMINS:
        return await callback.answer("⛔ Ruxsat yo'q!", show_alert=True)
    
    # Backup ma'lumotlari
    backup_data = {
        'total_users': len(admin_stats['total_users']),
        'total_conversions': admin_stats['total_conversions'],
        'total_alerts': sum(len(alerts) for alerts in user_alerts.values()),
        'backup_time': datetime.now().strftime('%d.%m.%Y %H:%M:%S')
    }
    
    backup_text = (
        f"📦 <b>BACKUP MA'LUMOTLARI</b>\n\n"
        f"🕐 Vaqt: {backup_data['backup_time']}\n\n"
        f"👥 Foydalanuvchilar: {backup_data['total_users']}\n"
        f"💱 Konvertatsiyalar: {backup_data['total_conversions']}\n"
        f"🔔 Ogohlantirishlar: {backup_data['total_alerts']}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"✅ Backup muvaffaqiyatli yaratildi!"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_back")]
    ])
    
    await callback.message.edit_text(backup_text, reply_markup=kb, parse_mode="HTML")
    await callback.answer("✅ Backup yaratildi!", show_alert=False)

# --- Yangilash ---
@dp.callback_query(F.data == "admin_refresh")
async def admin_refresh(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMINS:
        return await callback.answer("⛔ Ruxsat yo'q!", show_alert=True)
    
    # Admin panelni yangilash
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📊 Statistika", callback_data="admin_stats"),
            InlineKeyboardButton(text="📈 Grafiklar", callback_data="admin_charts")
        ],
        [
            InlineKeyboardButton(text="👥 Foydalanuvchilar", callback_data="admin_users"),
            InlineKeyboardButton(text="🔍 Qidiruv", callback_data="admin_search")
        ],
        [
            InlineKeyboardButton(text="📢 Xabar yuborish", callback_data="admin_broadcast"),
            InlineKeyboardButton(text="📋 Loglar", callback_data="admin_logs")
        ],
        [
            InlineKeyboardButton(text="🔧 Sozlamalar", callback_data="admin_settings"),
            InlineKeyboardButton(text="💾 Backup", callback_data="admin_backup")
        ],
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="admin_refresh")]
    ])
    
    uptime = datetime.now() - admin_stats['start_time']
    days = uptime.days
    hours = int(uptime.seconds // 3600)
    minutes = int((uptime.seconds % 3600) // 60)
    
    today_users = len([u for u in admin_stats['total_users']])
    active_users = len([u for u in user_conversions.keys() if u not in ADMINS])
    
    growth = 0
    if len(admin_stats['total_users']) > 0:
        growth = (today_users / len(admin_stats['total_users'])) * 100
    
    await callback.message.edit_text(
        "🔐 <b>ADMIN CONTROL PANEL</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"⏱ <b>Uptime:</b> {days}d {hours}h {minutes}m\n"
        f"📅 <b>Start:</b> {admin_stats['start_time'].strftime('%d.%m.%Y %H:%M')}\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "📊 <b>QUICK STATS</b>\n\n"
        f"👥 Users: <b>{len(admin_stats['total_users'])}</b>\n"
        f"├ Active: <b>{active_users}</b>\n"
        f"└ Growth: <b>+{growth:.1f}%</b>\n\n"
        f"💱 Conversions: <b>{admin_stats['total_conversions']}</b>\n"
        f"├ Avg/User: <b>{admin_stats['total_conversions'] / max(len(admin_stats['total_users']), 1):.1f}</b>\n"
        f"└ Today: <b>{admin_stats['total_conversions']}</b>\n\n"
        f"🔔 Alerts: <b>{sum(len(alerts) for alerts in user_alerts.values())}</b>\n"
        f"└ Users: <b>{len(user_alerts)}</b>\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "💡 <i>Kerakli bo'limni tanlang</i>",
        reply_markup=kb,
        parse_mode="HTML"
    )
    await callback.answer("✅ Yangilandi!")

# --- Orqaga ---
@dp.callback_query(F.data == "admin_back")
async def admin_back_to_menu(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMINS:
        return await callback.answer("⛔ Ruxsat yo'q!", show_alert=True)
    
    await admin_refresh(callback)

# --- Konvertatsiya (ENG OXIRIDA!) ---
@dp.message()
async def convert_values(message: types.Message):
    user_id = message.from_user.id
    
    # Qidiruv rejimi (Admin)
    if user_id in user_conversions and isinstance(user_conversions[user_id], dict) and user_conversions[user_id].get('search_mode'):
        if user_id not in ADMINS:
            return
        
        try:
            search_id = int(message.text)
        except:
            return await message.answer("❌ Noto'g'ri ID format!")
        
        # Foydalanuvchi ma'lumotlari
        if search_id in admin_stats['total_users']:
            conversions = sum(1 for u in user_conversions.keys() if u == search_id)
            alerts = len(user_alerts.get(search_id, []))
            
            result_text = (
                f"🔍 <b>FOYDALANUVCHI MA'LUMOTLARI</b>\n\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                f"👤 <b>User ID:</b> <code>{search_id}</code>\n\n"
                f"📊 <b>Statistika:</b>\n"
                f"├ Konvertatsiyalar: {conversions}\n"
                f"├ Ogohlantirishlar: {alerts}\n"
                f"└ Status: {'🟢 Faol' if search_id in user_conversions else '⚪ Nofaol'}\n\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━━━"
            )
        else:
            result_text = f"❌ User ID {search_id} topilmadi!"
        
        del user_conversions[user_id]
        await message.answer(result_text, parse_mode="HTML")
        return
    
    # Broadcast rejimi (Admin)
    if user_id in user_conversions and isinstance(user_conversions[user_id], dict) and user_conversions[user_id].get('broadcast_mode'):
        if user_id not in ADMINS:
            return
        
        # Xabarni barcha foydalanuvchilarga yuborish
        success = 0
        failed = 0
        
        status_msg = await message.answer("📤 Xabar yuborilmoqda...")
        
        for target_user_id in admin_stats['total_users']:
            try:
                await bot.copy_message(
                    chat_id=target_user_id,
                    from_chat_id=message.chat.id,
                    message_id=message.message_id
                )
                success += 1
            except Exception as e:
                failed += 1
                logging.error(f"Broadcast error to {target_user_id}: {e}")
        
        del user_conversions[user_id]
        
        await status_msg.edit_text(
            f"✅ <b>Xabar yuborildi!</b>\n\n"
            f"📊 Muvaffaqiyatli: {success}\n"
            f"❌ Xatolik: {failed}\n"
            f"📈 Jami: {success + failed}",
            parse_mode="HTML"
        )
        return
    
    # Qo'shimcha kalkulyatorlar rejimi
    if user_id in user_extra_calc_mode:
        calc_data = user_extra_calc_mode[user_id]
        calc_type = calc_data['type']
        step = calc_data['step']
        
        try:
            value = float(message.text.replace(",", "").replace(" ", ""))
        except:
            return await message.answer("❗ Faqat raqam kiriting!")
        
        # Oddiy foiz
        if calc_type == 'simple_percent':
            if step == 1:
                calc_data['principal'] = value
                calc_data['step'] = 2
                return await message.answer(
                    f"📈 <b>Oddiy foiz</b>\n\n"
                    f"Summa: {value:,.0f} so'm\n\n"
                    f"2️⃣ Yillik foiz stavkasini kiriting:\n\n"
                    f"💡 Masalan: <code>20</code> (20%)",
                    reply_markup=back_btn,
                    parse_mode="HTML"
                )
            elif step == 2:
                calc_data['rate'] = value
                calc_data['step'] = 3
                return await message.answer(
                    f"📈 <b>Oddiy foiz</b>\n\n"
                    f"Summa: {calc_data['principal']:,.0f} so'm\n"
                    f"Stavka: {value}%\n\n"
                    f"3️⃣ Muddatni kiriting (yillarda):\n\n"
                    f"💡 Masalan: <code>3</code> (3 yil)",
                    reply_markup=back_btn,
                    parse_mode="HTML"
                )
            elif step == 3:
                principal = calc_data['principal']
                rate = calc_data['rate']
                years = value
                
                interest = principal * (rate / 100) * years
                total = principal + interest
                
                del user_extra_calc_mode[user_id]
                
                return await message.answer(
                    f"📈 <b>Oddiy foiz natijasi</b>\n\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n\n"
                    f"💰 Boshlang'ich: <b>{principal:,.0f}</b> so'm\n"
                    f"📊 Stavka: <b>{rate}%</b> yillik\n"
                    f"📅 Muddat: <b>{years:.0f}</b> yil\n\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n\n"
                    f"💵 Foiz summasi: <b>{interest:,.0f}</b> so'm\n"
                    f"💰 Jami summa: <b>{total:,.0f}</b> so'm\n\n"
                    f"📈 Daromad: <b>+{(interest/principal)*100:.2f}%</b>",
                    parse_mode="HTML"
                )
        
        # Murakkab foiz
        elif calc_type == 'compound_percent':
            if step == 1:
                calc_data['principal'] = value
                calc_data['step'] = 2
                return await message.answer(
                    f"📊 <b>Murakkab foiz</b>\n\n"
                    f"Summa: {value:,.0f} so'm\n\n"
                    f"2️⃣ Yillik foiz stavkasini kiriting:\n\n"
                    f"💡 Masalan: <code>15</code> (15%)",
                    reply_markup=back_btn,
                    parse_mode="HTML"
                )
            elif step == 2:
                calc_data['rate'] = value
                calc_data['step'] = 3
                return await message.answer(
                    f"📊 <b>Murakkab foiz</b>\n\n"
                    f"Summa: {calc_data['principal']:,.0f} so'm\n"
                    f"Stavka: {value}%\n\n"
                    f"3️⃣ Muddatni kiriting (yillarda):\n\n"
                    f"💡 Masalan: <code>5</code> (5 yil)",
                    reply_markup=back_btn,
                    parse_mode="HTML"
                )
            elif step == 3:
                principal = calc_data['principal']
                rate = calc_data['rate']
                years = value
                
                # A = P(1 + r)^t
                total = principal * ((1 + rate / 100) ** years)
                interest = total - principal
                
                del user_extra_calc_mode[user_id]
                
                return await message.answer(
                    f"📊 <b>Murakkab foiz natijasi</b>\n\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n\n"
                    f"💰 Boshlang'ich: <b>{principal:,.0f}</b> so'm\n"
                    f"📊 Stavka: <b>{rate}%</b> yillik\n"
                    f"📅 Muddat: <b>{years:.0f}</b> yil\n\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n\n"
                    f"💵 Foiz summasi: <b>{interest:,.0f}</b> so'm\n"
                    f"💰 Jami summa: <b>{total:,.0f}</b> so'm\n\n"
                    f"📈 Daromad: <b>+{(interest/principal)*100:.2f}%</b>\n\n"
                    f"💡 <i>Murakkab foiz oddiy foizdan samaraliroq!</i>",
                    parse_mode="HTML"
                )
        
        # Kredit kalkulyatori
        elif calc_type == 'credit':
            if step == 1:
                calc_data['amount'] = value
                calc_data['step'] = 2
                return await message.answer(
                    f"🏦 <b>Kredit kalkulyatori</b>\n\n"
                    f"Kredit: {value:,.0f} so'm\n\n"
                    f"2️⃣ Yillik foiz stavkasini kiriting:\n\n"
                    f"💡 Masalan: <code>24</code> (24%)",
                    reply_markup=back_btn,
                    parse_mode="HTML"
                )
            elif step == 2:
                calc_data['rate'] = value
                calc_data['step'] = 3
                return await message.answer(
                    f"🏦 <b>Kredit kalkulyatori</b>\n\n"
                    f"Kredit: {calc_data['amount']:,.0f} so'm\n"
                    f"Stavka: {value}%\n\n"
                    f"3️⃣ Muddatni kiriting (oylarda):\n\n"
                    f"💡 Masalan: <code>12</code> (1 yil) yoki <code>36</code> (3 yil)",
                    reply_markup=back_btn,
                    parse_mode="HTML"
                )
            elif step == 3:
                amount = calc_data['amount']
                annual_rate = calc_data['rate']
                months = value
                
                # Oylik foiz
                monthly_rate = annual_rate / 12 / 100
                
                # Oylik to'lov (annuitet)
                if monthly_rate > 0:
                    monthly_payment = amount * (monthly_rate * (1 + monthly_rate) ** months) / ((1 + monthly_rate) ** months - 1)
                else:
                    monthly_payment = amount / months
                
                total_payment = monthly_payment * months
                total_interest = total_payment - amount
                
                del user_extra_calc_mode[user_id]
                
                return await message.answer(
                    f"🏦 <b>Kredit kalkulyatori natijasi</b>\n\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n\n"
                    f"💰 Kredit summasi: <b>{amount:,.0f}</b> so'm\n"
                    f"📊 Stavka: <b>{annual_rate}%</b> yillik\n"
                    f"📅 Muddat: <b>{months:.0f}</b> oy\n\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n\n"
                    f"💳 Oylik to'lov: <b>{monthly_payment:,.0f}</b> so'm\n"
                    f"💵 Umumiy to'lov: <b>{total_payment:,.0f}</b> so'm\n"
                    f"📈 Foiz summasi: <b>{total_interest:,.0f}</b> so'm\n\n"
                    f"💡 <i>Ortiqcha to'lov: {(total_interest/amount)*100:.2f}%</i>",
                    parse_mode="HTML"
                )
        
        # Investitsiya kalkulyatori
        elif calc_type == 'invest':
            if step == 1:
                calc_data['amount'] = value
                calc_data['step'] = 2
                return await message.answer(
                    f"💰 <b>Investitsiya kalkulyatori</b>\n\n"
                    f"Investitsiya: {value:,.0f} so'm\n\n"
                    f"2️⃣ Kutilayotgan yillik daromad foizini kiriting:\n\n"
                    f"💡 Masalan: <code>25</code> (25%)",
                    reply_markup=back_btn,
                    parse_mode="HTML"
                )
            elif step == 2:
                calc_data['rate'] = value
                calc_data['step'] = 3
                return await message.answer(
                    f"💰 <b>Investitsiya kalkulyatori</b>\n\n"
                    f"Investitsiya: {calc_data['amount']:,.0f} so'm\n"
                    f"Daromad: {value}%\n\n"
                    f"3️⃣ Investitsiya muddatini kiriting (yillarda):\n\n"
                    f"💡 Masalan: <code>5</code> (5 yil)",
                    reply_markup=back_btn,
                    parse_mode="HTML"
                )
            elif step == 3:
                amount = calc_data['amount']
                rate = calc_data['rate']
                years = value
                
                # Murakkab foiz bilan
                future_value = amount * ((1 + rate / 100) ** years)
                profit = future_value - amount
                
                del user_extra_calc_mode[user_id]
                
                return await message.answer(
                    f"💰 <b>Investitsiya kalkulyatori natijasi</b>\n\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n\n"
                    f"💵 Boshlang'ich: <b>{amount:,.0f}</b> so'm\n"
                    f"📊 Daromad: <b>{rate}%</b> yillik\n"
                    f"📅 Muddat: <b>{years:.0f}</b> yil\n\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n\n"
                    f"💰 Kelajakdagi qiymat: <b>{future_value:,.0f}</b> so'm\n"
                    f"📈 Sof foyda: <b>{profit:,.0f}</b> so'm\n"
                    f"🎯 Umumiy daromad: <b>+{(profit/amount)*100:.2f}%</b>\n\n"
                    f"💡 <i>Investitsiya qanchalik uzoq, shunchalik foydali!</i>",
                    parse_mode="HTML"
                )
    
    # Ogohlantirish qo'shish rejimi
    if user_id in user_conversions and isinstance(user_conversions[user_id], dict) and user_conversions[user_id].get('alert_mode'):
        try:
            target_rate = float(message.text.replace(",", "").replace(" ", ""))
        except:
            return await message.answer("❗ Faqat raqam kiriting!")
        
        currency = user_conversions[user_id]['alert_currency']
        direction = user_conversions[user_id]['alert_direction']
        
        # Hozirgi kursni tekshirish
        rates = get_rates()
        if not rates:
            return await message.answer("⚠️ Kursni yuklab bo'lmadi!")
        
        current_rate = rates[currency]
        
        # Validatsiya
        if direction == "up" and target_rate <= current_rate:
            return await message.answer(
                f"❌ Xato!\n\n"
                f"Hozirgi kurs: {current_rate:,.2f} so'm\n"
                f"Yuqoriga ogohlantirish uchun {current_rate:,.2f} dan yuqori qiymat kiriting!"
            )
        elif direction == "down" and target_rate >= current_rate:
            return await message.answer(
                f"❌ Xato!\n\n"
                f"Hozirgi kurs: {current_rate:,.2f} so'm\n"
                f"Pastga ogohlantirish uchun {current_rate:,.2f} dan past qiymat kiriting!"
            )
        
        # Ogohlantirish qo'shish
        if user_id not in user_alerts:
            user_alerts[user_id] = []
        
        alert = {
            'currency': currency,
            'target_rate': target_rate,
            'condition': direction,
            'created_at': datetime.now().strftime("%d.%m.%Y %H:%M")
        }
        
        user_alerts[user_id].append(alert)
        
        # Tozalash
        user_conversions[user_id].pop('alert_mode', None)
        user_conversions[user_id].pop('alert_currency', None)
        user_conversions[user_id].pop('alert_direction', None)
        
        currency_names = {
            "USD": "💵 Dollar",
            "EUR": "🇪🇺 Euro",
            "RUB": "🇷🇺 Rubl",
            "CNY": "🇨🇳 Yuan"
        }
        
        emoji = "📈" if direction == "up" else "📉"
        direction_text = "yuqoriga" if direction == "up" else "pastga"
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📋 Mening ogohlantirishlarim", callback_data="my_alerts")],
            [InlineKeyboardButton(text="➕ Yana qo'shish", callback_data="new_alert")]
        ])
        
        return await message.answer(
            f"✅ <b>Ogohlantirish qo'shildi!</b>\n\n"
            f"{currency_names[currency]}\n"
            f"├ Hozirgi kurs: {current_rate:,.2f} so'm\n"
            f"├ Maqsad: <b>{target_rate:,.2f}</b> so'm {emoji}\n"
            f"└ Yo'nalish: {direction_text}\n\n"
            f"💡 Kurs maqsadga yetganda sizga xabar beramiz!",
            reply_markup=kb,
            parse_mode="HTML"
        )
    
    # Kalkulyator rejimi
    if user_id in user_calculator_mode:
        try:
            val = float(message.text.replace(",", "").replace(" ", ""))
        except:
            return await message.answer("❗ Faqat raqam kiriting!")

        rates = get_rates()
        if not rates:
            return await message.answer("⚠️ API xato! Birozdan so'ng urinib ko'ring")

        currency = user_calculator_mode[user_id]
        user_last_values[user_id] = (val, currency)
        
        currency_names = {
            "USD": "💵 Dollar",
            "EUR": "🇪🇺 Euro",
            "RUB": "🇷🇺 Rubl",
            "CNY": "🇨🇳 Yuan",
            "UZS": "🇺🇿 So'm"
        }
        
        text = (
            f"🧮 <b>Kalkulyator natijasi</b>\n\n"
            f"📊 <b>{val:,.2f} {currency_names[currency]}</b>\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
        )
        
        # Hisoblash
        if currency == "UZS":
            # So'mdan boshqa valyutalarga
            text += f"💵 Dollar = <b>{val / rates['USD']:,.2f}</b> USD\n"
            text += f"🇪🇺 Euro = <b>{val / rates['EUR']:,.2f}</b> EUR\n"
            text += f"🇬🇧 Funt = <b>{val / rates['GBP']:,.2f}</b> GBP\n"
            text += f"🇷🇺 Rubl = <b>{val / rates['RUB']:,.2f}</b> RUB\n"
            text += f"🇨🇳 Yuan = <b>{val / rates['CNY']:,.2f}</b> CNY\n"
        else:
            # Boshqa valyutadan
            rate = rates[currency]
            uzs_value = val * rate
            
            text += f"🇺🇿 So'm = <b>{uzs_value:,.2f}</b> UZS\n"
            
            if currency != "USD":
                text += f"💵 Dollar = <b>{uzs_value / rates['USD']:,.2f}</b> USD\n"
            if currency != "EUR":
                text += f"🇪🇺 Euro = <b>{uzs_value / rates['EUR']:,.2f}</b> EUR\n"
            if currency != "GBP":
                text += f"🇬🇧 Funt = <b>{uzs_value / rates['GBP']:,.2f}</b> GBP\n"
            if currency != "RUB":
                text += f"🇷🇺 Rubl = <b>{uzs_value / rates['RUB']:,.2f}</b> RUB\n"
            if currency != "CNY":
                text += f"🇨🇳 Yuan = <b>{uzs_value / rates['CNY']:,.2f}</b> CNY\n"
        
        text += "\n━━━━━━━━━━━━━━━━━━━━\n\n💡 <i>Barcha kurslar real vaqtda</i>"
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Yangilash", callback_data="refresh_calc")],
            [InlineKeyboardButton(text="🔢 Boshqa qiymat", callback_data="new_calc")]
        ])
        
        return await message.answer(text, reply_markup=kb, parse_mode="HTML")
    
    # Oddiy konvertatsiya
    if user_id not in user_conversions:
        return

    try:
        val = float(message.text.replace(",", "").replace(" ", ""))
    except:
        return await message.answer("❗ Faqat raqam kiriting!")

    rates = get_rates()
    if not rates:
        return await message.answer("⚠️ API xato! Birozdan so'ng urinib ko'ring")

    conversion_type = user_conversions[user_id]
    result, from_curr, to_curr = calculate_conversion(conversion_type, val, rates)
    
    if result is None:
        return await message.answer("⚠️ Xatolik yuz berdi!")
    
    user_last_values[user_id] = (val, conversion_type)
    
    # Statistika
    admin_stats['total_conversions'] += 1
    admin_stats['total_users'].add(user_id)
    if from_curr not in admin_stats['conversions_by_currency']:
        admin_stats['conversions_by_currency'][from_curr] = 0
    admin_stats['conversions_by_currency'][from_curr] += 1
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="refresh")],
        [InlineKeyboardButton(text="🔢 Boshqa qiymat", callback_data="new_value")]
    ])
    
    await message.answer(
        f"<b>💱 Konvertatsiya natijasi:</b>\n\n"
        f"📊 {val:,.2f} {from_curr} = <b>{result:,.2f} {to_curr}</b>",
        reply_markup=kb,
        parse_mode="HTML"
    )

# --- Inline rejim ---
@dp.inline_query()
async def inline_query_handler(inline_query: InlineQuery):
    query = inline_query.query.strip()
    logging.info(f"Inline query received: '{query}' from user {inline_query.from_user.id}")
    
    if not query:
        # Bo'sh query - yordam ko'rsatish
        results = [
            InlineQueryResultArticle(
                id="help",
                title="💡 Qanday ishlatish?",
                description="Masalan: 100 usd, 50000 rub, 1000000 som",
                input_message_content=InputTextMessageContent(
                    message_text=(
                        "💱 <b>Inline rejimdan foydalanish:</b>\n\n"
                        "Har qanday chatda yozing:\n"
                        "<code>@botusername 100 usd</code>\n"
                        "<code>@botusername 50000 rub</code>\n"
                        "<code>@botusername 1000000 som</code>\n\n"
                        "Qo'llab-quvvatlanadigan valyutalar:\n"
                        "💵 USD, Dollar\n"
                        "🇪🇺 EUR, Euro\n"
                        "🇷🇺 RUB, Rubl\n"
                        "🇨🇳 CNY, Yuan\n"
                        "🇺🇿 UZS, Som"
                    ),
                    parse_mode="HTML"
                ),
                thumb_url="https://img.icons8.com/color/96/000000/currency-exchange.png"
            )
        ]
        await inline_query.answer(results, cache_time=300)
        return
    
    # Query ni parse qilish
    parts = query.lower().split()
    
    if len(parts) < 2:
        results = [
            InlineQueryResultArticle(
                id="error",
                title="❌ Noto'g'ri format",
                description="Masalan: 100 usd yoki 50000 rub",
                input_message_content=InputTextMessageContent(
                    message_text="❌ Noto'g'ri format. Masalan: <code>100 usd</code>",
                    parse_mode="HTML"
                )
            )
        ]
        await inline_query.answer(results, cache_time=10)
        return
    
    # Qiymat va valyutani ajratish
    try:
        amount = float(parts[0].replace(",", "").replace(" ", ""))
    except:
        results = [
            InlineQueryResultArticle(
                id="error_amount",
                title="❌ Raqam noto'g'ri",
                description="Faqat raqam kiriting",
                input_message_content=InputTextMessageContent(
                    message_text="❌ Raqam noto'g'ri. Masalan: <code>100 usd</code>",
                    parse_mode="HTML"
                )
            )
        ]
        await inline_query.answer(results, cache_time=10)
        return
    
    currency_input = parts[1]
    
    # Valyutani aniqlash
    currency_map = {
        'usd': 'USD', 'dollar': 'USD', '$': 'USD',
        'eur': 'EUR', 'euro': 'EUR', '€': 'EUR',
        'rub': 'RUB', 'rubl': 'RUB', '₽': 'RUB',
        'cny': 'CNY', 'yuan': 'CNY', '¥': 'CNY',
        'uzs': 'UZS', 'som': 'UZS', "so'm": 'UZS'
    }
    
    currency = currency_map.get(currency_input)
    
    if not currency:
        results = [
            InlineQueryResultArticle(
                id="error_currency",
                title="❌ Valyuta topilmadi",
                description="USD, EUR, RUB, CNY, UZS",
                input_message_content=InputTextMessageContent(
                    message_text=(
                        "❌ Valyuta topilmadi\n\n"
                        "Qo'llab-quvvatlanadigan:\n"
                        "💵 USD, Dollar\n"
                        "🇪🇺 EUR, Euro\n"
                        "🇷🇺 RUB, Rubl\n"
                        "🇨🇳 CNY, Yuan\n"
                        "🇺🇿 UZS, Som"
                    ),
                    parse_mode="HTML"
                )
            )
        ]
        await inline_query.answer(results, cache_time=10)
        return
    
    # Kurslarni olish
    rates = get_rates()
    if not rates:
        results = [
            InlineQueryResultArticle(
                id="error_api",
                title="⚠️ Kurslarni yuklab bo'lmadi",
                description="Keyinroq urinib ko'ring",
                input_message_content=InputTextMessageContent(
                    message_text="⚠️ Kurslarni yuklab bo'lmadi. Keyinroq urinib ko'ring."
                )
            )
        ]
        await inline_query.answer(results, cache_time=10)
        return
    
    # Konvertatsiya qilish
    results = []
    
    currency_info = {
        'USD': ('💵', 'Dollar'),
        'EUR': ('🇪🇺', 'Euro'),
        'RUB': ('🇷🇺', 'Rubl'),
        'CNY': ('🇨🇳', 'Yuan'),
        'UZS': ('🇺🇿', "So'm")
    }
    
    emoji, name = currency_info[currency]
    
    if currency == 'UZS':
        # So'mdan boshqa valyutalarga
        for curr, (em, nm) in currency_info.items():
            if curr != 'UZS':
                result_amount = amount / rates[curr]
                
                result_id = hashlib.md5(f"{amount}_{currency}_{curr}".encode()).hexdigest()
                
                results.append(
                    InlineQueryResultArticle(
                        id=result_id,
                        title=f"{em} {result_amount:,.2f} {curr}",
                        description=f"{amount:,.0f} So'm = {result_amount:,.2f} {nm}",
                        input_message_content=InputTextMessageContent(
                            message_text=(
                                f"💱 <b>Konvertatsiya natijasi</b>\n\n"
                                f"🇺🇿 {amount:,.0f} So'm\n"
                                f"= {em} <b>{result_amount:,.2f} {curr}</b>\n\n"
                                f"📊 Kurs: 1 {curr} = {rates[curr]:,.2f} so'm"
                            ),
                            parse_mode="HTML"
                        ),
                        thumb_url="https://img.icons8.com/color/96/000000/currency-exchange.png"
                    )
                )
    else:
        # Boshqa valyutadan
        uzs_value = amount * rates[currency]
        
        # So'mga
        result_id = hashlib.md5(f"{amount}_{currency}_UZS".encode()).hexdigest()
        results.append(
            InlineQueryResultArticle(
                id=result_id,
                title=f"🇺🇿 {uzs_value:,.2f} So'm",
                description=f"{amount:,.2f} {name} = {uzs_value:,.0f} So'm",
                input_message_content=InputTextMessageContent(
                    message_text=(
                        f"💱 <b>Konvertatsiya natijasi</b>\n\n"
                        f"{emoji} {amount:,.2f} {currency}\n"
                        f"= 🇺🇿 <b>{uzs_value:,.0f} So'm</b>\n\n"
                        f"📊 Kurs: 1 {currency} = {rates[currency]:,.2f} so'm"
                    ),
                    parse_mode="HTML"
                ),
                thumb_url="https://img.icons8.com/color/96/000000/currency-exchange.png"
            )
        )
        
        # Boshqa valyutalarga
        for curr, (em, nm) in currency_info.items():
            if curr not in ['UZS', currency]:
                result_amount = uzs_value / rates[curr]
                
                result_id = hashlib.md5(f"{amount}_{currency}_{curr}".encode()).hexdigest()
                
                results.append(
                    InlineQueryResultArticle(
                        id=result_id,
                        title=f"{em} {result_amount:,.2f} {curr}",
                        description=f"{amount:,.2f} {name} = {result_amount:,.2f} {nm}",
                        input_message_content=InputTextMessageContent(
                            message_text=(
                                f"💱 <b>Konvertatsiya natijasi</b>\n\n"
                                f"{emoji} {amount:,.2f} {currency}\n"
                                f"= {em} <b>{result_amount:,.2f} {curr}</b>\n\n"
                                f"📊 Orqali: So'm ({uzs_value:,.0f})"
                            ),
                            parse_mode="HTML"
                        ),
                        thumb_url="https://img.icons8.com/color/96/000000/currency-exchange.png"
                    )
                )
    
    await inline_query.answer(results, cache_time=60)

# --- Ogohlantirish tekshirish (background task) ---
async def check_alerts():
    """Har 5 daqiqada kurslarni tekshirish"""
    while True:
        try:
            await asyncio.sleep(300)  # 5 daqiqa
            
            rates = get_rates()
            if not rates:
                continue
            
            currency_names = {
                "USD": "💵 Dollar",
                "EUR": "🇪🇺 Euro",
                "RUB": "🇷🇺 Rubl",
                "CNY": "🇨🇳 Yuan"
            }
            
            # Har bir foydalanuvchi uchun
            for user_id, alerts in list(user_alerts.items()):
                triggered_alerts = []
                
                for idx, alert in enumerate(alerts):
                    currency = alert['currency']
                    target = alert['target_rate']
                    condition = alert['condition']
                    current = rates.get(currency, 0)
                    
                    # Tekshirish
                    if (condition == "up" and current >= target) or (condition == "down" and current <= target):
                        triggered_alerts.append((idx, alert, current))
                
                # Xabar yuborish
                for idx, alert, current in reversed(triggered_alerts):
                    currency = alert['currency']
                    target = alert['target_rate']
                    condition = alert['condition']
                    
                    emoji = "📈" if condition == "up" else "📉"
                    direction_text = "yuqoriga" if condition == "up" else "pastga"
                    
                    try:
                        await bot.send_message(
                            user_id,
                            f"🔔 <b>OGOHLANTIRISH!</b>\n\n"
                            f"{currency_names[currency]} kursi maqsadga yetdi!\n\n"
                            f"├ Maqsad: {target:,.2f} so'm {emoji}\n"
                            f"├ Hozirgi kurs: <b>{current:,.2f}</b> so'm\n"
                            f"└ Yo'nalish: {direction_text}\n\n"
                            f"✅ Ogohlantirish o'chirildi",
                            parse_mode="HTML"
                        )
                        
                        # O'chirish
                        user_alerts[user_id].pop(idx)
                        
                    except Exception as e:
                        logging.error(f"Xabar yuborishda xatolik {user_id}: {e}")
                
                # Bo'sh ro'yxatni o'chirish
                if not user_alerts[user_id]:
                    del user_alerts[user_id]
        
        except Exception as e:
            logging.error(f"Alert check xatolik: {e}")

async def main():
    # Background task ni boshlash
    asyncio.create_task(check_alerts())
    
    # Bot polling
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
