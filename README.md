# Bangla Reel: Claude skill

সাধারণ কথা বলা ভিডিও দিন, প্রিমিয়াম বাংলা রিল নিন। ফ্রি ও ওপেন সোর্স।

*Give Claude a raw talking-head video and an SRT; get back a finished 1080×1920 Bangla reel. Free, open source, no API key.*

![demo](docs/demo.gif)

![scenes](docs/scenes.jpg)

### প্রতিটি ভিডিওর আলাদা ডিজাইন

একই টেমপ্লেট বারবার না। ভিডিওর বিষয় দেখে Claude নতুন আইকন আঁকে, সেগুলো আসল জিনিসের মতো নড়ে, আর কার্ড, ব্যাকগ্রাউন্ড ও অ্যানিমেশন বদলায়। রং সব ভিডিওতে একই থাকে: সোনালি লেখা আর সিনেমাটিক কালার, চাইলে নিজের ব্র্যান্ডের রং। আগের ভিডিওর সাথে মিলে গেলে সতর্ক করে।

![three looks](docs/looks.gif)

## কী কী করে

- কথার সাথে মিলিয়ে শব্দ ধরে ধরে অ্যানিমেটেড বাংলা লেখা, যুক্তাক্ষর ঠিক থাকে
- মানুষের মাথার পেছনে বড় লেখা
- ১৭ ধরনের সিন: `talk` `artwork` `broll` `panel` `split` `circle` `cards` `timeline` `chart` `bars` `people` `stat` `compare` `chat` `device` `image` `cta`
- ৬টি থিম: yellow, lime, green, blue, orange, pink, অথবা নিজের ব্র্যান্ডের রং
- লম্বা বিরতি ও ভুল টেক কেটে ফেলা, SRT-র সময়ও সাথে সাথে ঠিক হয়
- প্রতিটি ভিডিওর জন্য আলাদা আঁকা আইকন ও অ্যানিমেশন, ২১টি বিষয়ের ডিজাইন নির্দেশনা
- ৩টি বাংলা ফন্ট, ১,৫০০+ আইকন, ৭ ধরনের ট্রানজিশন, সাউন্ড ইফেক্ট
- SRT-তে নেই এমন শব্দ বসাতে গেলে রেন্ডারের আগেই ধরা পড়ে
- আড়াআড়ি (landscape) বা iPhone HDR ভিডিও থেকেও 9:16, দরকারে মাথার ওপরে লেখার জায়গা বানিয়ে নেয়
- সিনেমাটিক কালার গ্রেড (`cinematic`, `warm`, `moody`), সব ফুটেজে একই রকম
- নিজের দেওয়া বাড়তি ফুটেজ (B-roll), আসল শব্দ ও স্টুডিও মানের ভয়েস প্রসেসিং
- একটা সিন বদলালে শুধু সেটুকুই আবার রেন্ডার হয়

## ইনস্টল

### Claude অ্যাপ বা ওয়েব

1. **[bangla-reel.zip ডাউনলোড করুন](https://github.com/ehealthcaresolutionsbd/video/raw/main/bangla-reel.zip)**
2. Claude-এর Settings থেকে **Code execution and file creation** চালু করুন
3. Skills সেকশনে গিয়ে zip ফাইলটি আপলোড করুন, তারপর চালু (On) করুন

মেনুর নাম অ্যাপের ভার্সন অনুযায়ী একটু আলাদা হতে পারে।

### VS Code বা Claude Code

**Windows** (VS Code-এর টার্মিনাল, PowerShell):

```powershell
irm https://raw.githubusercontent.com/ehealthcaresolutionsbd/video/main/install.ps1 | iex
```

**Mac / Linux:**

```bash
curl -fsSL https://raw.githubusercontent.com/ehealthcaresolutionsbd/video/main/install.sh | bash
```

অথবা Claude Code-এর চ্যাটে:

```
/plugin marketplace add ehealthcaresolutionsbd/video
/plugin install bangla-reel@bangla-reel
```

যেকোনো একটা করলেই হবে। আগে থেকে লাগবে Python 3.10+ ও ffmpeg (Windows: `winget install Gyan.FFmpeg`, Mac: `brew install ffmpeg`)। বাকি প্যাকেজ প্রথমবার নিজে থেকেই বসে যায়।

## ব্যবহার

**১. SRT বানান।** ভিডিওর অডিও Google Gemini-তে আপলোড করে লিখুন:

> এই অডিওতে যা বলা হয়েছে হুবহু SRT আকারে লিখুন। প্রতিটি সাবটাইটেল ২–৩ সেকেন্ডের। কোনো শব্দ যোগ, বাদ বা ঠিক করবেন না। টাইম ফরম্যাট 00:00:00,000 --> 00:00:02,500। SRT ছাড়া আর কিছু লিখবেন না।

বানান আর সময় একবার মিলিয়ে নিন। SRT-তে ভুল থাকলে ভিডিওতেও থাকবে।

**২. Claude-এ ভিডিও আর SRT দিয়ে লিখুন:**

> bangla-reel skill দিয়ে এই ভিডিওটা এডিট করে দাও

**৩. বদলাতে চাইলে বলুন:** "৫ সেকেন্ডের লেখাটা নিচে নামাও", "সাউন্ড কমাও", "থিম lime করো", "আমাদের ব্র্যান্ডের রং #1FA2FF দাও", "বিরতিগুলো কেটে দাও"।

### ভালো ফলের জন্য

- ফোন খাড়া করে 1080p-তে, ভালো আলোয় রেকর্ড করুন
- মাথার ওপরে একটু জায়গা রাখুন
- আগে থেকে ক্যাপশন বা গান বসাবেন না
- প্রথমে ৩০–৬০ সেকেন্ডের ভিডিও দিয়ে দেখুন

## সীমাবদ্ধতা

- SRT লাগবেই। ছোট লোকাল মডেলে বাংলা ট্রান্সক্রিপশন ভালো হয় না।
- SRT-তে শব্দের আলাদা সময় থাকে না, তাই শব্দের টাইমিং আওয়াজ থেকে হিসাব করা। কোথাও সামান্য আগে-পরে হতে পারে।
- হাতে ধরা জিনিস বা এলোমেলো চুলের কিনারা সব সময় নিখুঁত কাটে না।

## Without Claude

```bash
cd skills/bangla-reel && bash scripts/setup.sh
python3 scripts/prepare.py raw.mp4 script.srt job
python3 scripts/render.py job plan.json --check --sheet
python3 scripts/render.py job plan.json --out reel.mp4
```

Scene format: [references/scenes.md](skills/bangla-reel/references/scenes.md)

## License

Code: MIT. Fonts, icons and the segmentation model keep their own open licences: [THIRD_PARTY.md](skills/bangla-reel/THIRD_PARTY.md).
