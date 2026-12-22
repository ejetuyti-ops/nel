# نقطة

واجهة عربية RTL وخلفية Flask لتسجيل الحسابات باستخدام SQL Server.

## المتطلبات

- Python 3.11 أو أحدث.
- SQL Server مع ODBC Driver 18 for SQL Server.
- تنفيذ `users.sql` مرة واحدة لإنشاء قاعدة `Noqta` وجدول `dbo.Users`.

## التشغيل المحلي

أنشئ بيئة افتراضية وثبّت الحزم:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

اضبط الإعدادات في جلسة PowerShell نفسها، مستخدمًا سلسلة اتصال SQL Server المناسبة لبيئتك:

```powershell
$env:NOQTA_SECRET_KEY = "<random-secret-at-least-32-characters>"
$env:NOQTA_SQLSERVER_CONNECTION_STRING = "Driver={ODBC Driver 18 for SQL Server};Server=localhost;Database=Noqta;Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=yes"
$env:NOQTA_COOKIE_SECURE = "0"
py web.py
```

افتح `http://127.0.0.1:5000`. تعطيل `Secure` للكوكيز مخصص للتطوير المحلي عبر HTTP فقط؛ استخدم HTTPS واضبط `NOQTA_COOKIE_SECURE=1` في النشر. لا تضع كلمات المرور أو أسرار الاتصال في المستودع.

في الإنتاج، اضبط `NOQTA_COOKIE_SECURE=1` و`NOQTA_PUBLIC_ORIGIN=https://your-domain.example`، ثم شغّل `waitress-serve --listen=127.0.0.1:5000 web:app` خلف وكيل HTTPS موثوق. قيّد اتصالات SQL Server، واستخدم شهادة موثوقة بدل `TrustServerCertificate=yes`، وفعّل تحديد معدل طلبات تسجيل الدخول والتسجيل في الوكيل. لا تستخدم خادم Flask التطويري على الإنترنت العام.

## الملفات

- `index.html`, `styles.css`, `auth.css`, `script.js`: الواجهة.
- `web.py`: واجهة Flask للحسابات وتقديم ملفات الواجهة المسموح بها.
- `users.sql`: مخطط SQL Server.
- `.gitignore`: يستثني المفاتيح والشهادات والأسرار المحلية.
