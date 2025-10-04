# Telegram Barber Booking Bot

مشروع بوت تيليغرام لحجز مواعيد عند الحلاق — كامل بالملفات والكود جاهز للتشغيل.

## تشغيل محلي سريع:

1. أنشئ ملف `.env` باستخدام المحتويات الموجودة في `.env.example` وضع `TELEGRAM_TOKEN` و `ADMIN_PASSWORD`.
2. ثبّت المتطلبات:

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

3. شغّل البوت:

```bash
python bot.py
```

# أو داخل Docker

`Dockerfile` مبسط متاح (يمكنك البناء وتشغيله). البوت يعمل عبر Polling لذلك مناسب للتطوير المحلي. لتحويله إلى Webhook قم بتعديل الكود لاستخدام webhook وادخال عنوان HTTPS صالح.
