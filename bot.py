import os
import sys
import json
import math
import time
import wave
import random
import struct
import textwrap
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from PIL import Image, ImageDraw, ImageFont, ImageFilter

if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS

from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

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
ADMIN_CHAT_ID = get_secret("ADMIN_CHAT_ID", required=False)

IG_USER_ID = get_secret("IG_USER_ID", required=True)
IG_ACCESS_TOKEN = get_secret("IG_ACCESS_TOKEN", required=True)
GITHUB_REPO = os.environ.get("GITHUB_REPO", "enesscall06-cloud/ai-kisayol-bot").strip()

if not CHANNEL_ID.startswith("@") and not CHANNEL_ID.startswith("-100"):
    CHANNEL_ID = "@" + CHANNEL_ID

slot = sys.argv[1] if len(sys.argv) > 1 else "aksam"
mode = sys.argv[2] if len(sys.argv) > 2 else "prepare"

QUEUE_FILE = "kuyruk.json"
HISTORY_FILE = "gecmis.txt"

AUTO_MUSIC_URLS = [
    "https://upload.wikimedia.org/wikipedia/commons/4/4e/Broke_For_Free_-_Night_Owl.mp3",
    "https://upload.wikimedia.org/wikipedia/commons/c/c8/Kevin_MacLeod_-_Cipher.mp3",
    "https://upload.wikimedia.org/wikipedia/commons/5/53/Kevin_MacLeod_-_Electrodoodle.mp3",
    "https://upload.wikimedia.org/wikipedia/commons/9/96/Kevin_MacLeod_-_Ouroboros.mp3"
]

