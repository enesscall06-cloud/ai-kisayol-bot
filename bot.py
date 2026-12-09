import os
import sys
import json
import time
import textwrap
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from PIL import Image, ImageDraw, ImageFont, ImageFilter

if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS

from moviepy.editor import ImageClip, concatenate_videoclips

def create_resilient_session() -> requests.Session:
    session = requests.Session()
    retry_strategy = Retry(
        total=4,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["HEAD", "GET", "POST", "OPTIONS"]
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session

HTTP = create_resilient_session()

def get_secret(name: str, required: bool = True) -> str:
    val = os.environ.get(name, "").strip()
    if required and not val:
        print("HATA: Eksik GitHub Secret -> " + name)
        sys.exit(1)
    return val

BOT_TOKEN = get_secret("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = get_secret("TELEGRAM_CHANNEL_ID")
ADMIN_CHAT_ID = get_secret("ADMIN_CHAT_ID", required=True)

if not CHANNEL_ID.startswith("@") and not CHANNEL_ID.startswith("-100"):
    CHANNEL_ID = "@" + CHANNEL_ID

slot = sys.argv[1] if len(sys.argv) > 1 else "aksam"

QUEUE_FILE = "kuyruk.json"
HISTORY_FILE = "gecmis.txt"

SLOT_THEMES = {
    "sabah": {
        "bg": (8, 9, 13),
        "surface": (17, 20, 28),
        "accent": (255, 196, 0),
        "accent_text": (12, 13, 18),
        "secondary": (46, 213, 115),
        "glow": (255, 196, 0, 70),
        "tag": "GİZLİ VERİMLİLİK ARACI"
    },
    "ogle": {
        "bg": (7, 10, 17),
        "surface": (15, 22, 36),
        "accent": (0, 229, 255),
        "accent_text": (8, 14, 22),
        "secondary": (124, 77, 255),
        "glow": (0, 229, 255, 70),
        "tag": "KOPYALA-YAPIŞTIR KOMUT"
    },
    "aksam": {
        "bg": (10, 7, 12),
        "surface": (20, 15, 25),
        "accent": (255, 71, 87),
        "accent_text": (255, 255, 255),
        "secondary": (255, 165, 2),
        "glow": (255, 71, 87, 75),
        "tag": "KİMSENİN BİLMEDİĞİ AI"
    }
}

def tr_upper(text: str) -> str:
    return text.replace("i", "İ").replace("ı", "I").upper()

def strip_unsupported_chars(text: str) -> str:
    cleaned = []
    for ch in text:
        if ord(ch) <= 0x2600:
            cleaned.append(ch)
    return "".join(cleaned).strip()

def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    if bold:
        candidates = [
            "/usr/share/fonts/truetype/montserrat/Montserrat-ExtraBold.ttf",
            "/usr/share/fonts/truetype/montserrat/Montserrat-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
    else:
        candidates = [
            "/usr/share/fonts/truetype/montserrat/Montserrat-Medium.ttf",
            "/usr/share/fonts/truetype/montserrat/Montserrat-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def send_admin_message(message: str, parse_mode: str = "HTML"):
    base = "https://api.telegram.org"
    url = base + "/bot" + BOT_TOKEN + "/sendMessage"
    payload = {
        "chat_id": ADMIN_CHAT_ID,
        "text": message,
        "disable_web_page_preview": True
    }
    if parse_mode:
        payload["parse_mode"] = parse_mode
    try:
        res = HTTP.post(url, json=payload, timeout=30)
        if not res.ok and parse_mode:
            payload.pop("parse_mode")
            res = HTTP.post(url, json=payload, timeout=30)
        res.raise_for_status()
    except Exception as e:
        print("Yönetici mesajı gönderilemedi:", e)

def send_admin_video(video_path: str, slot_name: str, topic_title: str):
    base = "https://api.telegram.org"
    url = base + "/bot" + BOT_TOKEN + "/sendVideo"
    info_caption = (
        "🎬 <b>" + slot_name.upper() + " REELS HAZIR (" + topic_title + ")</b>\n\n"
        "1️⃣ Videoyu galeriye kaydet\n"
        "2️⃣ Instagram Reels'te Yükselişteki (↗) trend sesi ekle\n"
        "3️⃣ Alttaki hazır açıklamayı kopyalayıp paylaş 👇"
    )
    with open(video_path, "rb") as vf:
        res = HTTP.post(
            url,
            data={
                "chat_id": ADMIN_CHAT_ID,
                "caption": info_caption,
                "parse_mode": "HTML",
                "supports_streaming": "true"
            },
            files={"video": ("reels_post.mp4", vf, "video/mp4")},
            timeout=60
        )
        res.raise_for_status()

def peek_queue(slot_name: str) -> tuple:
    if not os.path.exists(QUEUE_FILE):
        send_admin_message("⚠️ <b>AI Kısayol Bot:</b> kuyruk.json dosyası bulunamadı!")
        raise RuntimeError("HATA: kuyruk.json bulunamadı")

    with open(QUEUE_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    items = data.get(slot_name, [])
    if not items:
        send_admin_message("🚨 <b>Kuyruk Boşaldı!</b> " + slot_name.upper() + " için içerik kalmadı.")
        raise RuntimeError("UYARI: Kuyruk boşaldı -> " + slot_name)

    return items[0], len(items) - 1

def commit_queue_pop(slot_name: str):
    with open(QUEUE_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    items = data.get(slot_name, [])
    if not items:
        return

    item = items.pop(0)
    data[slot_name] = items

    with open(QUEUE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    remaining = len(items)
    if remaining == 1:
        send_admin_message("⏳ <b>Son 1 Gün Kaldı!</b> " + slot_name.upper() + " kuyruğunda 1 içerik kaldı.")
    elif remaining == 0:
        send_admin_message("🏁 <b>Kuyruk Sıfırlandı!</b> " + slot_name.upper() + " kuyruğu bitti.")

def save_to_history(topic_summary: str):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(topic_summary.strip() + "\n")

def draw_browser_mockup(draw: ImageDraw.Draw, x1: int, y1: int, x2: int, y2: int, step_num: int, tool_name: str, theme: dict):
    accent = theme["accent"]
    secondary = theme["secondary"]

    draw.rounded_rectangle([x1, y1, x2, y2], radius=24, fill=(13, 16, 23), outline=(255, 255, 255, 45), width=2)
    draw.rounded_rectangle([x1, y1, x2, y1 + 48], radius=24, fill=(24, 28, 38))
    draw.rectangle([x1, y1 + 24, x2, y1 + 48], fill=(24, 28, 38))

    for idx, col in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        cx = x1 + 26 + idx * 22
        draw.ellipse([cx - 6, y1 + 18, cx + 6, y1 + 30], fill=col)

    font_url = load_font(19, bold=True)
    font_ui_bold = load_font(23, bold=True)
    font_ui_sm = load_font(19, bold=False)

    url_text = "https://••••••••••••.ai  (Ücretsiz)" if step_num == 1 else "https://" + tool_name.lower().replace(" ", "") + ".ai"
    draw.rounded_rectangle([x1 + 110, y1 + 10, x2 - 24, y1 + 38], radius=10, fill=(12, 14, 20))
    draw.text((x1 + 126, y1 + 14), url_text, fill=(170, 180, 198), font=font_url)

    body_y = y1 + 66
    if step_num == 1:
        mid = (x1 + x2) // 2
        draw.rounded_rectangle([x1 + 20, body_y, mid - 10, y2 - 20], radius=16, fill=(28, 22, 26), outline=(255, 71, 87, 90), width=1)
        draw.text((x1 + 36, body_y + 16), "ESKİ YÖNTEM", fill=(255, 107, 129), font=font_url)
        draw.text((x1 + 36, body_y + 52), "• Saatlerce uğraş", fill=(180, 185, 195), font=font_ui_sm)
        draw.text((x1 + 36, body_y + 84), "• Pahalı abonelikler", fill=(180, 185, 195), font=font_ui_sm)
        draw.text((x1 + 36, body_y + 116), "• Karmaşık programlar", fill=(180, 185, 195), font=font_ui_sm)

        draw.rounded_rectangle([mid + 10, body_y, x2 - 20, y2 - 20], radius=16, fill=(18, 32, 28), outline=(46, 213, 115, 120), width=2)
        draw.text((mid + 26, body_y + 16), "BU AI ARACI İLE", fill=secondary, font=font_url)
        draw.text((mid + 26, body_y + 52), "• Tek tıkla 15 saniye", fill=(255, 255, 255), font=font_ui_sm)
        draw.text((mid + 26, body_y + 84), "• Tamamen ücretsiz", fill=(255, 255, 255), font=font_ui_sm)
        draw.text((mid + 26, body_y + 116), "• Kurulum gerekmez", fill=(255, 255, 255), font=font_ui_sm)

    elif step_num == 2:
        draw.rounded_rectangle([x1 + 20, body_y, x2 - 20, body_y + 68], radius=14, fill=(22, 27, 38), outline=accent, width=1)
        draw.text((x1 + 38, body_y + 20), "KOMUT: Tek tıkla profesyonel sonuç üret...", fill=(235, 240, 250), font=font_ui_sm)
        draw.rounded_rectangle([x2 - 165, body_y + 12, x2 - 32, body_y + 56], radius=10, fill=accent)
        draw.text((x2 - 144, body_y + 22), "ÇALIŞTIR", fill=theme["accent_text"], font=font_url)

        draw.text((x1 + 24, body_y + 88), "DURUM: %100 TAMAMLANDI (ÜCRETSİZ PLAN)", fill=secondary, font=font_url)
        draw.rounded_rectangle([x1 + 20, body_y + 122, x2 - 20, body_y + 144], radius=11, fill=(32, 38, 52))
        draw.rounded_rectangle([x1 + 20, body_y + 122, x2 - 20, body_y + 144], radius=11, fill=secondary)

    else:
        draw.rounded_rectangle([x1 + 20, body_y, x2 - 20, y2 - 20], radius=16, fill=(22, 28, 42), outline=accent, width=2)
        draw.text((x1 + 38, body_y + 18), "TELEGRAM ARŞİVİ: t.me/aikisayol", fill=accent, font=font_ui_bold)
        draw.text((x1 + 38, body_y + 62), "1. Biyografideki Telegram linkine tıkla", fill=(225, 232, 245), font=font_ui_sm)
        draw.text((x1 + 38, body_y + 96), "2. Sabitlenen 'AI Kısayol Rehberi'ni aç", fill=(225, 232, 245), font=font_ui_sm)
        draw.text((x1 + 38, body_y + 130), "3. Doğrudan site linkini ve komutu kopyala", fill=secondary, font=font_url)

def render_viral_scrollstop_frame(
    step_num: int,
    total_steps: int,
    headline: str,
    subtext: str,
    tool_name: str,
    img_path: str,
    theme: dict
):
    width, height = 1080, 1920
    accent = theme["accent"]

    canvas = Image.new("RGBA", (width, height), (*theme["bg"], 255))
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([120, 160, width - 120, 960], fill=theme["glow"])
    glow = glow.filter(ImageFilter.GaussianBlur(160))
    canvas = Image.alpha_composite(canvas, glow)

    draw = ImageDraw.Draw(canvas)

    seg_gap = 16
    seg_w = (width - 140 - (seg_gap * (total_steps - 1))) // total_steps
    for s in range(total_steps):
        sx = 70 + s * (seg_w + seg_gap)
        fill_col = accent if s < step_num else (45, 50, 64)
        draw.rounded_rectangle([sx, 140, sx + seg_w, 152], radius=6, fill=fill_col)

    font_tag = load_font(24, bold=True)
    tag_text = tr_upper(strip_unsupported_chars(theme["tag"]))
    tbbox = draw.textbbox((0, 0), tag_text, font=font_tag)
    tw = (tbbox[2] - tbbox[0]) + 48
    draw.rounded_rectangle([70, 195, 70 + tw, 250], radius=12, fill=accent)
    draw.text((94, 209), tag_text, fill=theme["accent_text"], font=font_tag)

    draw.text((width - 275, 209), "@aikisayol.ai", fill=(165, 175, 195), font=font_tag)

    clean_headline = tr_upper(strip_unsupported_chars(headline))
    font_hero = load_font(66, bold=True)
    wrapped_hero = textwrap.fill(clean_headline, width=19)
    draw.multiline_text((70, 290), wrapped_hero, fill=(255, 255, 255), font=font_hero, spacing=18)

    h_bbox = draw.multiline_textbbox((70, 290), wrapped_hero, font=font_hero, spacing=18)
    next_y = h_bbox[3] + 34

    clean_sub = strip_unsupported_chars(subtext)
    font_sub = load_font(36, bold=False)
    wrapped_sub = textwrap.fill(clean_sub, width=34)
    draw.multiline_text((70, next_y), wrapped_sub, fill=(195, 205, 222), font=font_sub, spacing=14)

    draw_browser_mockup(draw, 70, 960, width - 70, 1265, step_num, strip_unsupported_chars(tool_name), theme)

    draw.rounded_rectangle([70, 1315, width - 70, 1445], radius=22, fill=theme["surface"], outline=(255, 255, 255, 35), width=2)
    font_cta_big = load_font(28, bold=True)
    font_cta_sm = load_font(23, bold=False)

    if step_num < 3:
        draw.text((100, 1340), "SONRAKİ SANİYEDE SİTENİN ADINI GÖSTERİYORUM  >>>", fill=accent, font=font_cta_big)
        draw.text((100, 1388), "Kaybolmaması için sağ alttan Kaydetmeyi unutma", fill=(180, 190, 210), font=font_cta_sm)
    else:
        draw.text((100, 1340), "DOĞRUDAN LİNK & PROMPT PROFİLDEKİ TELEGRAM'DA!", fill=accent, font=font_cta_big)
        draw.text((100, 1388), "Yoruma 'AI' yaz veya profilden t.me/aikisayol kanalına katıl", fill=(230, 236, 248), font=font_cta_sm)

    canvas.convert("RGB").save(img_path, "JPEG", quality=95)

def create_silent_viral_reels(item: dict, output_video: str, slot_name: str):
    """Instagram'da üzerine doğrudan trend müzik eklenebilmesi için SESSİZ, yüksek çözünürlüklü MP4 üretir."""
    theme = SLOT_THEMES.get(slot_name, SLOT_THEMES["aksam"])
    topic = item.get("topic", "AI Kısayol")
    hook = item.get("hook", item.get("s1", "Bu ücretsiz yapay zeka saatlerini kurtaracak!"))
    solution = item.get("solution", item.get("s2", topic + " ile işlemlerini saniyeler içinde tamamla."))

    scenes_data = [
        {
            "headline": hook,
            "subtext": "Çoğu kişi bunu hâlâ manuel yaparak saatlerini kaybediyor. Çözümü tamamen ücretsiz:",
            "dur": 2.8
        },
        {
            "headline": "SİTENİN ADI: " + topic,
            "subtext": solution,
            "dur": 3.0
        },
        {
            "headline": "ÜCRETSİZ ERİŞİM LİNKİ HAZIR",
            "subtext": topic + " sitesinin doğrudan linkini ve hazır komutunu Telegram kanalına sabitledim.",
            "dur": 2.4
        }
    ]

    clips = []
    for idx, sc in enumerate(scenes_data):
        frame_file = f"viral_scene_{idx}.jpg"
        render_viral_scrollstop_frame(
            step_num=idx + 1,
            total_steps=len(scenes_data),
            headline=sc["headline"],
            subtext=sc["subtext"],
            tool_name=topic,
            img_path=frame_file,
            theme=theme
        )
        dur = sc["dur"]
        clip = (
            ImageClip(frame_file)
            .set_duration(dur)
            .resize(lambda t, d=dur: 1.0 + 0.035 * (t / d))
            .set_position("center")
        )
        clips.append(clip)

    final_video = concatenate_videoclips(clips, method="compose")
    final_video.write_videofile(
        output_video,
        fps=24,
        codec="libx264",
        audio=False,
        ffmpeg_params=["-pix_fmt", "yuv420p"],
        verbose=False,
        logger=None
    )

def send_telegram_channel_message(text: str):
    base = "https://api.telegram.org"
    url = base + "/bot" + BOT_TOKEN + "/sendMessage"
    for attempt in range(1, 5):
        try:
            payload = {
                "chat_id": CHANNEL_ID,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": False
            }
            res = HTTP.post(url, json=payload, timeout=30)
            if not res.ok:
                payload.pop("parse_mode")
                res = HTTP.post(url, json=payload, timeout=30)
            res.raise_for_status()
            return
        except Exception as e:
            print("Telegram kanal gönderim denemesi", attempt, "başarısız:", e)
            if attempt == 4:
                raise
            time.sleep(3)

if __name__ == "__main__":
    print("Bot başlatıldı (Hibrit Turbo Mod: Kanal + Özel DM Sessiz Reels) -> Slot:", slot)
    item, _ = peek_queue(slot)
    topic_title = item.get("topic", slot + "_yayini")

    # 1. Sessiz, telefonlarla %100 uyumlu Reels videosunu oluştur
    create_silent_viral_reels(item, "reels_post.mp4", slot_name=slot)

    # 2. Telegram kanalına gönderiyi otomatik yayınla
    send_telegram_channel_message(item["tg_text"])

    # 3. Sana özel Telegram DM'ine videoyu ve tek dokunuşla kopyalanacak IG açıklamasını gönder
    hook_line = item.get("hook", item.get("s1", topic_title))
    base_cap = item.get("reels_cap", item.get("solution", ""))
    ig_caption = (
        "⚡ " + hook_line + "\n\n"
        "✅ Araç: " + topic_title + " — " + base_cap + "\n\n"
        "📥 Doğrudan tıklanabilir linki ve '50+ Ücretsiz AI Kısayol Rehberi'ni profildeki Telegram kanalına sabitledim (t.me/aikisayol)!\n"
        "🔖 Kaybolmaması için sağ alttan kaydet, işine yarayacak arkadaşına gönder.\n"
        "💬 Bu aracı daha önce duymuş muydun? Yorumda yaz 👇\n\n"
        "#yapayzeka #ai #teknoloji #verimlilik #ücretsiz #girişimcilik #reels"
    )

    send_admin_video("reels_post.mp4", slot, topic_title)
    # Tek dokunuşla kopyalanabilmesi için açıklamayı ayrı, tertemiz mesaj olarak at
    send_admin_message(ig_caption, parse_mode="")

    commit_queue_pop(slot)
    save_to_history(topic_title)
    print(slot.upper() + " yayını tamamlandı ve video özel DM'e gönderildi: " + topic_title)
Adım 2: .github/workflows/auto_post.yml Dosyasını Sadeleştir ve Hızlandır
Instagram'a otomatik yükleme adımı kalktığı için iş akışı artık çok daha hızlı (yaklaşık 30 saniyede) tamamlanacak. .github/workflows/auto_post.yml dosyasını aç, içindeki her şeyi silip şunu yapıştır ve Commit changes de:
name: AI Kisayol Otonom Yayin Botu

on:
  schedule:
    # Türkiye saatiyle 08:30 (UTC 05:30)
    - cron: '30 5 * * *'
    # Türkiye saatiyle 12:45 (UTC 09:45)
    - cron: '45 9 * * *'
    # Türkiye saatiyle 20:30 (UTC 17:30)
    - cron: '30 17 * * *'
  workflow_dispatch:
    inputs:
      slot:
        description: 'Yayın Zamanı (sabah / ogle / aksam)'
        required: true
        default: 'aksam'

concurrency:
  group: ai-kisayol-bot-queue
  cancel-in-progress: false

jobs:
  run-bot:
    runs-on: ubuntu-latest
    permissions:
      contents: write

    steps:
      - name: Depoyu Cek
        uses: actions/checkout@v4

      - name: Python Kur
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Sistem ve Python Paketlerini Kur
        run: |
          sudo apt-get update
          sudo apt-get install -y ffmpeg fonts-dejavu-core
          pip install requests pillow moviepy==1.0.3

      - name: Kanal Yayini ve Ozel DM Reels Uret
        env:
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHANNEL_ID: ${{ secrets.TELEGRAM_CHANNEL_ID }}
          ADMIN_CHAT_ID: ${{ secrets.ADMIN_CHAT_ID }}
        run: |
          if [ "${{ github.event_name }}" == "workflow_dispatch" ]; then
            python bot.py "${{ github.event.inputs.slot }}"
          else
            HOUR=$(date -u +%H)
            if [ "$HOUR" -lt 8 ]; then
              SLOT="sabah"
            elif [ "$HOUR" -lt 14 ]; then
              SLOT="ogle"
            else
              SLOT="aksam"
            fi
            python bot.py "$SLOT"
          fi

      - name: Kuyrugu Depoya Kaydet
        run: |
          git config --local user.email "bot@aikisayol.app"
          git config --local user.name "AI Kisayol Bot"
          git add kuyruk.json gecmis.txt
          git diff --staged --quiet || git commit -m "Kuyruk ve gecmis guncellendi"
          git pull --rebase origin main
          git push origin main
