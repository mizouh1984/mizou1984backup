# mizou1984backup (v1.4.0) — E2Store Edition

إضافة احترافية متكاملة لأجهزة **Enigma2** متوافقة تماماً مع **Python 3.x** (OpenATV 7.x، OpenPLi 9، OpenBH 5.x، Pure2، Egami) و **Python 2.7**.

---

## المميزات الجديدة والحصرية (v1.4.0)

1. **توافق كامل مع Python 3 ومنع الشاشة الخضراء (Crash-Proof)**:
   - معالجة ترميز UTF-8 الصارمة في قراءة وكتابة ملفات الإعدادات، وفحص آمن لواجهات Enigma2 دون دوال قديمة مسببة للانهيار.
2. **نسخ آمن لقاعدة بيانات دليل البرامج (`epg.dat`)**:
   - تفريغ الذاكرة المؤقتة عبر `eEPGCache.getInstance().save()` قبل التقاط النسخة الذرية لتجنب تلف ملف `epg.dat`.
3. **ضغط تلقائي مزدوج (`tar.gz` / `zip`) مع حساب نسبة التوفير**:
   - عرض الحجم قبل الضغط وبعده ونسبة التوفير لحماية ذاكرة الرسيفر المحدودة.
4. **واجهات FHD (1920x1080) و WQHD / 4K (2560x1440) موحدة مع E2Store**:
   - شاشات واضحة ومرتبة بألوان موحدة مع E2Store وشريط تقدم حي + زر عرض سجل آخر عملية (`Logs`) لتشخيص المساحة والأخطاء.
5. **تعدد اللغات القياسي (`.po` / `.mo`)**:
   - دعم فوري للغات **العربية** و**الإنجليزية** و**الفرنسية** مع ملفات ترجمة مترجمة مسبقاً.
6. **اختيار مرن لمسار الحفظ + التحقق من المساحة قبل البدء**:
   - التبديل السريع بين `/media/hdd` و `/media/usb` و `/media/mmc` و `/tmp` مع فحص المساحة الحرة وصلاحية الكتابة تلقائياً.
7. **بطاقة مقارنة ومعلومات فورية لكل نسخة + إشعارات ذكية غير مزعجة**:
   - عند تحديد أي نسخة يظهر: تاريخ الإنشاء، إصدار الصورة، عدد القنوات المغطاة، والحجم قبل/بعد الضغط مع إشعارات TV منبثقة خفيفة.
8. **تكامل ذكي مع E2Store ومرايا jsDelivr CDN / GitHub**:
   - جلب التحديثات والملفات عبر **jsDelivr CDN** (`https://cdn.jsdelivr.net/gh/mizouh1984/mizou1984backup@main/`) مع احتياطي GitHub Raw.
9. **البند 10: التشفير بـ PIN والرفع السحابي الآمن (Cloudflare Worker + R2)**:
   - تشفير النسخة الاحتياطية محلياً عبر `openssl aes-256-cbc` باستخدام رمز PIN سري وإرسالها عبر POST إلى `https://e2store-vault-api.hamouzmizou1984.workers.dev` مع بصمة الجهاز `X-Device-ID` لحفظها في `backups/{device_id}/latest.enc` داخل Cloudflare R2 (**بدون تضمين أي GitHub Token في كود الإضافة**).
10. **الاستعادة السحابية 0H من E2Store على صورة خام**:
   - بعد تثبيت `mizouh1984/E2Store` فقط، اختر `mizou1984 Panel Settings & System Tools -> 0H. Restore from Cloud (Cloud Vault)` للعثور التلقائي على نسختك وفك تشفيرها بالـ PIN وإعادة تشغيل الواجهة.

---

## التثبيت السريع عبر Telnet / SSH

```sh
wget -q "--no-check-certificate" https://raw.githubusercontent.com/mizouh1984/mizou1984backup/main/install.sh -O - | /bin/sh
```

أو عبر ملف `.ipk`:

```sh
opkg install --force-reinstall --force-overwrite /tmp/enigma2-plugin-extensions-mizou1984backup_1.4.0_all.ipk
```
