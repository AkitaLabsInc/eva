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

## تنصیب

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

پہلے سے نصب نظام میں `~/.hermes` کے پروفائل، `HERMES_HOME` اور پرانی کمانڈ `hermes` اور `hermes-acp` بدستور کام کرتی ہیں۔

[دستاویزات](apps/docs/content/en/index.mdx) · [کمانڈ کی فہرست](apps/docs/content/en/reference/cli-commands.md) · [MIT لائسنس](LICENSE)
