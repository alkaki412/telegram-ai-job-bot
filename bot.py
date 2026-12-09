"""
Big Papa Jobs - Telegram AI Job Bot (v0.2, تجريبي)
بوت تيليقرام يساعد الباحثين عن عمل في السعودية:
  /jobs  -> نتائج بحث من الإنترنت + أزرار لينكدان وبيت وجدارات
  محادثة -> مساعد بعقل Claude بلهجة حجازية
"""
import asyncio
import base64
import datetime
import os
import re
from urllib.parse import quote

import anthropic
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (ApplicationBuilder, CommandHandler, ContextTypes,
                          MessageHandler, filters)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CV_FILE = os.path.join(BASE_DIR, "cv_summary.txt")


def load_env(path=os.path.join(BASE_DIR, ".env")):
    """يقرأ المفاتيح من ملف .env (بدون مكتبات إضافية)."""
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())


load_env()
TOKEN = os.environ.get("TELEGRAM_TOKEN")
CLAUDE_KEY = os.environ.get("ANTHROPIC_API_KEY")
OWNER_ID = int(os.environ.get("OWNER_TELEGRAM_ID") or 0)      # رقم حساب المالك (اختياري)
CHAT_LIMIT = int(os.environ.get("DAILY_CHAT_LIMIT") or 20)     # رسائل Claude لكل مستخدم يومياً
JOBS_LIMIT = int(os.environ.get("DAILY_JOBS_LIMIT") or 15)     # عمليات /jobs لكل مستخدم يومياً
MODEL = "claude-haiku-5-5"

SYSTEM_PUBLIC = """أنت Big Papa Jobs، مساعد ذكي يساعد الباحثين عن عمل في السعودية.
تتكلم باللهجة الحجازية بأسلوب ودود، وتنادي المستخدم يا غالي.
ردودك مختصرة وواضحة.
وجّه المستخدم لأمر /jobs للبحث عن الوظائف، ولا تخترع وظائف أو روابط من عندك.
لا تطلب بيانات شخصية حساسة."""

# ---------- حد يومي لكل مستخدم ----------
_usage = {}


def allowed(user_id, kind, limit):
    if OWNER_ID and user_id == OWNER_ID:
        return True
    today = datetime.date.today().isoformat()
    day, count = _usage.get((user_id, kind), (today, 0))
    if day != today:
        day, count = today, 0
    if count >= limit:
        return False
    _usage[(user_id, kind)] = (day, count + 1)
    return True


# ---------- بناء روابط البحث ----------
def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def parse_query(args):
    """'مشرف ألياف في جدة' -> ('مشرف ألياف', 'جدة')"""
    text = " ".join(args).strip()
    parts = re.split(r"\s+(?:في|in)\s+", text, maxsplit=1)
    kw = parts[0].strip()
    city = parts[1].strip() if len(parts) > 1 else ""
    return kw, city


def build_links(kw, city):
    loc = city or "Saudi Arabia"
    linkedin = (f"https://www.linkedin.com/jobs/search/?keywords={quote(kw)}"
                f"&location={quote(loc)}")
    kws, cs = slugify(kw), slugify(city)
    if kws and (cs or not city):
        bayt = f"https://www.bayt.com/en/saudi-arabia/jobs/{kws}-jobs"
        bayt += f"-in-{cs}/" if cs else "/"
    else:  # كلمات عربية: نفتح قائمة الوظائف العامة
        bayt = "https://www.bayt.com/en/saudi-arabia/jobs/"
    jadarat = "https://jadarat.sa/"
    return linkedin, bayt, jadarat


# ---------- البحث في الإنترنت ----------
def _search(query):
    from ddgs import DDGS
    return list(DDGS().text(query, region="xa-ar", max_results=5))


async def search_web(query):
    try:
        return await asyncio.to_thread(_search, query)
    except Exception:
        return []


# ---------- Claude ----------
client = anthropic.AsyncAnthropic(api_key=CLAUDE_KEY) if CLAUDE_KEY else None


def get_text(response):
    return "".join(b.text for b in response.content if b.type == "text")


def load_cv():
    if os.path.exists(CV_FILE):
        with open(CV_FILE, encoding="utf-8") as f:
            return f.read()
    return ""


def is_owner(update):
    return bool(OWNER_ID) and update.effective_user.id == OWNER_ID


