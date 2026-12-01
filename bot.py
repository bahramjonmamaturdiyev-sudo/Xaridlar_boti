import os
import sqlite3
from datetime import datetime

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters
)

TOKEN = os.getenv("BOT_TOKEN")
DB = "xaridlar.db"

PRODUCTS = {
    "🥩 Go‘sht mahsulotlari": [
        "Mol go‘shti", "Qo‘y go‘shti", "Tovuq go‘shti",
        "Qiyma", "Jigar", "Kolbasa"
    ],
    "🥬 Sabzavotlar": [
        "Kartoshka", "Piyoz", "Sabzi", "Pomidor",
        "Bodring", "Karam", "Sarimsoq", "Lavlagi"
    ],
    "🍎 Mevalar": [
        "Olma", "Banan", "Apelsin", "Mandarin",
        "Uzum", "Nok", "Anor", "Limon"
    ],
    "🥛 Sut mahsulotlari": [
        "Sut", "Qatiq", "Smetana", "Tvorog",
        "Pishloq", "Sariyog‘", "Qaymoq"
    ],
    "🍞 Non mahsulotlari": [
        "Non", "Patir", "Bulochka", "Lavash"
    ],
    "🍚 Oziq-ovqat": [
        "Guruch", "Un", "Shakar", "Tuz",
        "Makaron", "Grechka", "Mosh", "Loviya",
        "No‘xat", "O‘simlik yog‘i", "Choy"
    ],
    "🥤 Ichimliklar": [
        "Suv", "Coca-Cola", "Pepsi", "Sharbat",
        "Mineral suv"
    ],
    "🍬 Shirinliklar": [
        "Konfet", "Shokolad", "Pechenye",
        "Vafli", "Tort"
    ],
    "🧴 Maishiy mahsulotlar": [
        "Sovun", "Shampun", "Kir yuvish kukuni",
        "Tish pastasi", "Idish yuvish vositasi",
        "Salfetka", "Hojatxona qog‘ozi"
    ]
}


def db():
    return sqlite3.connect(DB)


def init_db():
    con = db()
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            name TEXT,
            category TEXT,
            UNIQUE(user_id, name)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS selected (
            user_id INTEGER,
            product_id INTEGER,
            PRIMARY KEY(user_id, product_id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS purchases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            created_at TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            purchase_id INTEGER,
            name TEXT,
            quantity REAL,
            unit TEXT,
            price REAL,
            total REAL
        )
    """)

    con.commit()
    con.close()


def add_products(user_id):
    con = db()
    cur = con.cursor()

    for category, names in PRODUCTS.items():
        for name in names:
            cur.execute("""
                INSERT OR IGNORE INTO products
                (user_id, name, category)
                VALUES (?, ?, ?)
            """, (user_id, name, category))

    con.commit()
    con.close()


def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📚 Barcha mahsulotlar",
                              callback_data="catalog")],
        [InlineKeyboardButton("📋 Tanlangan mahsulotlar",
                              callback_data="selected")],
        [InlineKeyboardButton("🛒 Yangi xarid",
                              callback_data="new")],
        [InlineKeyboardButton("📊 Xaridlar tarixi",
                              callback_data="history")]
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    add_products(user_id)

    await update.message.reply_text(
        "Assalomu alaykum!\n"
        "🛒 Shaxsiy xaridlar hisob-kitobi botiga xush kelibsiz!",
        reply_markup=main_keyboard()
    )


async def show_catalog(query, user_id):
    buttons = []

    for category in PRODUCTS:
        buttons.append([
            InlineKeyboardButton(
                category,
                callback_data="cat:" + category
            )
        ])

    buttons.append([
        InlineKeyboardButton("⬅️ Bosh menyu", callback_data="home")
    ])

    await query.edit_message_text(
        "📚 Mahsulotlar kategoriyasini tanlang:",
        reply_markup=InlineKeyboardMarkup(buttons)
    )


async def show_category(query, user_id, category):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT id, name FROM products
        WHERE user_id=? AND category=?
        ORDER BY name
    """, (user_id, category))

    products = cur.fetchall()

    cur.execute("""
        SELECT product_id FROM selected WHERE user_id=?
    """, (user_id,))

    selected = {x[0] for x in cur.fetchall()}
    con.close()

    buttons = []

    for pid, name in products:
        mark = "✅" if pid in selected else "⬜"
        buttons.append([
            InlineKeyboardButton(
                f"{mark} {name}",
                callback_data=f"toggle:{pid}:{category}"
            )
        ])

    buttons.append([
        InlineKeyboardButton("⬅️ Kategoriyalar", callback_data="catalog")
    ])

    await query.edit_message_text(
        f"{category}\n\nKerakli mahsulotlarni belgilang:",
        reply_markup=InlineKeyboardMarkup(buttons)
    )


