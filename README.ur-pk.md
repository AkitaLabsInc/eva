<p align="center">
  <a href="assets/eva-logo.png"><img src="apps/desktop/public/eva.png" alt="Eva" width="160" height="160"></a>
</p>

<h1 align="center">Eva</h1>

<p align="center">
  <strong>Linux، FreeBSD اور NetBSD کے لیے اپنے میزبان پر چلنے والا ایجنٹ</strong>
</p>

<p align="center" dir="ltr"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.zh-CN.md">简体中文</a> · <strong>اردو</strong></p>

Eva آپ کے کمپیوٹر پر کمانڈ چلاتی ہے، فائلیں سنبھالتی ہے اور کاموں کا شیڈول بناتی ہے۔ ٹرمینل، ڈیش بورڈ، ڈیسک ٹاپ اور پیغام رسانی کے گیٹ وے میں ایک ہی پروفائل استعمال ہوتا ہے۔

سیٹ اپ میں پہلا انتخاب **OpenRouter** اور دوسرا **مقامی Ollama** ہے۔ OpenRouter ماڈل کی درخواستیں بیرونی سروس کو بھیجتا ہے۔ اپنے کمپیوٹر پر ماڈل چلانے کے لیے Ollama منتخب کریں۔

## نئی سہولتیں

- **[آواز](apps/docs/content/en/user-guide/features/voice-mode.md#desktop-voice-on-a-slow-connection)**۔ نیٹ ورک میں تاخیر ہو تو Eva پلے بیک کے لیے بفر کو ڈھالتی ہے۔ موافق ریموٹ گیٹ وے Opus استعمال کر سکتے ہیں۔ ہر پروفائل کی ریکارڈنگ الگ محفوظ ہوتی ہے۔
- **[ریموٹ اسکرین](apps/docs/content/en/user-guide/desktop.md#bot-screen-on-a-slow-connection)**۔ گفتگو کے دوران تصویر کا معیار خود بخود بدلتا ہے۔ دونوں طرف سہولت موجود ہو تو H.264 استعمال ہو سکتا ہے۔
- **[فائلوں کی منتقلی](apps/docs/content/en/user-guide/desktop.md#downloading-large-files-and-backups)**۔ ڈیسک ٹاپ ایپ ڈاؤن لوڈ کا صرف متاثرہ حصہ دوبارہ لے سکتی ہے۔ موافق گیٹ وے بیک اپ کے ہر حصے کی تصدیق اور Zstandard سے کمپریشن کر سکتے ہیں۔
- **FreeBSD اور NetBSD**۔ ہر پروفائل کی الگ `rc.d` سروس بن سکتی ہے۔ پروفائل کا مالک اس کی حالت دیکھ سکتا ہے۔ BSD پر `eva desktop` براؤزر میں کام کی جگہ کھولتا ہے۔

## تنصیب

**کیا آپ پہلے سے Hermes استعمال کر رہے ہیں؟** Eva نصب کرنے سے پہلے گیٹ وے بند کریں اور `hermes -p default backup -o "$HOME/before-eva.zip"` سے مکمل بیک اپ بنائیں۔ اسی کمپیوٹر پر `~/.hermes` یا `HERMES_HOME` میں درج ڈائریکٹری استعمال کریں۔ دوسرے کمپیوٹر یا ورچوئل مشین پر منتقل ہونے کے لیے [Hermes سے Eva پر منتقلی کی رہنمائی](apps/docs/content/en/getting-started/migrate-from-hermes.md) دیکھیں۔

FreeBSD اور NetBSD کے لیے [تنصیب کی ہدایات](apps/docs/content/en/getting-started/installation.md#freebsd-and-netbsd) دیکھیں۔ ان میں ضروری پیکیج، `rc.d` کے ذریعے خودکار آغاز اور پورٹیبل انٹرفیس بنانے کا طریقہ شامل ہے۔

Linux، macOS یا WSL2 پر Git، Bash اور curl نصب کریں۔ موجودہ برانچ برقرار رکھنے کے لیے ریپوزٹری کے مرکزی فولڈر سے یہ کمانڈ چلائیں۔

```sh
(
  set -e
  for stage in prerequisites venv python-deps config products complete; do
    bash scripts/install.sh --dir "$PWD" --stage "$stage"
  done
)
export PATH="$HOME/.local/bin:$PATH"
```

## آغاز

پروفائل بنانے کے لیے `eva setup` اور گفتگو کے لیے `eva` چلائیں۔ ماڈل تبدیل کرنے کے لیے `eva model` اور پیغام رسانی کے لیے `eva gateway setup` استعمال کریں۔

```sh
eva --tui
eva dashboard
eva desktop
eva doctor
```

خودکار آغاز فعال کرنے سے پہلے [سروس اکاؤنٹ کی ترتیب](apps/docs/content/en/getting-started/installation.md#administer-a-linux-freebsd-or-netbsd-host) پڑھیں۔ Eva کو اس اکاؤنٹ کے اختیارات ملتے ہیں۔ اگر اکاؤنٹ root ہو تو وہ پورا نظام بدل سکتی ہے۔

موجودہ اسکرپٹس میں `hermes` اور `hermes-acp` کمانڈز بدستور استعمال کی جا سکتی ہیں۔

[دستاویزات](apps/docs/content/en/index.mdx) · [کمانڈ کی فہرست](apps/docs/content/en/reference/cli-commands.md) · [MIT لائسنس](LICENSE)
