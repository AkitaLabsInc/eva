<p align="center">
  <a href="assets/eva-logo.png"><img src="apps/desktop/public/eva.png" alt="Eva" width="160" height="160"></a>
</p>

<h1 align="center">Eva</h1>

<p align="center"><a href="https://akitalabsinc.github.io/eva/">ایوا کا تعارف</a></p>

<p align="center">
  <strong>Linux، FreeBSD اور NetBSD کے لیے اپنے میزبان پر چلنے والا ایجنٹ</strong>
</p>

<p align="center" dir="ltr"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.zh-CN.md">简体中文</a> · <strong>اردو</strong></p>

Eva آپ کے کمپیوٹر پر کمانڈ چلاتی ہے، فائلیں سنبھالتی ہے اور کاموں کا شیڈول بناتی ہے۔ ٹرمینل، ویب ایپ، ڈیسک ٹاپ اور پیغام رسانی کے گیٹ وے میں ایک ہی پروفائل استعمال ہوتا ہے۔

سیٹ اپ میں پہلا انتخاب **OpenRouter** اور دوسرا **مقامی Ollama** ہے۔ OpenRouter ماڈل کی درخواستیں بیرونی سروس کو بھیجتا ہے۔ اپنے کمپیوٹر پر ماڈل چلانے کے لیے Ollama منتخب کریں۔

**Eva Market → Plugins** میں عنوان یا اصل شناخت سے تلاش کریں۔ تنصیب سے پہلے مصنف، ماخذ اور ورژن کی جانچ کریں۔

## نئی سہولتیں

- **[میزبان کی نگرانی](apps/docs/content/en/reference/cli-commands.md#eva-host)**۔ `eva host` سے زیادہ وسائل استعمال کرنے والے عمل، حالیہ لاگ اور نظام میں تبدیلیاں دیکھیں۔ `eva host monitor` موجودہ حالت ریکارڈ کرتی ہے۔ EvaOS پر `eva host check` سے سروسز کی حالت اور `eva host history` سے پچھلے واقعات دیکھیں۔
- **[Eva Swarm](apps/docs/content/en/user-guide/messaging/a2a.md)**۔ A2A کے ذریعے مختلف کمپیوٹروں کے ایجنٹوں کو جوڑیں۔ `eva a2a status` سے دستیاب ایجنٹ اور محفوظ منصوبے دیکھیں۔ ہر ایجنٹ کو اس کی صلاحیت کے مطابق کام دیں اور رکاوٹ کے بعد مکمل مراحل دہرائے بغیر منصوبہ جاری رکھیں۔
- **[آواز](apps/docs/content/en/user-guide/features/voice-mode.md#desktop-voice-on-a-slow-connection)**۔ نیٹ ورک میں تاخیر ہو تو Eva پلے بیک کے لیے بفر کو ڈھالتی ہے۔ موافق ریموٹ گیٹ وے Opus استعمال کر سکتے ہیں۔ ہر پروفائل کی ریکارڈنگ الگ محفوظ ہوتی ہے۔
- **[ریموٹ اسکرین](apps/docs/content/en/user-guide/desktop.md#bot-screen-on-a-slow-connection)**۔ گفتگو کے دوران تصویر کا معیار خود بخود بدلتا ہے۔ دونوں طرف سہولت موجود ہو تو H.264 استعمال ہو سکتا ہے۔
- **[فائلوں کی منتقلی](apps/docs/content/en/user-guide/desktop.md#downloading-large-files-and-backups)**۔ ڈیسک ٹاپ ایپ ڈاؤن لوڈ کا صرف متاثرہ حصہ دوبارہ لے سکتی ہے۔ موافق گیٹ وے بیک اپ کے ہر حصے کی تصدیق اور Zstandard سے کمپریشن کر سکتے ہیں۔
- **FreeBSD اور NetBSD**۔ ہر پروفائل کی الگ `rc.d` سروس بن سکتی ہے۔ پروفائل کا مالک اس کی حالت دیکھ سکتا ہے۔ BSD پر `eva desktop` براؤزر میں کام کی جگہ کھولتا ہے۔

## تنصیب

**موجودہ پروفائل محفوظ رکھیں** نئی تنصیب سے پہلے گیٹ وے روکیں، مکمل بیک اپ بنائیں اور موجودہ ڈیٹا ڈائریکٹری محفوظ رکھیں۔ [منتقلی کی رہنمائی](apps/docs/content/en/getting-started/migrate-from-hermes.md) دیکھیں۔

- **ریموٹ سرور**۔ اپنے کمپیوٹر سے [SSH کے ذریعے تنصیب کا منصوبہ](apps/docs/content/en/getting-started/installation.md#remote-vps-over-ssh) دیکھیں۔ `scripts/vps_install.sh --dry-run user@host` سرور سے جڑ کر ضروریات کی جانچ کرتی ہے اور کچھ نصب نہیں کرتی۔
- **EvaOS**۔ پہلے [USB ڈرائیو سے NetBSD نصب کریں](apps/docs/content/en/guides/evaos.md#install-from-a-usb-drive)، پھر [اسی مشین پر EvaOS ترتیب دیں](apps/docs/content/en/guides/evaos.md#provision-an-installed-netbsd-host)۔ اگر NetBSD پہلے سے نصب ہے تو SSH کے ذریعے root کی حیثیت سے `--evaos` بھی استعمال کر سکتے ہیں۔
- **FreeBSD، NetBSD اور Adamantium**۔ [تنصیب کی ہدایات](apps/docs/content/en/getting-started/installation.md#freebsd-and-netbsd) میں ضروری پیکیج، `rc.d` کے ذریعے خودکار آغاز اور پورٹیبل انٹرفیس بنانے کا طریقہ شامل ہے۔

Linux، macOS یا WSL2 پر Git، Bash اور curl نصب کریں۔ اگر کوڈ پہلے سے موجود نہیں تو `git clone https://github.com/AkitaLabsInc/eva.git` اور پھر `cd eva` چلائیں۔ موجودہ برانچ نصب کرنے کے لیے ریپوزٹری کے مرکزی فولڈر میں یہ کمانڈ چلائیں۔

```sh
(
  set -e
  for stage in prerequisites venv python-deps config products complete; do
    bash scripts/install.sh --dir "$PWD" --stage "$stage"
  done
)
export PATH="$HOME/.local/bin:$PATH"
eva --version
```

## آغاز

پروفائل بنانے کے لیے `eva setup` اور گفتگو کے لیے `eva` چلائیں۔ ماڈل تبدیل کرنے کے لیے `eva model` اور پیغام رسانی کے لیے `eva gateway setup` استعمال کریں۔

```sh
eva --tui
eva webapp
eva desktop
eva doctor
```

خودکار آغاز فعال کرنے سے پہلے [سروس اکاؤنٹ کی ترتیب](apps/docs/content/en/getting-started/installation.md#administer-a-linux-freebsd-or-netbsd-host) پڑھیں۔ Eva کو اس اکاؤنٹ کے اختیارات ملتے ہیں۔ اگر اکاؤنٹ root ہو تو وہ پورا نظام بدل سکتی ہے۔

`eva webapp` براؤزر میں کام کی جگہ کھولتی ہے۔ موجودہ اسکرپٹس کے لیے پرانا ڈیش بورڈ `eva dashboard` اب بھی دستیاب ہے۔

[دستاویزات](apps/docs/content/en/index.mdx) · [کمانڈ کی فہرست](apps/docs/content/en/reference/cli-commands.md) · [MIT لائسنس](LICENSE)
