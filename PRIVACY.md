# سياسة الخصوصية | Privacy

🔐 **عند رفع سيرتك الذاتية للبوت:**
- تُقرأ داخل ذاكرة البوت فقط لاستخراج: المسمى الوظيفي، المدينة، والمهارات.
- **لا تُحفظ** السيرة ولا نتيجة تحليلها في أي ملف أو قاعدة بيانات، وتُمسح فور الانتهاء.
- لا تُكتب محتويات السيرة في سجلات البوت.
- لأجل القراءة، تُرسل السيرة إلى خدمة Claude (Anthropic)، وهي جهة خارجية.
- تيليقرام نفسه يحتفظ بالملف في محادثتك مع البوت، ويمكنك حذفه من عندك.
- لا ترسل سيرة فيها أرقام هوية أو بيانات بنكية.
- لسحب موافقتك أرسل `/delete`، ولقراءة الإشعار أرسل `/privacy`.

> الميزة مغلقة افتراضياً (`PUBLIC_CV_UPLOAD=0`) ولا تُفتح للعموم إلا بعد مراجعة الخصوصية والجانب النظامي.

**English:** CVs are processed in memory only to extract job title, city and skills, are never stored or logged, and are sent to Anthropic's Claude API for reading. Telegram keeps the file in your chat. `/delete` withdraws consent. The feature is OFF by default until legal/privacy review.
