"""
Saudi Jobs Assistant - Telegram AI Job Bot (v0.2, تجريبي)
بوت تيليقرام يساعد الباحثين عن عمل في السعودية:
  /jobs  -> نتائج بحث من الإنترنت + أزرار لينكدان وبيت وجدارات
  محادثة -> مساعد بعقل Claude بلهجة حجازية
"""
import asyncio
import base64
import datetime
import json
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
PUBLIC_CV = (os.environ.get("PUBLIC_CV_UPLOAD") or "0") == "1"  # رفع السيرة للعموم (مغلق افتراضياً)
CV_LIMIT = int(os.environ.get("DAILY_CV_LIMIT") or 3)            # سير لكل مستخدم يومياً
MAX_PDF_BYTES = 5 * 1024 * 1024                                  # الحد الأقصى لحجم الملف
consented = set()  # من وافقوا على إشعار الخصوصية (في الذاكرة فقط، تتصفر عند إعادة التشغيل)

LIMIT_MSG = ("شكراً لتفاعلك يا غالي 🤍\n"
             "انتهى رصيد تجربتك لليوم، وتركنا الفرصة لمتابعين ثانيين يجربون البوت معنا.\n"
             "البوت لسه تجريبي، وبإذن الله بيصدر بشكل احترافي ونهائي قريب 🇸🇦\n"
             "تعال بكرة وكمّل معنا 🙏")

PRIVACY_TEXT = """🔐 إشعار الخصوصية

عند رفع سيرتك الذاتية:
• تُقرأ داخل ذاكرة البوت فقط لاستخراج: المسمى الوظيفي، المدينة، والمهارات.
• لا تُحفظ السيرة ولا نتيجة تحليلها في أي ملف أو قاعدة بيانات، وتُمسح فور الانتهاء.
• لا تُكتب محتويات السيرة في سجلات البوت.
• لأجل القراءة، تُرسل السيرة إلى خدمة Claude (شركة Anthropic)، وهي جهة خارجية.
• تيليقرام نفسه يحتفظ بالملف في محادثتك مع البوت، وتقدر تحذفه من عندك.
• لا ترسل سيرة فيها أرقام هوية أو بيانات بنكية.
• احذر من أي إعلان وظيفة يطلب منك مالاً.

للموافقة اكتب /agree ثم أرسل سيرتك PDF.
لسحب موافقتك اكتب /delete."""

CV_EXTRACT_PROMPT = (
    "اقرأ هذي السيرة الذاتية وأرجع JSON فقط، بدون أي شرح وبدون أي نص قبله أو بعده، بهذا الشكل:\n"
    '{"title": "أنسب مسمى وظيفي واحد", "city": "مدينة السكن إن وُجدت وإلا نص فاضي", '
    '"skills": ["حتى 8 مهارات رئيسية"]}\n'
    "لا تنقل أي بيانات شخصية (الاسم، الجوال، الهوية، البريد، العنوان).")

