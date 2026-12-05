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

# Ultra-Pro Stüdyo V2 Yüksek Kontrastlı Lüks Paletler
SLOT_THEMES = {
    "sabah": {
        "bg": (5, 7, 11),
        "card_bg": (12, 15, 24, 244),
        "accent": (255, 184, 0),         # Saf Altın
        "accent_light": (255, 232, 145),
        "accent_dark": (35, 24, 4),
        "glow_primary": (255, 175, 0, 95),
        "glow_secondary": (255, 95, 20, 55),
        "badges": [
            "GÜNÜN SEÇKİN AI ARACI",
            "10X HIZ & OTOMASYON",
            "VIP ERİŞİM TELEGRAM'DA"
        ],
        "series_tag": "AI KISAYOL  //  SABAH EDİSYONU"
    },
    "ogle": {
        "bg": (4, 8, 15),
        "card_bg": (10, 17, 30, 244),
        "accent": (0, 212, 255),         # Elektrik Siyan / Platin
        "accent_light": (175, 242, 255),
        "accent_dark": (4, 26, 36),
        "glow_primary": (0, 200, 255, 95),
        "glow_secondary": (88, 86, 214, 65),
        "badges": [
            "PRO KOMUT ŞABLONU",
            "KOPYALA & ANINDA ÇALIŞTIR",
            "TAM ŞABLON TELEGRAM'DA"
        ],
        "series_tag": "AI KISAYOL  //  PROMPT STÜDYOSU"
    },
    "aksam": {
        "bg": (7, 5, 12),
        "card_bg": (15, 12, 24, 244),
        "accent": (255, 77, 58),         # Lüks Kızıl / Amber
        "accent_light": (255, 195, 160),
        "accent_dark": (38, 10, 8),
        "glow_primary": (255, 65, 45, 100),
        "glow_secondary": (245, 166, 35, 60),
        "badges": [
            "VİRAL YAPAY ZEKA KEŞFİ",
            "ÜCRETSİZ & SINIRSIZ GÜÇ",
            "DOĞRUDAN LİNK TELEGRAM'DA"
        ],
        "series_tag": "AI KISAYOL  //  PRIME TIME"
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
    pts = [
        (cx, cy - r),
        (cx + int(r * 0.85), cy),
        (cx, cy + r),
        (cx - int(r * 0.85), cy)
    ]
    draw.polygon(pts, fill=color)

def draw_spark_icon(draw: ImageDraw.Draw, cx: int, cy: int, r: int, color: tuple):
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

def draw_hud_corners(draw: ImageDraw.Draw, x1: int, y1: int, x2: int, y2: int, color: tuple, length: int = 34, width: int = 4):
    """Kart köşelerine lazer kesim HUD nişangâh çizgileri ekler."""
    # Sol üst
    draw.line([(x1, y1 + length), (x1, y1), (x1 + length, y1)], fill=color, width=width)
    # Sağ üst
    draw.line([(x2 - length, y1), (x2, y1), (x2, y1 + length)], fill=color, width=width)
    # Sol alt
    draw.line([(x1, y2 - length), (x1, y2), (x1 + length, y2)], fill=color, width=width)
    # Sağ alt
    draw.line([(x2 - length, y2), (x2, y2), (x2, y2 - length)], fill=color, width=width)

def create_ultra_studio_canvas(width: int, height: int, theme: dict) -> Image.Image:
    base = Image.new("RGBA", (width, height), (*theme["bg"], 255))

    # Üç katmanlı sinematik sahne aydınlatması
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([width - 620, -280, width + 380, 720], fill=theme["glow_primary"])
    gdraw.ellipse([-360, height - 680, 560, height + 280], fill=theme["glow_secondary"])
    gdraw.ellipse([140, 520, width - 140, 1340], fill=(*theme["accent"], 28))
    glow = glow.filter(ImageFilter.GaussianBlur(150))
    base = Image.alpha_composite(base, glow)

    # Çift yoğunluklu mimari ızgara
    grid = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    grdraw = ImageDraw.Draw(grid)
    for x in range(0, width, 90):
        grdraw.line([(x, 0), (x, height)], fill=(255, 255, 255, 11), width=1)
    for y in range(0, height, 90):
        grdraw.line([(0, y), (width, y)], fill=(255, 255, 255, 11), width=1)
    # Kesişim noktalarına mikro ışık noktaları
    for x in range(90, width, 180):
        for y in range(90, height, 180):
            grdraw.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(*theme["accent"], 55))
    base = Image.alpha_composite(base, grid)

    return base

def draw_ultra_telemetry_card(draw: ImageDraw.Draw, step_num: int, theme: dict, width: int, y_top: int, tool_name: str):
    accent = theme["accent"]
    accent_light = theme["accent_light"]
    box_x1, box_x2 = 92, width - 92
    box_y2 = y_top + 215

    draw.rounded_rectangle(
        [box_x1, y_top, box_x2, box_y2],
        radius=28,
        fill=(8, 10, 16),
        outline=(*accent, 110),
        width=2
    )
    # Üst cam parlama çizgisi
    draw.line([(box_x1 + 32, y_top + 1), (box_x2 - 32, y_top + 1)], fill=accent_light, width=2)

    font_label = load_font(20, bold=True)
    font_main = load_font(26, bold=True)
    font_sub = load_font(20, bold=False)
    font_stat = load_font(34, bold=True)

    # Sağ üst canlı durum rozeti
    pill_x1 = box_x2 - 195
    draw.rounded_rectangle([pill_x1, y_top + 20, box_x2 - 22, y_top + 56], radius=12, fill=(*accent, 42), outline=accent, width=1)
    draw.ellipse([pill_x1 + 16, y_top + 32, pill_x1 + 28, y_top + 44], fill=accent_light)
    draw.text((pill_x1 + 38, y_top + 27), "FAZ 0" + str(step_num) + " / 03", fill=accent_light, font=font_label)

    draw_spark_icon(draw, box_x1 + 38, y_top + 38, 16, accent)

    if step_num == 1:
        draw.text((box_x1 + 66, y_top + 24), "VERİMLİLİK ANALİZİ", fill=accent_light, font=font_main)
        # Sol ve Sağ İstatistik Kutucukları
        mid_x = (box_x1 + box_x2) // 2
        draw.rounded_rectangle([box_x1 + 24, y_top + 74, mid_x - 10, box_y2 - 22], radius=16, fill=(18, 22, 34))
        draw.text((box_x1 + 42, y_top + 86), "MANUEL SÜRE", fill=(140, 148, 168), font=font_label)
        draw.text((box_x1 + 42, y_top + 122), "2+ SAAT", fill=(210, 215, 225), font=font_stat)

        draw.rounded_rectangle([mid_x + 10, y_top + 74, box_x2 - 24, box_y2 - 22], radius=16, fill=(*accent, 35), outline=accent, width=1)
