"""Unified Adhkar service: Telegram bot + Facebook Messenger/Page in ONE
Render free web service, so a single keep-alive covers both and the
750 free instance-hours/month are spent once, not twice.

Routes:
  GET  / , /health   -> health (keep-alive target)
  GET  /webhook      -> Meta verification (fb_app)
  POST /webhook      -> Messenger events (fb_app)
  GET  /privacy      -> Privacy Policy (Arabic/English)
  GET  /terms        -> Terms of Service (Arabic/English)
  GET  /data-deletion-> Data Deletion instructions (Arabic/English)

Env: BOT_TOKEN (Telegram) + PAGE_ACCESS_TOKEN, VERIFY_TOKEN, APP_SECRET,
PAGE_ID, AUTO_POST=1 (Facebook). No secrets in code.
Start command on Render: python main.py
"""
import os
import threading
from http.server import ThreadingHTTPServer
import urllib.parse

import fb_app
import tg_app

CONTACT_EMAIL = "mansouri.ziane@univ-ouargla.dz"
UPDATED = "2026-12-12"


def _page(title_ar, title_en, body_ar, body_en):
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title_ar} | {title_en} — أذكار Adhkar</title>
<style>body{{font-family:system-ui,sans-serif;max-width:760px;margin:2rem auto;
padding:0 1rem;line-height:1.8;color:#14342b;background:#f7f5ee}}
h1{{font-size:1.5rem}}h2{{font-size:1.15rem;margin-top:1.6rem}}
.en{{direction:ltr;text-align:left;border-top:2px solid #c9a227;
margin-top:2.5rem;padding-top:1rem}}a{{color:#0b6e4f}}</style></head>
<body><h1>{title_ar} — أذكار Adhkar</h1>
<p>آخر تحديث: {UPDATED}</p>
{body_ar}
<div class="en" lang="en"><h1>{title_en} — Adhkar</h1>
<p>Last updated: {UPDATED}</p>
{body_en}
</div></body></html>"""


PRIVACY_HTML = _page(
    "سياسة الخصوصية", "Privacy Policy",
    f"""<h2>ما هي الخدمة؟</h2>
<p>«أذكار Adhkar» بوت على Messenger مرتبط بصفحة فيسبوك «أذكار Adhkar»،
يرد على رسائلك بأذكار وأدعية من القرآن والسنة، وينشر أذكاراً على الصفحة.</p>
<h2>ما البيانات التي نعالجها؟</h2>
<ul>
<li>معرّفك داخل الصفحة (PSID) الذي ترسله Meta مع كل رسالة، حتى نعرف لمن نرد.</li>
<li>نص الرسالة أو الزر الذي ضغطته (مثل كلمة «ذكر» أو اختيار تصنيف)،
حتى نختار الرد المناسب.</li>
<li>إذا فعّلت «ضبط الإرسال» بنفسك: إعداد الإرسال التلقائي الذي اخترته
ووقت آخر تفاعل وآخر إرسال، حتى نرسل لك في الوقت الذي طلبته فقط.</li>
</ul>
<h2>كيف نستعملها؟</h2>
<p>فقط للرد عليك بالذكر أو التصنيف الذي طلبته داخل محادثة Messenger،
ولإرسال الأذكار تلقائياً في الأوقات التي اخترتها بنفسك من «ضبط الإرسال»
(وذلك فقط خلال 24 ساعة من آخر رسالة منك، حسب سياسة Messenger).
لا نبيع بياناتك، ولا نستعملها للإعلانات أو بناء ملفات تعريف،
ولا نشاركها مع أي طرف ثالث للتسويق.</p>
<h2>الحفظ</h2>
<p>لا يحفظ البوت نص رسائلك. يحفظ فقط معرّفك داخل الصفحة (PSID) مع
إعداد الإرسال الذي اخترته ووقت آخر تفاعل/إرسال، في قاعدة بيانات
الخادم، حتى يعمل الإرسال التلقائي الذي طلبته. يمكنك إيقافه في أي وقت
من زر «إيقاف الإرسال». قد تحتفظ شركة الاستضافة بسجلات تقنية عامة
للخادم لأغراض التشغيل والأمان، وتُحذف دورياً.</p>
<h2>حقوقك والحذف</h2>
<p>يمكنك طلب حذف أي بيانات تخصك أو الاستفسار عنها بمراسلتنا على
<a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>،
أو باتباع تعليمات <a href="/data-deletion">حذف البيانات</a>.
يمكنك أيضاً إيقاف استعمال البوت في أي وقت بحذف المحادثة أو حظر الصفحة.</p>
<h2>التواصل</h2>
<p>لأي سؤال عن الخصوصية: <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></p>""",
    f"""<h2>What is this service?</h2>
<p>"Adhkar" is a Messenger bot connected to the Facebook Page
"أذكار Adhkar". It replies to your messages with remembrances (adhkar)
and supplications from the Qur'an and Sunnah, and posts adhkar on the Page.</p>
<h2>What data do we process?</h2>
<ul>
<li>Your Page-scoped ID (PSID) sent by Meta with each message, so we know
where to send the reply.</li>
<li>The text of your message or the button you tapped (for example the
word "ذكر" / dhikr, or a category choice), so we can choose the right reply.</li>
<li>If you enable "ضبط الإرسال" (auto-send settings) yourself: the
schedule you chose and the times of your last interaction and last
auto-send, so we send only at the times you requested.</li>
</ul>
<h2>How do we use it?</h2>
<p>Only to reply to you inside Messenger with the dhikr or category you
requested, and to auto-send adhkar at the times you chose yourself in
the settings (only within 24 hours of your last message, per Messenger
policy). We do not sell your data, do not use it for advertising or
profiling, and do not share it with third parties for marketing.</p>
<h2>Retention</h2>
<p>The bot does not store the text of your messages. It stores only
your PSID together with the auto-send schedule you chose and your last
interaction/send times, in the server database, so the auto-send you
requested can work. You can stop it at any time with the pause button.
The hosting provider may keep general technical server logs for
operation and security, deleted periodically.</p>
<h2>Your rights and deletion</h2>
<p>You can request deletion of any data about you, or ask about it, by
emailing <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>,
or by following the <a href="/data-deletion">data deletion instructions</a>.
You can also stop using the bot at any time by deleting the conversation
or blocking the Page.</p>
<h2>Contact</h2>
<p>Privacy questions: <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></p>""")

TERMS_HTML = _page(
    "شروط الاستخدام", "Terms of Service",
    f"""<h2>الخدمة</h2>
<p>«أذكار Adhkar» خدمة مجانية ترسل أذكاراً وأدعية عبر Messenger وتنشرها
على صفحة فيسبوك. استعمالك للبوت يعني قبولك لهذه الشروط.</p>
<h2>الاستعمال المقبول</h2>
<ul>
<li>استعمل البوت لطلب الأذكار والتصنيفات فقط.</li>
<li>لا ترسل محتوى مسيئاً أو غير قانوني، ولا تحاول تعطيل الخدمة أو إساءة استعمالها.</li>
</ul>
<h2>المحتوى</h2>
<p>الأذكار مأخوذة من القرآن والسنة مع ذكر المصدر وعدد التكرار حيث أمكن.
المحتوى للتذكير والعبادة، وليس فتوى شرعية ملزمة؛ وللأسئلة الشرعية
الخاصة راجع أهل العلم.</p>
<h2>التوفر والمسؤولية</h2>
<p>الخدمة مقدمة «كما هي» دون ضمان للتوفر الدائم؛ قد تتوقف مؤقتاً للصيانة
أو لأسباب تقنية. لا نتحمل مسؤولية أي ضرر ناتج عن انقطاع الخدمة.</p>
<h2>الخصوصية</h2>
<p>معالجة البيانات موضحة في <a href="/privacy">سياسة الخصوصية</a>.</p>
<h2>التواصل</h2>
<p><a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></p>""",
    f"""<h2>The service</h2>
<p>"Adhkar" is a free service that sends remembrances and supplications
via Messenger and posts them on a Facebook Page. Using the bot means you
accept these terms.</p>
<h2>Acceptable use</h2>
<ul>
<li>Use the bot only to request adhkar and categories.</li>
<li>Do not send abusive or unlawful content, and do not try to disrupt
or abuse the service.</li>
</ul>
<h2>Content</h2>
<p>The adhkar are taken from the Qur'an and Sunnah, with source and
repetition count where possible. The content is for remembrance and
worship, not a binding religious ruling; for personal religious
questions, consult qualified scholars.</p>
<h2>Availability and liability</h2>
<p>The service is provided "as is" with no guarantee of constant
availability; it may pause for maintenance or technical reasons. We are
not liable for any harm resulting from service interruption.</p>
<h2>Privacy</h2>
<p>Data processing is described in the <a href="/privacy">Privacy Policy</a>.</p>
<h2>Contact</h2>
<p><a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></p>""")

DATA_DELETION_HTML = _page(
    "تعليمات حذف البيانات", "Data Deletion Instructions",
    f"""<h2>كيف تطلب حذف بياناتك؟</h2>
<p>يحفظ بوت «أذكار Adhkar» فقط معرّفك داخل الصفحة (PSID) وإعداد
الإرسال التلقائي الذي اخترته وأوقات آخر تفاعل/إرسال، ولا يحفظ نص
رسائلك. لطلب حذف هذه البيانات اتبع الخطوات التالية:</p>
<ol>
<li>أرسل بريداً إلى <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>
بعنوان «طلب حذف بيانات أذكار».</li>
<li>اذكر اسم حسابك على فيسبوك الذي راسلت به الصفحة، حتى نتحقق من الطلب.</li>
<li>سنؤكد لك بالبريد إتمام الحذف خلال 30 يوماً كحد أقصى.</li>
</ol>
<h2>إيقاف الاستعمال فوراً</h2>
<p>يمكنك حذف محادثة Messenger مع الصفحة أو حظر الصفحة في أي وقت،
وعندها لن يصلك أي رد من البوت.</p>""",
    f"""<h2>How to request deletion of your data</h2>
<p>The "Adhkar" bot stores only your Page-scoped ID (PSID), the
auto-send schedule you chose, and your last interaction/send times; it
does not store the text of your messages. To request deletion of this
data, follow these steps:</p>
<ol>
<li>Email <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>
with the subject "Adhkar data deletion request".</li>
<li>Include the name of the Facebook account you used to message the
Page, so we can verify the request.</li>
<li>We will confirm deletion by email within 30 days at most.</li>
</ol>
<h2>Stop using the bot immediately</h2>
<p>You can delete the Messenger conversation with the Page or block the
Page at any time, and the bot will no longer reply to you.</p>""")

PAGES = {
    "/privacy": PRIVACY_HTML,
    "/terms": TERMS_HTML,
    "/data-deletion": DATA_DELETION_HTML,
}


class Handler(fb_app.Handler):
    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path in ("/", "/health"):
            self._reply(200, "أذكار | Adhkar unified (Telegram + Facebook) OK")
        elif path in PAGES:
            self._reply_html(200, PAGES[path])
        else:
            super().do_GET()

    def _reply_html(self, code, html):
        body = html.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def start_server():
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"unified adhkar listening on {port}", flush=True)
    return server


def main():
    token = os.environ.get("BOT_TOKEN", "")
    if not token:
        raise SystemExit("BOT_TOKEN env var is required")
    try:
        extracted = tg_app.ensure_assets()
        if extracted:
            print(f"extracted {extracted} embedded asset(s)", flush=True)
    except Exception as e:
        print("asset extraction failed:", type(e).__name__, flush=True)
    if fb_app.PAGE_ACCESS_TOKEN:
        threading.Thread(
            target=fb_app.MessengerScheduler().run_forever,
            daemon=True).start()
        print("messenger auto-send scheduler on "
              "(opt-in, 24h window only)", flush=True)
    if fb_app.AUTO_POST and fb_app.PAGE_ID and fb_app.PAGE_ACCESS_TOKEN:
        threading.Thread(target=fb_app.PagePoster().run_forever,
                         daemon=True).start()
        print("facebook page auto-poster on", flush=True)
    else:
        print("facebook auto-poster off (AUTO_POST/PAGE_ID/token missing)",
              flush=True)
    start_server()
    tg_app.Bot(token).run()  # blocks: Telegram polling + scheduler


if __name__ == "__main__":
    main()