SYSTEM_PUBLIC = """أنت مساعد الوظائف السعودي، مساعد ذكي يساعد الباحثين عن عمل في السعودية.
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
        "أنا مساعد الوظائف السعودي، أساعدك تدور على وظايف في السعودية 🇸🇦\n\n"
        "جرب:\n/jobs مشرف ألياف في جدة\n/jobs data analyst in Riyadh\n\n"
        "أو اسألني أي سؤال عن البحث عن عمل 💼\n"
        "🚧 البوت تجريبي وقيد التطوير.")


async def my_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"رقم حسابك: {update.effective_user.id}")


def parse_cv_json(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except Exception:
        return None
    title = str(d.get("title", "")).strip()[:80]
    city = str(d.get("city", "")).strip()[:40]
    skills = [str(s).strip()[:40] for s in (d.get("skills") or [])][:8]
    if not title:
        return None
    return {"title": title, "city": city, "skills": skills}


async def send_job_results(message, kw, city):
    await message.chat.send_action("typing")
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
    await message.reply_text("\n".join(lines)[:4000], reply_markup=keyboard)


async def jobs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "اكتب المسمى والمدينة بعد الأمر، مثل:\n"
            "/jobs مشرف ألياف في جدة\n/jobs data analyst in Riyadh")
        return
    if not allowed(update.effective_user.id, "jobs", JOBS_LIMIT):
        await update.message.reply_text(LIMIT_MSG)
        return
    kw, city = parse_query(context.args)
    await send_job_results(update.message, kw, city)


async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update.effective_user.id, "chat", CHAT_LIMIT):
        await update.message.reply_text(LIMIT_MSG)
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


async def privacy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(PRIVACY_TEXT)


async def agree(update: Update, context: ContextTypes.DEFAULT_TYPE):
    consented.add(update.effective_user.id)
    await update.message.reply_text("تمام، وافقت ✅ الحين أرسل سيرتك بصيغة PDF.")


async def delete_me(update: Update, context: ContextTypes.DEFAULT_TYPE):
    consented.discard(update.effective_user.id)
    await update.message.reply_text(
        "ما عندنا أي شي محفوظ عنك ✅ سحبت موافقتك. "
        "وتقدر تحذف ملفك من محادثتك مع البوت من عندك.")


async def handle_public_cv(update: Update):
    """قراءة السيرة في الذاكرة فقط: لا حفظ، لا سجلات."""
    uid = update.effective_user.id
    doc = update.message.document
    if uid not in consented:
        await update.message.reply_text(PRIVACY_TEXT)
        return
    if doc.mime_type != "application/pdf":
        await update.message.reply_text("أرسل السيرة بصيغة PDF 📄")
        return
    if doc.file_size and doc.file_size > MAX_PDF_BYTES:
        await update.message.reply_text("الملف كبير، الحد الأقصى 5 ميجا 📄")
        return
    if not allowed(uid, "cv", CV_LIMIT):
        await update.message.reply_text(LIMIT_MSG)
        return
    await update.message.reply_text("استلمت سيرتك 📄 أقراها وبمسحها بعد القراءة...")
    info = None
    data = pdf64 = None
    try:
        file = await doc.get_file()
        data = await file.download_as_bytearray()
        pdf64 = base64.standard_b64encode(bytes(data)).decode()
        response = await client.messages.create(
            model=MODEL, max_tokens=500, system=SYSTEM_PUBLIC,
            messages=[{"role": "user", "content": [
                {"type": "document", "source": {"type": "base64",
                                                "media_type": "application/pdf", "data": pdf64}},
                {"type": "text", "text": CV_EXTRACT_PROMPT}]}])
        info = parse_cv_json(get_text(response))
    except Exception:
        info = None
    finally:
        data = pdf64 = None  # نمسح السيرة من الذاكرة
    if not info:
        await update.message.reply_text(
            "ما قدرت أقرأ السيرة 🙏 تأكد إنها PDF نصي (مو صورة ممسوحة) وجرب مرة ثانية.")
        return
    skills = "، ".join(info["skills"]) if info["skills"] else "—"
    await update.message.reply_text(
        f"قريت سيرتك وانمسحت من ذاكرة البوت ✅\n"
        f"المسمى المقترح: {info['title']}\n"
        f"المدينة: {info['city'] or 'غير محددة'}\n"
        f"المهارات: {skills}\n\nهذي نتائج البحث لك 👇")
    await send_job_results(update.message, info["title"], info["city"])


async def receive_cv(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if PUBLIC_CV:
        await handle_public_cv(update)
        return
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
    app.add_handler(CommandHandler("privacy", privacy))
    app.add_handler(CommandHandler("agree", agree))
    app.add_handler(CommandHandler("delete", delete_me))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))
    app.add_handler(MessageHandler(filters.Document.ALL, receive_cv))
    print("مساعد الوظائف السعودي شغال... ✅")
    app.run_polling()


if __name__ == "__main__":
    main()