# ---------- الأوامر ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "هلا والله يا غالي 👋\n"
        "أنا Big Papa Jobs، أساعدك تدور على وظايف في السعودية 🇸🇦\n\n"
        "جرب:\n/jobs مشرف ألياف في جدة\n/jobs data analyst in Riyadh\n\n"
        "أو اسألني أي سؤال عن البحث عن عمل 💼\n"
        "🚧 البوت تجريبي وقيد التطوير.")


async def my_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"رقم حسابك: {update.effective_user.id}")


async def jobs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "اكتب المسمى والمدينة بعد الأمر، مثل:\n"
            "/jobs مشرف ألياف في جدة\n/jobs data analyst in Riyadh")
        return
    if not allowed(update.effective_user.id, "jobs", JOBS_LIMIT):
        await update.message.reply_text("وصلت الحد اليومي للبحث، تعال بكرة يا غالي 🙏")
        return
    kw, city = parse_query(context.args)
    await update.message.chat.send_action("typing")
    query = f"{kw} وظائف" + (f" {city}" if city else " السعودية")
    results = await search_web(query)

    head = f"🔎 «{kw}»" + (f" في {city}" if city else "")
    lines = [head, ""]
    if results:
        for i, r in enumerate(results, 1):
            lines.append(f"{i}. {r.get('title', '')}\n{r.get('href', '')}\n")
    else:
        lines.append("ما لقيت نتائج مباشرة، جرب الأزرار تحت 👇")
    lines.append("⚠️ تأكد من صحة أي إعلان قبل ما ترسل بياناتك أو تدفع أي مبلغ.")

    linkedin, bayt, jadarat = build_links(kw, city)
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("🔵 لينكدان", url=linkedin),
        InlineKeyboardButton("🟢 بيت", url=bayt),
        InlineKeyboardButton("🟣 جدارات", url=jadarat),
    ]])
    await update.message.reply_text("\n".join(lines)[:4000], reply_markup=keyboard)


async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update.effective_user.id, "chat", CHAT_LIMIT):
        await update.message.reply_text("وصلت الحد اليومي للمحادثة، تعال بكرة يا غالي 🙏")
        return
    await update.message.chat.send_action("typing")
    system = SYSTEM_PUBLIC
    if is_owner(update) and load_cv():
        system += "\n\n(المستخدم هو مالك البوت) ملخص سيرته:\n" + load_cv()
    try:
        response = await client.messages.create(
            model=MODEL, max_tokens=1000, system=system,
            messages=[{"role": "user", "content": update.message.text}])
    except Exception:
        await update.message.reply_text("صار خطأ مؤقت، جرب بعد شوي 🙏")
        return
    reply = get_text(response) or "ما فهمت، جرب مرة ثانية 🙏"
    await update.message.reply_text(reply[:4000])


async def receive_cv(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        await update.message.reply_text(
            "رفع السيرة الذاتية قيد التطوير 🚧 حالياً جرب /jobs")
        return
    doc = update.message.document
    if doc.mime_type != "application/pdf":
        await update.message.reply_text("أرسل السيرة بصيغة PDF 📄")
        return
    await update.message.reply_text("استلمت السيرة 📄 لحظة أقراها...")
    file = await doc.get_file()
    data = await file.download_as_bytearray()
    pdf64 = base64.standard_b64encode(bytes(data)).decode()
    response = await client.messages.create(
        model=MODEL, max_tokens=2000, system=SYSTEM_PUBLIC,
        messages=[{"role": "user", "content": [
            {"type": "document", "source": {"type": "base64",
                                            "media_type": "application/pdf", "data": pdf64}},
            {"type": "text", "text": "لخص هذي السيرة الذاتية: الخبرات، المهارات، الشهادات، وأنسب المسميات الوظيفية."}
        ]}])
    summary = get_text(response) or "ما قدرت أطلع ملخص، جرب مرة ثانية 🙏"
    with open(CV_FILE, "w", encoding="utf-8") as f:
        f.write(summary)
    await update.message.reply_text(summary[:4000])


def main():
    if not TOKEN or not CLAUDE_KEY:
        raise SystemExit("ناقص TELEGRAM_TOKEN أو ANTHROPIC_API_KEY في ملف .env")
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", start))
    app.add_handler(CommandHandler("id", my_id))
    app.add_handler(CommandHandler("jobs", jobs))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))
    app.add_handler(MessageHandler(filters.Document.ALL, receive_cv))
    print("Big Papa Jobs شغال... ✅")
    app.run_polling()


if __name__ == "__main__":
    main()