# Lüks SaaS & VIP Lansman Renk Paletleri
SLOT_THEMES = {
    "sabah": {
        "bg": (7, 8, 12),
        "card_bg": (14, 17, 26, 238),
        "accent": (245, 185, 66),        # Şampanya Altın
        "accent_light": (255, 224, 130),
        "glow_primary": (245, 185, 66, 75),
        "glow_secondary": (255, 115, 36, 45),
        "badges": [
            "GÜNÜN SEÇKİN AI ARACI",
            "10X HIZ & VERİMLİLİK",
            "VIP ERİŞİM TELEGRAM'DA"
        ],
        "series_tag": "AI KISAYOL  •  SABAH EDİSYONU"
    },
    "ogle": {
        "bg": (6, 9, 16),
        "card_bg": (12, 18, 32, 238),
        "accent": (56, 189, 248),        # Buzul Platin & Safir
        "accent_light": (165, 230, 255),
        "glow_primary": (56, 189, 248, 75),
        "glow_secondary": (99, 102, 241, 50),
        "badges": [
            "PROFESYONEL KOMUT ŞABLONU",
            "KOPYALA & ANINDA ÇALIŞTIR",
            "TAM ŞABLON TELEGRAM'DA"
        ],
        "series_tag": "AI KISAYOL  •  PRO PROMPT STÜDYOSU"
    },
    "aksam": {
        "bg": (9, 7, 13),
        "card_bg": (18, 14, 26, 238),
        "accent": (255, 140, 50),        # Lüks Kehribar & Kızıl Altın
        "accent_light": (255, 200, 140),
        "glow_primary": (255, 95, 45, 80),
        "glow_secondary": (235, 175, 55, 50),
        "badges": [
            "ÜCRETSİZ YAPAY ZEKA KEŞFİ",
            "SINIRSIZ ÜRETİM GÜCÜ",
            "DOĞRUDAN LİNK TELEGRAM'DA"
        ],
        "series_tag": "AI KISAYOL  •  PRIME TIME SEÇKİSİ"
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

def send_admin_alert(message: str):
    if not ADMIN_CHAT_ID:
        return
    base = "https://api.telegram.org"
    url = base + "/bot" + BOT_TOKEN + "/sendMessage"
    try:
        HTTP.post(url, json={
            "chat_id": ADMIN_CHAT_ID,
            "text": message,
            "parse_mode": "HTML"
        }, timeout=30)
    except Exception as e:
        print("Yönetici bildirimi gönderilemedi:", e)

def peek_queue(slot_name: str) -> tuple:
    if not os.path.exists(QUEUE_FILE):
        send_admin_alert("⚠️ <b>AI Kısayol Bot:</b> kuyruk.json dosyası bulunamadı!")
        raise RuntimeError("HATA: kuyruk.json bulunamadı")

    with open(QUEUE_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    items = data.get(slot_name, [])
    if not items:
        send_admin_alert("🚨 <b>Kuyruk Boşaldı!</b> " + slot_name.upper() + " için içerik kalmadı.")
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
    print("Kuyruk güncellendi -> Slot:", slot_name, "Konu:", item.get("topic"), "Kalan:", remaining)

    if remaining == 1:
        send_admin_alert("⏳ <b>Son 1 Gün Kaldı!</b> " + slot_name.upper() + " kuyruğunda 1 içerik kaldı.")
    elif remaining == 0:
        send_admin_alert("🏁 <b>Kuyruk Sıfırlandı!</b> " + slot_name.upper() + " kuyruğu bitti.")

def save_to_history(topic_summary: str):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(topic_summary.strip() + "\n")

def draw_diamond_icon(draw: ImageDraw.Draw, cx: int, cy: int, r: int, color: tuple):
    """Lüks elmas/yıldız vektör amblemi çizer."""
    pts = [
        (cx, cy - r),
        (cx + int(r * 0.85), cy),
        (cx, cy + r),
        (cx - int(r * 0.85), cy)
    ]
    draw.polygon(pts, fill=color)

def draw_spark_icon(draw: ImageDraw.Draw, cx: int, cy: int, r: int, color: tuple):
    """4 köşeli lüks yapay zeka yıldızı (AI Sparkle) çizer."""
    inner = int(r * 0.28)
    pts = [
        (cx, cy - r),
        (cx + inner, cy - inner),
        (cx + r, cy),
        (cx + inner, cy + inner),
        (cx, cy + r),
        (cx - inner, cy + inner),
        (cx - r, cy),
        (cx - inner, cy - inner)
    ]
    draw.polygon(pts, fill=color)

def create_luxury_studio_canvas(width: int, height: int, theme: dict) -> Image.Image:
    """Derinlikli sahne ışığı, ince mimari ızgara ve radyal parlama efektli lüks arka plan."""
    base = Image.new("RGBA", (width, height), (*theme["bg"], 255))

    # Çift katmanlı sinematik spot ışıkları
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([width - 580, -260, width + 360, 680], fill=theme["glow_primary"])
    gdraw.ellipse([-320, height - 620, 520, height + 260], fill=theme["glow_secondary"])
    gdraw.ellipse([180, 580, width - 180, 1280], fill=(*theme["accent"], 22))
    glow = glow.filter(ImageFilter.GaussianBlur(150))
    base = Image.alpha_composite(base, glow)

    # İnce mimari çizgi ızgarası (Subtle Luxury Grid)
    grid = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    grdraw = ImageDraw.Draw(grid)
    step = 90
    for x in range(0, width, step):
        grdraw.line([(x, 0), (x, height)], fill=(255, 255, 255, 9), width=1)
    for y in range(0, height, step):
        grdraw.line([(0, y), (width, y)], fill=(255, 255, 255, 9), width=1)
    base = Image.alpha_composite(base, grid)

    return base

def draw_luxury_telemetry_card(draw: ImageDraw.Draw, step_num: int, theme: dict, width: int, y_top: int, tool_name: str):
    """Kartın alt kısmında lüks performans ve hız karşılaştırma paneli çizer."""
    accent = theme["accent"]
    accent_light = theme["accent_light"]
    box_x1, box_x2 = 96, width - 96
    box_y2 = y_top + 195

    # İç lüks koyu cam kart + üst ince ışık çizgisi
    draw.rounded_rectangle(
        [box_x1, y_top, box_x2, box_y2],
        radius=26,
        fill=(10, 12, 18),
        outline=(*accent, 95),
        width=2
    )
    draw.line([(box_x1 + 28, y_top + 1), (box_x2 - 28, y_top + 1)], fill=accent_light, width=2)

    font_label = load_font(21, bold=True)
    font_main = load_font(26, bold=True)
    font_sub = load_font(20, bold=False)

    # Sağ üst VIP adım göstergesi
    pill_x1 = box_x2 - 175
    draw.rounded_rectangle([pill_x1, y_top + 22, box_x2 - 24, y_top + 58], radius=12, fill=(*accent, 38), outline=accent, width=1)
    draw.text((pill_x1 + 24, y_top + 29), "AŞAMA 0" + str(step_num) + " / 03", fill=accent_light, font=font_label)

    draw_spark_icon(draw, box_x1 + 38, y_top + 40, 16, accent)

    if step_num == 1:
        draw.text((box_x1 + 66, y_top + 26), "MANUEL YÖNTEM vs " + tr_upper(tool_name), fill=(245, 247, 252), font=font_main)
        # Karşılaştırma çubukları
        draw.text((box_x1 + 28, y_top + 82), "Klasik Süre: 2+ Saat", fill=(140, 148, 165), font=font_sub)
        draw.rounded_rectangle([box_x1 + 28, y_top + 112, box_x2 - 28, y_top + 126], radius=6, fill=(45, 50, 65))
        draw.text((box_x1 + 28, y_top + 138), "Yapay Zeka ile: 15 Saniye (Ücretsiz)", fill=accent_light, font=font_label)
        draw.rounded_rectangle([box_x1 + 28, y_top + 166, box_x1 + 220, y_top + 178], radius=6, fill=accent)

    elif step_num == 2:
        draw.text((box_x1 + 66, y_top + 26), "OTOMATİK İŞLEM PERFORMANSI", fill=accent_light, font=font_main)
        draw.text((box_x1 + 28, y_top + 78), "Tarayıcı tabanlı anında üretim • Kurulum veya kart gerekmez", fill=(175, 184, 202), font=font_sub)
        # Canlı yükselen performans grafiği (Sparkline)
        pts = [
            (box_x1 + 32, y_top + 165),
            (box_x1 + 170, y_top + 152),
            (box_x1 + 310, y_top + 158),
            (box_x1 + 460, y_top + 132),
            (box_x1 + 620, y_top + 136),
            (box_x2 - 36, y_top + 108)
        ]
        draw.line(pts, fill=accent, width=5)
        for px, py in pts:
            draw.ellipse([px - 6, py - 6, px + 6, py + 6], fill=accent_light)

    else:
        draw.text((box_x1 + 66, y_top + 26), "VIP ERİŞİM KANALI: t.me/aikisayol", fill=accent_light, font=font_main)
        draw.text((box_x1 + 28, y_top + 78), "Aracın doğrudan linki ve hazır komut şablonu sabitlendi.", fill=(185, 194, 212), font=font_sub)
        draw.rounded_rectangle([box_x1 + 28, y_top + 124, box_x2 - 28, y_top + 172], radius=14, fill=(*accent, 35), outline=accent, width=1)
        draw.text((box_x1 + 52, y_top + 136), "PROFİLDEKİ BAĞLANTIDAN TEK TIKLA ULAŞ", fill=(255, 255, 255), font=font_label)

def render_luxury_reels_frame(
    badge: str,
    active_chunk_idx: int,
    chunks: list,
    step_num: int,
    total_steps: int,
    img_path: str,
    tool_name: str,
    theme: dict
):
    width, height = 1080, 1920
    canvas = create_luxury_studio_canvas(width, height, theme)
    accent = theme["accent"]
    accent_light = theme["accent_light"]

    # Dış Çerçeve Parlaması (Ambient Card Glow)
    card_glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    cgdraw = ImageDraw.Draw(card_glow)
    cgdraw.rounded_rectangle([46, 198, width - 46, 1650], radius=46, outline=(*accent, 85), width=8)
    card_glow = card_glow.filter(ImageFilter.GaussianBlur(18))
    canvas = Image.alpha_composite(canvas, card_glow)

    # Ana Lüks Cam Panel
    panel = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(panel)
    pdraw.rounded_rectangle([54, 204, width - 54, 1644], radius=44, fill=theme["card_bg"], outline=(255, 255, 255, 45), width=2)
    # Üst kenar altın/platin metalik parlama çizgisi
    pdraw.line([(130, 205), (width - 130, 205)], fill=accent_light, width=3)
    canvas = Image.alpha_composite(canvas, panel)

    draw = ImageDraw.Draw(canvas)

    # Üst Hikaye / Sahne İlerleme Çubukları
    seg_gap = 18
    seg_w = (width - 156 - (seg_gap * (total_steps - 1))) // total_steps
    for s in range(total_steps):
        sx = 78 + s * (seg_w + seg_gap)
        fill_col = accent if s < step_num else (45, 50, 64)
        draw.rounded_rectangle([sx, 152, sx + seg_w, 164], radius=6, fill=fill_col)

    # Üst Seri Etiketi (Lüks Dergi / Lansman Başlığı)
    font_series = load_font(21, bold=True)
    draw_diamond_icon(draw, 108, 256, 10, accent)
    draw.text((130, 244), theme["series_tag"], fill=(175, 184, 204), font=font_series)

    # Kategori Rozeti (Altın/Platin Konturlu Lüks Etiket)
    clean_badge = tr_upper(strip_unsupported_chars(badge))
    font_badge = load_font(26, bold=True)
    badge_bbox = draw.textbbox((0, 0), clean_badge, font=font_badge)
    badge_w = (badge_bbox[2] - badge_bbox[0]) + 60
    draw.rounded_rectangle([96, 304, 96 + badge_w, 368], radius=14, fill=accent)
    draw.text((126, 321), clean_badge, fill=(10, 12, 16), font=font_badge)

    # Dev Araç Adı Başlığı + AI Yıldızı
    clean_tool = strip_unsupported_chars(tool_name)
    draw_spark_icon(draw, 114, 422, 18, accent_light)
    font_tool = load_font(36, bold=True)
    draw.text((146, 402), tr_upper(clean_tool), fill=accent_light, font=font_tool)

    # İnce ayırıcı altın çizgi
    draw.line([(96, 466), (width - 96, 466)], fill=(255, 255, 255, 28), width=2)

    # Dinamik Karaoke Metin Blokları (Çift Katmanlı Işık Efektli + Sıfır Taşma)
    font_active = load_font(60, bold=True)
    font_inactive = load_font(50, bold=True)

    cur_y = 502
    for c_idx, chunk in enumerate(chunks):
        is_active = (c_idx == active_chunk_idx)
        clean_chunk = tr_upper(strip_unsupported_chars(chunk))
        wrapped = textwrap.fill(clean_chunk, width=18 if is_active else 21)
        fnt = font_active if is_active else font_inactive

        bbox = draw.multiline_textbbox((0, 0), wrapped, font=fnt, spacing=18)
        text_h = bbox[3] - bbox[1]
        pad_v = 24 if is_active else 10
        block_h = text_h + (pad_v * 2)

        if is_active:
            # Aktif kutunun arkasında yumuşak parlama
            glow_box = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            gbdraw = ImageDraw.Draw(glow_box)
            gbdraw.rounded_rectangle([84, cur_y - 6, width - 84, cur_y + block_h + 6], radius=28, fill=(*accent, 90))
            glow_box = glow_box.filter(ImageFilter.GaussianBlur(16))
            canvas = Image.alpha_composite(canvas, glow_box)
            draw = ImageDraw.Draw(canvas)

            # Lüks koyu iç dolgulu, kalın altın/platin çerçeveli aktif blok
            draw.rounded_rectangle(
                [92, cur_y, width - 92, cur_y + block_h],
                radius=24,
                fill=(22, 26, 38),
                outline=accent,
                width=4
            )
            # Sol kenar kalın vurgu şeridi
            draw.rounded_rectangle([92, cur_y + 14, 106, cur_y + block_h - 14], radius=6, fill=accent_light)
            draw.multiline_text((130, cur_y + pad_v - 4), wrapped, fill=(255, 255, 255), font=fnt, spacing=18)
        else:
            draw.multiline_text((124, cur_y + pad_v), wrapped, fill=(130, 140, 162), font=fnt, spacing=16)

        cur_y += block_h + 18

    # Orta-Alt Lüks Telemetri & Karşılaştırma Kartı
    draw_luxury_telemetry_card(draw, step_num, theme, width, y_top=1225, tool_name=clean_tool)

    # Alt İmza ve VIP Telegram Yönlendirmesi
    font_cta = load_font(28, bold=True)
    font_brand = load_font(23, bold=True)
    draw.line([(96, 1455), (width - 96, 1455)], fill=(255, 255, 255, 32), width=2)
    draw_diamond_icon(draw, 112, 1502, 12, accent)
    draw.text((138, 1486), "DOĞRUDAN LİNK PROFİLDEKİ TELEGRAM'DA", fill=accent_light, font=font_cta)
    draw.text((96, 1546), "@aikisayol.ai   •   Kaydet & Ekibinle Paylaş", fill=(180, 188, 208), font=font_brand)

    canvas.convert("RGB").save(img_path, "JPEG", quality=95)

def split_into_karaoke_chunks(text: str, words_per_chunk: int = 4) -> list:
    words = text.strip().split()
    if len(words) <= words_per_chunk:
        return [text.strip()]
    chunks = [" ".join(words[i:i + words_per_chunk]) for i in range(0, len(words), words_per_chunk)]
    if len(chunks) > 1 and len(chunks[-1].split()) == 1:
        chunks[-2] = chunks[-2] + " " + chunks[-1]
        chunks.pop()
    return chunks[:4]

def fetch_automatic_background_track(duration_sec: float, scene_transitions: list) -> AudioFileClip:
    candidates = AUTO_MUSIC_URLS[:]
    random.shuffle(candidates)
    headers = {"User-Agent": "AIKisayolBot/1.0 (https://t.me/aikisayol)"}

    for url in candidates:
        try:
            r = HTTP.get(url, headers=headers, timeout=25)
            if r.ok and len(r.content) > 50000:
                with open("auto_track.mp3", "wb") as f:
                    f.write(r.content)
                clip = AudioFileClip("auto_track.mp3")
                start_offset = 15.0 if clip.duration > (duration_sec + 16.0) else 0.0
                if clip.duration >= duration_sec + start_offset:
                    sub = clip.subclip(start_offset, start_offset + duration_sec)
                else:
                    sub = clip.audio_loop(duration=duration_sec)
                return sub.volumex(0.65)
        except Exception:
            pass

    sample_rate = 22050
    total_samples = int(duration_sec * sample_rate)
    with wave.open("bg_music.wav", "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(total_samples):
            t = i / sample_rate
            beat_env = math.exp(-5.5 * (t % 0.45))
            bass = math.sin(2 * math.pi * 65.41 * t) * 0.55 * beat_env
            chord = math.sin(2 * math.pi * 130.81 * t) * 0.20 + math.sin(2 * math.pi * 196.00 * t) * 0.14
            whoosh = 0.0
            for tr in scene_transitions:
                if 0.0 <= (t - tr) <= 0.22:
                    prog = (t - tr) / 0.22
                    freq = 260.0 + 740.0 * prog
                    whoosh += math.sin(2 * math.pi * freq * t) * math.sin(math.pi * prog) * 0.42
            val = int(max(-32767, min(32767, (bass + chord + whoosh) * 32767 * 0.24)))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(frames)
    return AudioFileClip("bg_music.wav").set_duration(duration_sec)

def create_pro_autonomous_reels(scenes: list, output_video: str, tool_name: str, slot_name: str):
    theme = SLOT_THEMES.get(slot_name, SLOT_THEMES["aksam"])
    badges = theme["badges"]
    clips = []
    transition_times = []
    elapsed = 0.0

    for idx, text in enumerate(scenes):
        if idx > 0:
            transition_times.append(elapsed)

        chunks = split_into_karaoke_chunks(text, words_per_chunk=4)
        chunk_dur = 1.25
        sub_clips = []

        for c_idx in range(len(chunks)):
            frame_file = f"scene_{idx}_chunk_{c_idx}.jpg"
            render_luxury_reels_frame(
                badge=badges[idx],
                active_chunk_idx=c_idx,
                chunks=chunks,
                step_num=idx + 1,
                total_steps=len(scenes),
                img_path=frame_file,
                tool_name=tool_name,
                theme=theme
            )
            sub_clip = (
                ImageClip(frame_file)
                .set_duration(chunk_dur)
                .resize(lambda t, base_z=1.0 + 0.015 * c_idx: base_z + 0.025 * (t / chunk_dur))
                .set_position("center")
            )
            sub_clips.append(sub_clip)

        scene_video = concatenate_videoclips(sub_clips, method="compose")
        clips.append(scene_video)
        elapsed += len(chunks) * chunk_dur

    video_concat = concatenate_videoclips(clips, method="compose")
    bg_audio = fetch_automatic_background_track(video_concat.duration, transition_times)

    final_video = video_concat.set_audio(bg_audio)
    final_video.write_videofile(output_video, fps=24, codec="libx264", audio_codec="aac", verbose=False, logger=None)

def extract_direct_reels_data(item: dict) -> tuple:
    topic = item.get("topic", "AI Kısayol")
    if "hook" in item and "solution" in item:
        scenes = [
            topic + ": " + item["hook"],
            item["solution"],
            topic + " aracının doğrudan linki profildeki Telegram kanalımızda!"
        ]
        cap = item.get("reels_cap", topic + " ile işlerini 10 kat hızlandır!")
    elif "s1" in item and "s2" in item:
        scenes = [
            item["s1"],
            item["s2"],
            topic + " aracının doğrudan linki profildeki Telegram kanalımızda!"
        ]
        cap = item.get("reels_cap") or item.get("ig_cap") or (topic + " ile işlerini hızlandır!")
    else:
        s1 = item.get("ig_title", topic + " ile tanış!")
        s2 = item.get("ig_summary", "İşini 10 kat hızlandıran ücretsiz yapay zeka aracı.")
        s3 = topic + " aracının doğrudan linki profildeki Telegram kanalımızda!"
        scenes = [s1, s2, s3]
        cap = "⚡ " + topic + " — " + s1 + "\n\n" + s2

    return scenes, cap, topic

def send_telegram_message(text: str):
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
            print("Telegram gönderim denemesi", attempt, "başarısız:", e)
            if attempt == 4:
                raise
            time.sleep(3)

def wait_for_media_ready(creation_id: str, max_attempts: int = 18):
    graph_base = "https://graph.facebook.com"
    status_url = graph_base + "/v21.0/" + creation_id
    for i in range(max_attempts):
        r = HTTP.get(status_url, params={
            "fields": "status_code,status",
            "access_token": IG_ACCESS_TOKEN
        }, timeout=30)
        if r.ok:
            data = r.json()
            status = data.get("status_code")
            print("Medya işleme durumu:", i + 1, "/", max_attempts, status)
            if status == "FINISHED":
                return True
            if status == "ERROR":
                print("Instagram medya işleme hatası:", data)
                return False
        time.sleep(10)
    return False

def publish_reels_to_instagram():
    with open("ig_caption.txt", "r", encoding="utf-8") as f:
        caption = f.read().strip()

    graph_base = "https://graph.facebook.com"
    raw_base = "https://raw.githubusercontent.com"
    create_url = graph_base + "/v21.0/" + IG_USER_ID + "/media"
    ts = int(time.time())

    video_url = raw_base + "/" + GITHUB_REPO + "/main/reels_post.mp4?v=" + str(ts)
    print("Reels Video URL:", video_url)
    payload = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption,
        "share_to_feed": "true",
        "access_token": IG_ACCESS_TOKEN
    }

    r1 = HTTP.post(create_url, data=payload, timeout=30)
    if not r1.ok:
        print("INSTAGRAM REELS KONTEYNER HATASI:", r1.status_code, r1.text)
        raise RuntimeError("Instagram Reels konteyner hatası: " + r1.text)
    creation_id = r1.json()["id"]

    if not wait_for_media_ready(creation_id):
        raise RuntimeError("Reels zaman aşımına uğradı veya işlenemedi.")

    publish_url = graph_base + "/v21.0/" + IG_USER_ID + "/media_publish"
    r2 = HTTP.post(publish_url, data={
        "creation_id": creation_id,
        "access_token": IG_ACCESS_TOKEN
    }, timeout=30)
    if not r2.ok:
        print("INSTAGRAM REELS YAYINLAMA HATASI:", r2.status_code, r2.text)
        raise RuntimeError("Instagram Reels yayınlama hatası: " + r2.text)

    print("Instagram Lüks Pro Reels başarıyla yayınlandı!")

if __name__ == "__main__":
    print("Bot başlatıldı (100% Otomatik Lüks Pro Reels Modu) -> Slot:", slot, "Mod:", mode)
    if mode == "prepare":
        item, _ = peek_queue(slot)
        topic_title = item.get("topic", slot + "_yayini")

        scenes, base_cap, tool_label = extract_direct_reels_data(item)
        create_pro_autonomous_reels(scenes, "reels_post.mp4", tool_name=tool_label, slot_name=slot)

        full_caption = (
            "⚡ " + tool_label + " — " + base_cap + "\n\n"
            "🔗 Aracın doğrudan tıklanabilir linki ve hazır komut şablonu profildeki Telegram kanalımızda (t.me/aikisayol)! 📲\n"
            "🔖 Daha sonra kullanmak için sağ alttan kaydetmeyi unutma.\n"
            "💬 Sen de en sevdiğin yapay zeka aracını yoruma yaz! 👇\n\n"
            "#yapayzeka #ai #teknoloji #reels #verimlilik #ücretsiz"
        )
        with open("ig_caption.txt", "w", encoding="utf-8") as f:
            f.write(full_caption)

        send_telegram_message(item["tg_text"])
        commit_queue_pop(slot)
        save_to_history(topic_title)
        print(slot.upper() + " Lüks Pro Reels hazırlandı: " + topic_title)

    elif mode == "publish_ig":
        if os.path.exists("reels_post.mp4"):
            publish_reels_to_instagram()
        else:
            print("Yayınlanacak reels_post.mp4 dosyası bulunamadı.")
