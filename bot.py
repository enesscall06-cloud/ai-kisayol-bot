import os
import sys
import json
import time
import textwrap
from contextlib import ExitStack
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
        "bg": (8, 10, 15),
        "surface": (17, 21, 30),
        "accent": (255, 196, 0),
        "accent_text": (12, 13, 18),
        "secondary": (46, 213, 115),
        "glow": (255, 196, 0, 75),
        "tag": "GİZLİ VERİMLİLİK ARACI"
    },
    "ogle": {
        "bg": (7, 11, 19),
        "surface": (15, 23, 38),
        "accent": (0, 229, 255),
        "accent_text": (8, 14, 22),
        "secondary": (255, 196, 0),
        "glow": (0, 229, 255, 75),
        "tag": "KAYDET & KULLAN REHBERİ"
    },
    "aksam": {
        "bg": (11, 7, 13),
        "surface": (22, 16, 28),
        "accent": (255, 71, 87),
        "accent_text": (255, 255, 255),
        "secondary": (46, 213, 115),
        "glow": (255, 71, 87, 80),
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
        "🎬 <b>" + slot_name.upper() + " REELS PAKETİ (" + topic_title + ")</b>\n\n"
        "1️⃣ Videoyu galeriye kaydet\n"
        "2️⃣ Instagram Reels'te Yükselişteki (↗) trend sesi ekle\n"
        "3️⃣ Alttaki hazır açıklamayı yapıştırıp paylaş"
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

def send_admin_carousel(slide_paths: list, topic_title: str):
    base = "https://api.telegram.org"
    url = base + "/bot" + BOT_TOKEN + "/sendMediaGroup"
    media_list = []
    with ExitStack() as stack:
        files_dict = {}
        for idx, path in enumerate(slide_paths):
            attach_key = f"slide_{idx + 1}"
            fobj = stack.enter_context(open(path, "rb"))
            files_dict[attach_key] = (os.path.basename(path), fobj, "image/jpeg")
            entry = {"type": "photo", "media": f"attach://{attach_key}"}
            if idx == 0:
                entry["caption"] = (
                    "📑 <b>ÖĞLE KAYDIRMALI POST (CAROUSEL) HAZIR (" + topic_title + ")</b>\n\n"
                    "1️⃣ 4 görseli sırasıyla galeriye kaydet\n"
                    "2️⃣ Instagram'da 'Çoklu Seçim' ile 1-2-3-4 sırasıyla yükle\n"
                    "3️⃣ Alttaki açıklamayı yapıştır (Yüksek Kaydetme & Takipçi formatı)"
                )
                entry["parse_mode"] = "HTML"
            media_list.append(entry)

        res = HTTP.post(
            url,
            data={
                "chat_id": ADMIN_CHAT_ID,
                "media": json.dumps(media_list, ensure_ascii=False)
            },
            files=files_dict,
            timeout=60
        )
        res.raise_for_status()

def send_admin_story_card(story_path: str, topic_title: str):
    base = "https://api.telegram.org"
    url = base + "/bot" + BOT_TOKEN + "/sendPhoto"
    caption = (
        "📲 <b>HİKAYE (STORY) TRAFİK KARTI (" + topic_title + ")</b>\n\n"
        "👉 Bunu hikayende paylaş, ortadaki sarı kutunun üstüne Instagram <b>'BAĞLANTI (LINK)'</b> çıkartmasıyla <code>https://t.me/aikisayol</code> ekle. Biyografiye gitmeden direkt tıklama getirir!"
    )
    with open(story_path, "rb") as pf:
        res = HTTP.post(
            url,
            data={
                "chat_id": ADMIN_CHAT_ID,
                "caption": caption,
                "parse_mode": "HTML"
            },
            files={"photo": ("story_card.jpg", pf, "image/jpeg")},
            timeout=45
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
        draw.text((x1 + 38, body_y + 62), "1. Yoruma 'AI' yaz veya profile gir", fill=(225, 232, 245), font=font_ui_sm)
        draw.text((x1 + 38, body_y + 96), "2. Telegram'da sabitlenen rehberi aç", fill=(225, 232, 245), font=font_ui_sm)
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
        draw.text((100, 1340), "YORUMA 'AI' YAZ VEYA TELEGRAM'DAN HEMEN AL!", fill=accent, font=font_cta_big)
        draw.text((100, 1388), "Doğrudan link profildeki t.me/aikisayol kanalında sabitlendi", fill=(230, 236, 248), font=font_cta_sm)

    canvas.convert("RGB").save(img_path, "JPEG", quality=95)

def create_silent_viral_reels(item: dict, output_video: str, slot_name: str):
    theme = SLOT_THEMES.get(slot_name, SLOT_THEMES["aksam"])
    topic = item.get("topic", "AI Kısayol")
    hook = item.get("hook", item.get("s1", "Bu ücretsiz yapay zeka saatlerini kurtaracak!"))
    solution = item.get("solution", item.get("s2", topic + " ile işlemlerini saniyeler içinde tamamla."))

    scenes_data = [
        {
            "headline": hook,
            "subtext": "Çoğu kişi bunu hâlâ manuel yaparak saatlerini kaybediyor. Çözümü tamamen ücretsiz:",
            "dur": 2.7
        },
        {
            "headline": "SİTENİN ADI: " + topic,
            "subtext": solution,
            "dur": 3.0
        },
        {
            "headline": "ÜCRETSİZ ERİŞİM LİNKİ HAZIR",
            "subtext": "Yoruma 'AI' yaz veya profildeki Telegram kanalından (t.me/aikisayol) tek tıkla aç.",
            "dur": 2.3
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

def create_high_save_carousel(item: dict, slot_name: str) -> list:
    """Öğle slotu için 1080x1350 (4:5 Dikey) 4 sayfalık yüksek kaydetmeli Carousel üretir."""
    theme = SLOT_THEMES.get(slot_name, SLOT_THEMES["ogle"])
    accent = theme["accent"]
    topic = item.get("topic", "Pro AI Komut Şablonu")
    hook = item.get("hook", "İşlerini 10 kat hızlandıracak kopyala-yapıştır komut şablonu!")
    solution = item.get("solution", "Bu şablonu ChatGPT, Claude veya Gemini'ye yapıştır ve saniyeler içinde profesyonel çıktı al.")

    # Telegram metninden veya özel slides alanından içerik oluştur
    custom_slides = item.get("slides")
    if custom_slides and isinstance(custom_slides, list) and len(custom_slides) >= 3:
        slides_data = custom_slides[:4]
    else:
        tg_clean = strip_unsupported_chars(
            item.get("tg_text", "")
            .replace("<b>", "").replace("</b>", "")
            .replace("<code>", "").replace("</code>", "")
            .replace("<i>", "").replace("</i>", "")
        )
        lines = [ln.strip() for ln in tg_clean.split("\n") if ln.strip()]
        prompt_body = lines[2] if len(lines) > 2 else solution

        slides_data = [
            {
                "kicker": "KAYDIR & KAYDET  •  01 / 04",
                "title": tr_upper(hook),
                "body": "Çoğu kullanıcı yapay zekadan sıradan cevaplar alıyor çünkü doğru çerçeveyi kurmuyor. Sola kaydır ve hazır şablonu al >>>"
            },
            {
                "kicker": "KOPYALA-YAPIŞTIR ŞABLON  •  02 / 04",
                "title": tr_upper(topic),
                "body": prompt_body[:340]
            },
            {
                "kicker": "NASIL UYGULANIR?  •  03 / 04",
                "title": "3 ADIMDA MAKSİMUM SONUÇ",
                "body": "1. Şablonu kopyala ve ChatGPT, Claude veya Gemini'ye yapıştır.\n2. Köşeli parantez içindeki alanı kendi işine göre doldur.\n3. Çıkan sonucu tek tıkla uygula."
            },
            {
                "kicker": "ÜCRETSİZ ARŞİV  •  04 / 04",
                "title": "50+ HAZIR PROMPT & AI ARACI TELEGRAM'DA",
                "body": "Tüm kopyalanabilir komut şablonlarını tek tıkla almak için yoruma 'PROMPT' yaz veya profildeki t.me/aikisayol kanalına katıl!"
            }
        ]

    width, height = 1080, 1350
    output_files = []

    for idx, sl in enumerate(slides_data):
        canvas = Image.new("RGBA", (width, height), (*theme["bg"], 255))
        glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(glow)
        gdraw.ellipse([width - 480, -180, width + 260, 540], fill=theme["glow"])
        gdraw.ellipse([-240, height - 480, 420, height + 180], fill=theme["glow"])
        glow = glow.filter(ImageFilter.GaussianBlur(130))
        canvas = Image.alpha_composite(canvas, glow)

        draw = ImageDraw.Draw(canvas)
        # Dış çerçeve kartı
        draw.rounded_rectangle([54, 54, width - 54, height - 54], radius=36, fill=theme["surface"], outline=(255, 255, 255, 40), width=2)

        font_kicker = load_font(23, bold=True)
        font_title = load_font(54 if idx == 0 else 44, bold=True)
        font_body = load_font(31 if idx == 1 else 34, bold=False)
        font_footer = load_font(22, bold=True)

        kicker_txt = tr_upper(strip_unsupported_chars(sl.get("kicker", f"SAYFA 0{idx+1}")))
        kbbox = draw.textbbox((0, 0), kicker_txt, font=font_kicker)
        kw = (kbbox[2] - kbbox[0]) + 44
        draw.rounded_rectangle([96, 102, 96 + kw, 154], radius=12, fill=accent)
        draw.text((118, 114), kicker_txt, fill=theme["accent_text"], font=font_kicker)

        # Başlık
        clean_title = tr_upper(strip_unsupported_chars(sl.get("title", topic)))
        wrapped_title = textwrap.fill(clean_title, width=21 if idx == 0 else 24)
        draw.multiline_text((96, 200), wrapped_title, fill=(255, 255, 255), font=font_title, spacing=16)

        tbbox = draw.multiline_textbbox((96, 200), wrapped_title, font=font_title, spacing=16)
        body_y = tbbox[3] + 42

        # Metin kutusu (Sayfa 2'de kod/terminal kutusu görünümü)
        clean_body = strip_unsupported_chars(sl.get("body", ""))
        wrapped_body = textwrap.fill(clean_body, width=36)
        if idx == 1:
            bbbox = draw.multiline_textbbox((0, 0), wrapped_body, font=font_body, spacing=14)
            box_h = (bbbox[3] - bbbox[1]) + 56
            draw.rounded_rectangle([96, body_y, width - 96, min(body_y + box_h, 1120)], radius=22, fill=(10, 14, 24), outline=accent, width=2)
            draw.multiline_text((124, body_y + 26), wrapped_body, fill=(235, 245, 255), font=font_body, spacing=14)
        else:
            draw.multiline_text((96, body_y), wrapped_body, fill=(195, 206, 224), font=font_body, spacing=16)

        # Alt Bar & Sayfa Noktaları
        draw.line([(96, height - 145), (width - 96, height - 145)], fill=(255, 255, 255, 30), width=2)
        draw.text((96, height - 112), "@aikisayol.ai  •  Kaydet & Paylaş", fill=(165, 176, 196), font=font_footer)

        for d_i in range(len(slides_data)):
            dx = width - 190 + d_i * 26
            col = accent if d_i == idx else (55, 62, 80)
            draw.ellipse([dx, height - 108, dx + 14, height - 94], fill=col)

        fname = f"carousel_slide_{idx + 1}.jpg"
        canvas.convert("RGB").save(fname, "JPEG", quality=95)
        output_files.append(fname)

    return output_files

def create_story_teaser_card(item: dict, output_path: str, slot_name: str):
    """Her yayınla birlikte Instagram Hikayede 'Link Çıkartması' ile paylaşılacak 1080x1920 kart üretir."""
    theme = SLOT_THEMES.get(slot_name, SLOT_THEMES["aksam"])
    accent = theme["accent"]
    topic = item.get("topic", "Yeni AI Aracı")
    hook = item.get("hook", "Bu ücretsiz yapay zeka aracını mutlaka dene!")

    width, height = 1080, 1920
    canvas = Image.new("RGBA", (width, height), (*theme["bg"], 255))
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([100, 220, width - 100, 1100], fill=theme["glow"])
    glow = glow.filter(ImageFilter.GaussianBlur(160))
    canvas = Image.alpha_composite(canvas, glow)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle([64, 220, width - 64, 1580], radius=42, fill=theme["surface"], outline=accent, width=3)

    font_badge = load_font(26, bold=True)
    font_hero = load_font(58, bold=True)
    font_sub = load_font(34, bold=False)
    font_sticker = load_font(28, bold=True)

    draw.rounded_rectangle([110, 280, 490, 340], radius=14, fill=accent)
    draw.text((136, 295), "YENİ PAYLAŞIM YAYINDA", fill=theme["accent_text"], font=font_badge)

    clean_hook = tr_upper(strip_unsupported_chars(hook))
    wrapped_hook = textwrap.fill(clean_hook, width=19)
    draw.multiline_text((110, 390), wrapped_hook, fill=(255, 255, 255), font=font_hero, spacing=18)

    hb = draw.multiline_textbbox((110, 390), wrapped_hook, font=font_hero, spacing=18)
    sub_y = hb[3] + 36
    sub_txt = strip_unsupported_chars(topic + " aracının doğrudan tıklanabilir linkini ve hazır komutunu Telegram kanalına sabitledim:")
    draw.multiline_text((110, sub_y), textwrap.fill(sub_txt, width=32), fill=(195, 206, 225), font=font_sub, spacing=14)

    # Instagram Link Çıkartması (Sticker) Hedef Alanı
    box_y1, box_y2 = 1140, 1340
    draw.rounded_rectangle([110, box_y1, width - 110, box_y2], radius=26, fill=(10, 13, 20), outline=accent, width=3)
    draw.text((150, box_y1 + 32), "DOĞRUDAN LİNK İÇİN AŞAĞIYA TIKLA", fill=accent, font=font_sticker)
    draw.text((150, box_y1 + 88), "[ BURAYA IG LINK ÇIKARTMASI EKLE ]", fill=(155, 165, 185), font=font_badge)

    draw.text((110, 1430), "@aikisayol.ai  •  Ücretsiz Yapay Zeka Kısayolları", fill=(175, 185, 205), font=font_badge)

    canvas.convert("RGB").save(output_path, "JPEG", quality=95)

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
    print("Bot başlatıldı (3'lü Trafik Motoru: Reels + Carousel + Story Link Kartı) -> Slot:", slot)
    item, _ = peek_queue(slot)
    topic_title = item.get("topic", slot + "_yayini")

    # 1. Telegram kanalına gönderiyi otomatik yayınla
    send_telegram_channel_message(item["tg_text"])

    # 2. Hikaye (Story) Direkt Link Kartını üret
    story_file = "story_card.jpg"
    create_story_teaser_card(item, story_file, slot_name=slot)

    hook_line = item.get("hook", item.get("s1", topic_title))
    base_cap = item.get("reels_cap", item.get("solution", ""))

    # 3. Öğle slotunda 4 sayfalık Kaydırmalı Post (Carousel), Sabah & Akşam slotlarında Viral Reels üret
    if slot == "ogle":
        slides = create_high_save_carousel(item, slot_name=slot)
        send_admin_carousel(slides, topic_title)
        ig_caption = (
            "📌 " + hook_line + "\n\n"
            "💡 " + topic_title + " şablonunu kaydetmeyi unutma, lazım olduğunda elinin altında olsun!\n\n"
            "📥 Tüm kopyala-yapıştır komut arşivini ve ücretsiz yapay zeka rehberini profildeki Telegram kanalına sabitledim (t.me/aikisayol)!\n"
            "💬 Bu şablonu denemek istiyorsan yoruma 'PROMPT' yaz 👇\n\n"
            "#yapayzeka #chatgpt #prompt #verimlilik #ai #teknoloji #girişimcilik"
        )
    else:
        create_silent_viral_reels(item, "reels_post.mp4", slot_name=slot)
        send_admin_video("reels_post.mp4", slot, topic_title)
        ig_caption = (
            "⚡ " + hook_line + "\n\n"
            "✅ Site: " + topic_title + " — " + base_cap + "\n\n"
            "📥 Doğrudan tıklanabilir linki ve '50+ Ücretsiz AI Kısayol Rehberi'ni profildeki Telegram kanalına sabitledim (t.me/aikisayol)!\n"
            "🔖 Kaybolmaması için sağ alttan kaydet, işine yarayacak arkadaşına gönder.\n"
            "💬 Bu siteyi daha önce duymuş muydun? Yoruma 'AI' yaz 👇\n\n"
            "#yapayzeka #ai #teknoloji #verimlilik #ücretsiz #girişimcilik #reels"
        )

    # 4. Tek dokunuşla kopyalanacak Instagram açıklamasını ve Hikaye Link Kartını DM'e gönder
    send_admin_message(ig_caption, parse_mode="")
    send_admin_story_card(story_file, topic_title)

    commit_queue_pop(slot)
    save_to_history(topic_title)
    print(slot.upper() + " çok formatlı trafik paketi tamamlandı: " + topic_title)