async def show_selected(query, user_id):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT p.id, p.name
        FROM products p
        JOIN selected s ON p.id=s.product_id
        WHERE s.user_id=?
        ORDER BY p.name
    """, (user_id,))

    rows = cur.fetchall()
    con.close()

    if not rows:
        text = "Hozircha mahsulot tanlanmagan."
    else:
        text = "📋 TANLANGAN MAHSULOTLAR\n\n"
        text += "\n".join(f"✅ {name}" for _, name in rows)

    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ Bosh menyu", callback_data="home")]
        ])
    )


async def new_purchase(query, user_id, context):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT p.id, p.name
        FROM products p
        JOIN selected s ON p.id=s.product_id
        WHERE s.user_id=?
        ORDER BY p.name
    """, (user_id,))

    rows = cur.fetchall()

    if not rows:
        con.close()
        await query.edit_message_text(
            "Avval mahsulotlarni tanlab oling!",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📚 Mahsulot tanlash",
                                      callback_data="catalog")]
            ])
        )
        return

    cur.execute("""
        INSERT INTO purchases (user_id, created_at)
        VALUES (?, ?)
    """, (user_id, datetime.now().strftime("%d.%m.%Y %H:%M")))

    purchase_id = cur.lastrowid
    con.commit()
    con.close()

    context.user_data["purchase_id"] = purchase_id
    context.user_data["pending"] = None

    buttons = []

    for pid, name in rows:
        buttons.append([
            InlineKeyboardButton(
                "⬜ " + name,
                callback_data=f"buy:{pid}"
            )
        ])

    buttons.append([
        InlineKeyboardButton("🏁 TAYYOR", callback_data="finish")
    ])

    await query.edit_message_text(
        "🛒 BUGUNGI XARID RO‘YXATI\n\n"
        "Xarid qilgan mahsulotingizni bosing.\n"
        "Miqdor va narxni kiriting.",
        reply_markup=InlineKeyboardMarkup(buttons)
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    data = query.data

    if data == "home":
        await query.edit_message_text(
            "🛒 ASOSIY MENYU",
            reply_markup=main_keyboard()
        )

    elif data == "catalog":
        await show_catalog(query, user_id)

    elif data.startswith("cat:"):
        await show_category(query, user_id, data[4:])

    elif data.startswith("toggle:"):
        _, pid, category = data.split(":", 2)
        pid = int(pid)

        con = db()
        cur = con.cursor()

        cur.execute("""
            SELECT 1 FROM selected
            WHERE user_id=? AND product_id=?
        """, (user_id, pid))

        if cur.fetchone():
            cur.execute("""
                DELETE FROM selected
                WHERE user_id=? AND product_id=?
            """, (user_id, pid))
        else:
            cur.execute("""
                INSERT OR IGNORE INTO selected
                VALUES (?, ?)
            """, (user_id, pid))

        con.commit()
        con.close()

        await show_category(query, user_id, category)

    elif data == "selected":
        await show_selected(query, user_id)

    elif data == "new":
        await new_purchase(query, user_id, context)

    elif data.startswith("buy:"):
        pid = int(data.split(":")[1])

        con = db()
        cur = con.cursor()
        cur.execute("""
            SELECT name FROM products
            WHERE id=? AND user_id=?
        """, (pid, user_id))
        row = cur.fetchone()
        con.close()

        if not row:
            return

        context.user_data["pending"] = {
            "name": row[0],
            "step": "quantity"
        }

        await query.message.reply_text(
            f"📦 {row[0]}\n\n"
            "Miqdorni kiriting.\n"
            "Masalan: 2 yoki 1.5"
        )

    elif data == "finish":
        purchase_id = context.user_data.get("purchase_id")

        if not purchase_id:
            await query.message.reply_text("Faol xarid topilmadi.")
            return

        con = db()
        cur = con.cursor()

        cur.execute("""
            SELECT name, quantity, unit, price, total
            FROM items WHERE purchase_id=?
        """, (purchase_id,))

        rows = cur.fetchall()

        if not rows:
            con.close()
            await query.message.reply_text(
                "Hali xarid qilingan mahsulot kiritilmagan."
            )
            return

        total = sum(row[4] for row in rows)

        text = "🧾 XARID HISOBOTI\n"
        text += "━━━━━━━━━━━━━━\n"

        for name, qty, unit, price, summa in rows:
            text += (
                f"\n📦 {name}\n"
                f"   Miqdor: {qty:g} {unit}\n"
                f"   Narxi: {price:,.0f} so‘m\n"
                f"   Jami: {summa:,.0f} so‘m\n"
            )

        text += "\n━━━━━━━━━━━━━━\n"
        text += f"💰 UMUMIY: {total:,.0f} SO‘M"

        con.close()

        context.user_data.pop("purchase_id", None)
        context.user_data.pop("pending", None)

        await query.message.reply_text(
            text,
            reply_markup=main_keyboard()
        )

    elif data == "history":
        con = db()
        cur = con.cursor()

        cur.execute("""
            SELECT p.id, p.created_at, COALESCE(SUM(i.total), 0)
            FROM purchases p
            LEFT JOIN items i ON p.id=i.purchase_id
            WHERE p.user_id=?
            GROUP BY p.id
            ORDER BY p.id DESC
            LIMIT 10
        """, (user_id,))

        rows = cur.fetchall()
        con.close()

        text = "📊 OXIRGI XARIDLAR\n\n"

        if not rows:
            text += "Hozircha xaridlar mavjud emas."
        else:
            for _, date, total in rows:
                text += f"📅 {date} — {total:,.0f} so‘m\n"

        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("⬅️ Bosh menyu", callback_data="home")]
            ])
        )


