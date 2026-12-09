# Telegram AI Job Bot | بوت وظائف بالذكاء الاصطناعي

🇸🇦 **مشروع سعودي، دعماً لرؤية 2030 وتمكين الكفاءات السعودية.**
بوت على تيليقرام بعقل Claude يساعد الباحثين عن عمل في السعودية، ويكلّمهم بلهجة حجازية قريبة من القلب.

> 🚧 **الحالة: قيد التطوير (تجريبي).** النسخة الحالية v0.2.

## ✅ الموجود الآن (v0.2)
- `/jobs <المسمى> في <المدينة>` مثل: `/jobs مشرف ألياف في جدة`
  - أفضل 5 نتائج من البحث في الإنترنت (DuckDuckGo).
  - أزرار تفتح البحث جاهزاً في **لينكدان** و**بيت.كوم** و**جدارات**.
  - الروابط تُبنى بالكود؛ **لا يتم سحب (scraping) أي بيانات** من المنصات.
- محادثة مع Claude (موديل Haiku) بلهجة حجازية، مع توجيه المستخدم لأمر `/jobs`.
- حد يومي لكل مستخدم لحماية التكلفة.
- رفع السيرة الذاتية (PDF) واستخراج المسمى والمدينة والمهارات منها، **بموافقة المستخدم (`/agree`)**، وتُعالج في الذاكرة ولا تُحفظ (انظر `PRIVACY.md`). الميزة **مغلقة افتراضياً** (`PUBLIC_CV_UPLOAD=0`) لحين مراجعة الخصوصية.

## 🛣️ القادم
- فتح رفع السيرة للعموم بعد المراجعة النظامية للخصوصية (نظام حماية البيانات الشخصية).
- تشغيل على سيرفر 24 ساعة.

## ⚙️ التشغيل
```bash
pip install -r requirements.txt
cp .env.example .env   # ثم ضع مفاتيحك في .env
python bot.py
```
- **لا ترفع ملف `.env` أبداً** (موجود في `.gitignore`).
- لتعرف رقم حسابك أرسل `/id` للبوت، وضعه في `OWNER_TELEGRAM_ID`.

## 🧰 التقنيات
Python • Prompt Engineering • Claude API (Anthropic) • python-telegram-bot • DuckDuckGo Search (`ddgs`)

---

## English

A Saudi-built Telegram bot powered by Claude and Python that helps job seekers in Saudi Arabia, replying in Hijazi Arabic.

> 🚧 **Status: under development (experimental), v0.2.**

**What works now**
- `/jobs <title> in <city>` returns the top 5 web results plus one-tap buttons that open the same search on LinkedIn, Bayt.com and Jadarat. Links are built in code; the bot does **not** scrape any platform.
- Chat with Claude (Haiku) using a structured system prompt that points users to `/jobs`.
- Per-user daily limits to control API cost.
- CV (PDF) upload with consent (`/agree`): extracts title, city and skills in memory, nothing stored. **Off by default** (`PUBLIC_CV_UPLOAD=0`) until privacy review.

**Roadmap**
- Open CV upload to the public after privacy/legal review.
- 24/7 hosting.

**Run**
```bash
pip install -r requirements.txt
cp .env.example .env   # add your keys
python bot.py
```
Never commit `.env`.

**Built by** Ahmed Kaki, Jeddah.
