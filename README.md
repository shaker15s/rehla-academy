# أكاديمية رحلة (Rehla Academy)

منصة كورسات برمجة بسيطة مبنية بـ Django. الطالب يسجل حساب، ويشتري الكورس عن طريق Stripe، وبعد الدفع يقدر يشوف فيديو الكورس ويكتب تعليقات ويرد على التعليقات. وفيه كمان مدونة فيها مقالات.

الموقع بيدعم العربي والإنجليزي.

## المميزات

- تسجيل حساب وتسجيل دخول وخروج.
- قائمة كورسات وصفحة لكل كورس.
- الدفع عن طريق Stripe Checkout، وتأكيد الدفع بالـ Webhook.
- فيديو الكورس محمي: محدش يقدر يفتحه غير اللي اشترى الكورس أو الأدمن، حتى لو معاه الرابط.
- تعليقات وردود للي اشترى الكورس بس.
- مدونة.
- لوحة تحكم Django Admin لإدارة الكورسات والمقالات والمدفوعات.

## التقنيات المستخدمة

- Python 3.12+
- Django 6
- SQLite محليًا، وPostgreSQL في الـ production
- Stripe
- HTML وCSS وشوية JavaScript بسيطة

## تقسيم المشروع

| التطبيق | وظيفته |
|---|---|
| `accounts` | التسجيل وتسجيل الدخول |
| `courses` | الكورسات والاشتراكات والتعليقات وحماية الفيديو |
| `payments` | الدفع بـ Stripe والـ Webhook |
| `blog` | المقالات |

## تشغيل المشروع

1. حمّل المشروع واعمل virtual environment:

```bash
git clone <repo-url>
cd rehla-academy
python -m venv .venv
```

2. فعّل الـ environment:

```bash
# Windows
.venv\Scripts\activate
# Mac / Linux
source .venv/bin/activate
```

3. نزّل المكتبات:

```bash
pip install -r requirements.txt
```

4. اعمل ملف `.env` من الملف المثال، وحط فيه قيمك:

```bash
cp .env.example .env
```

لازم تحط `SECRET_KEY`، والمشروع مش هيشتغل من غيره. تقدر تعمل واحد بالأمر ده:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

5. اعمل الداتابيز وحساب أدمن:

```bash
python manage.py migrate
python manage.py createsuperuser
```

6. شغّل السيرفر:

```bash
python manage.py runserver
```

وافتح `http://127.0.0.1:8000`.

## متغيرات البيئة

| المتغير | الشرح |
|---|---|
| `SECRET_KEY` | مفتاح Django السري (إجباري) |
| `DEBUG` | `True` وإنت بتطور، و`False` في الـ production |
| `ALLOWED_HOSTS` | الدومينات المسموحة، بينها فاصلة |
| `REHLA_ACADEMY_DB_DATABASE_URL` | رابط PostgreSQL. لو فاضي، المشروع هيستخدم SQLite |
| `STRIPE_PUBLIC_KEY` | المفتاح العام من Stripe |
| `STRIPE_SECRET_KEY` | المفتاح السري من Stripe |
| `STRIPE_WEBHOOK_SECRET` | سر الـ Webhook |
| `STRIPE_CURRENCY` | العملة، والافتراضي `usd` |

## إعداد Stripe

1. اعمل حساب على [Stripe](https://dashboard.stripe.com) وخليه على **Test mode**.
2. هات المفاتيح من صفحة API keys وحطها في `.env`.
3. علشان تجرب الـ Webhook على جهازك، نزّل [Stripe CLI](https://docs.stripe.com/stripe-cli) وشغّل:

```bash
stripe login
stripe listen --forward-to localhost:8000/payments/webhook/
```

هيطلعلك `whsec_...`، حطه في `STRIPE_WEBHOOK_SECRET`.

4. في الـ production، ضيف Webhook من لوحة Stripe على الرابط `https://<your-domain>/payments/webhook/`، واختار الأحداث دي:
   - `checkout.session.completed`
   - `checkout.session.expired`
   - `checkout.session.async_payment_failed`

5. علشان تجرب الدفع، استخدم كارت الاختبار `4242 4242 4242 4242` بأي تاريخ قدام وأي CVC.

### إزاي الدفع بيشتغل

1. الطالب يدوس "شراء" ← بيتعمل `Payment` بحالة `pending`، ويتحول على صفحة Stripe.
2. بعد الدفع، Stripe يرجعه على صفحة النجاح. الصفحة دي بتسأل Stripe عن حالة الدفع الحقيقية، ومش بتصدق الرابط لوحده.
3. لو الدفع اتأكد، `Payment.mark_as_paid()` بتغيّر الحالة لـ `paid` وبتعمل `Enrollment` في نفس الـ transaction.
4. الـ Webhook بيعمل نفس الخطوة، علشان لو الطالب قفل المتصفح قبل ما يرجع للموقع، الكورس يتفتح برضه.

## البيانات التجريبية

علشان تضيف 6 كورسات و6 مقالات تجريبية بالصور والفيديوهات:

```bash
python manage.py seed_data
```

لو شغّلت الأمر أكتر من مرة، مش هيكرر البيانات، هيحدّثها بس. البيانات نفسها موجودة في `courses/management/commands/seed_data.json`.

## تشغيل الاختبارات

```bash
python manage.py test
```

الاختبارات بتغطي:
- مين يقدر يشوف الكورس والفيديو (زائر، طالب ما اشتراش، طالب اشترى، أدمن).
- إن رابط الفيديو المباشر مش شغال غير للي اشترى.
- التعليقات والردود.
- إن الكورس ما يتفتحش لو الدفع فشل أو لسه ما اتأكدش.
- الـ Webhook.

## الترجمة

ملفات الترجمة العربية موجودة في `locale/ar/LC_MESSAGES/`. بعد ما تعدّل في `django.po`، لازم تعمل compile:

```bash
python manage.py compilemessages
```

(الأمر ده محتاج تكون منزّل GNU gettext.)