async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pending = context.user_data.get("pending")

    if not pending:
        await update.message.reply_text(
            "Menyudan kerakli bo‘limni tanlang.",
            reply_markup=main_keyboard()
        )
        return

    if pending["step"] == "unit":
        unit = update.message.text.strip()

        if not unit:
            await update.message.reply_text("O‘lchov birligini kiriting.")
            return

        pending["unit"] = unit
        pending["step"] = "price"

        await update.message.reply_text(
            "Birlik narxini so‘mda kiriting.\nMasalan: 12000"
        )
        return

    try:
        value = float(update.message.text.replace(",", "."))
        if value <= 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text(
            "Iltimos, musbat son kiriting."
        )
        return

    if pending["step"] == "quantity":
        pending["quantity"] = value
        pending["step"] = "unit"

        await update.message.reply_text(
            "O‘lchov birligini kiriting:\n"
            "Masalan: kg, dona, litr, quti, pachka."
        )

    elif pending["step"] == "price":
        quantity = pending["quantity"]
        price = value
        total = quantity * price

        con = db()
        cur = con.cursor()

        cur.execute("""
            INSERT INTO items
            (purchase_id, name, quantity, unit, price, total)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            context.user_data["purchase_id"],
            pending["name"],
            quantity,
            pending["unit"],
            price,
            total
        ))

        con.commit()
        con.close()

        context.user_data["pending"] = None

        await update.message.reply_text(
            f"✅ {pending['name']} qo‘shildi!\n\n"
            f"Miqdor: {quantity:g} {pending['unit']}\n"
            f"Narxi: {price:,.0f} so‘m\n"
            f"Jami: {total:,.0f} so‘m"
        )


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "Amal bekor qilindi.",
        reply_markup=main_keyboard()
    )


def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN sozlanmagan!")

    init_db()

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND,
        text_handler
    ))

    print("Bot ishga tushdi!")
    app.run_polling()


if __name__ == "__main__":
    main()
