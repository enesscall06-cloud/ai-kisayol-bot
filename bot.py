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
    """Anlık SSL ve ConnectionResetError(104) kopmalarında otomatik 4 kez yeniden dener."""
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
        print(f"HATA: '{name}' adlı GitHub Secret boş veya eksik!")
        sys.exit(1)
    return val

BOT_TOKEN = get_secret("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = get_secret("TELEGRAM_CHANNEL_ID")
ADMIN_CHAT_ID = get_secret("ADMIN_CHAT_ID", required=False)

IG_USER_ID = get_secret("IG_USER_ID", required=False)
IG_ACCESS_TOKEN = get_secret("IG_ACCESS_TOKEN", required=False)
GITHUB_REPO = os.environ.get("GITHUB_REPO", "enesscall06-cloud/ai-kisayol-bot").strip()

if not CHANNEL_ID.startswith("@") and not CHANNEL_ID.startswith("-100"):
    CHANNEL_ID = f"@{CHANNEL_ID}"

slot = sys.argv[1] if len(sys.argv) > 1 else "aksam"
mode = sys.argv[2] if len(sys.argv) > 2 else "prepare"

QUEUE_FILE = "kuyruk.json"
HISTORY_FILE = "gecmis.txt"

AUTO_MUSIC_URLS = [
    "https://upload.wikimedia.org/wikipedia/commons/4/4e/Broke_For_Free_-_Night_Owl.mp3",
    "https://upload.wikimedia.org/wikipedia/commons/c/c8/Kevin_MacLeod_-_Cipher.mp3",
    "https://upload.wikimedia.org/wikipedia/commons/1/14/Kevin_MacLeod_-_Impact_Moderato.mp3",
    "https://upload.wikimedia.org/wikipedia/commons/5/53/Kevin_MacLeod_-_Electrodoodle.mp3",
    "https://upload.wikimedia.org/wikipedia/commons/9/96/Kevin_MacLeod_-_Ouroboros.mp3"
]

SLOT_THEMES = {
    "sabah": {
        "bg": (10, 12, 17),
        "panel": (18, 22, 32, 235),
        "accent": (255, 107, 0),
        "glow": (255, 107, 0, 75),
        "badges": ["GÜNÜN ÜCRETSİZ AI ARACI ☀️", "İŞİNİ 10X HIZLANDIR ⚡", "LİNK PROFİLDEKİ TELEGRAM'DA 🔗"],
        "window_prefix": "ai-kisayol.app / "
    },
    "ogle": {
        "bg": (9, 13, 24),
        "panel": (16, 24, 42, 235),
        "accent": (245, 176, 65),
        "glow": (245, 176, 65, 70),
        "badges": ["KOPYALA & YAPIŞTIR KOMUT 🧠", "BU ŞABLONU DENEMELİSİN ⚡", "TAM METİN TELEGRAM'DA 🔗"],
        "window_prefix": "prompt-studio.ai / "
    },
    "aksam": {
        "bg": (12, 10, 16),
        "panel": (22, 19, 30, 235),
        "accent": (255, 59, 48),
        "glow": (255, 59, 48, 75),
        "badges": ["BUNU BİLİYOR MUYDUN? 🔥", "ÜCRETSİZ YAPAY ZEKA ⚡", "DOĞRUDAN LİNK TELEGRAM'DA 🔗"],
        "window_prefix": "viral-ai.tools / "
    }
}

def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/montserrat/Montserrat-ExtraBold.ttf",
            "/usr/share/fonts/truetype/montserrat/Montserrat-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/montserrat/Montserrat-Medium.ttf",
            "/usr/share/fonts/truetype/montserrat/Montserrat-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def send_admin_alert(message: str):
    if not ADMIN_CHAT_ID:
        return
    base = "https://" + "api.telegram.org"
    url = f"{base}/bot{BOT_TOKEN}/sendMessage"
    try:
        HTTP.post(url, json={
            "chat_id": ADMIN_CHAT_ID,
            "text": message,
            "parse_mode": "HTML"
        }, timeout=30)
    except Exception as e:
        print(f"Yönetici uyarısı gönderilemedi: {e}")

def peek_queue(slot_name: str) -> tuple:
    """İçeriği silmeden önce okur; yayın başarılı olursa commit_queue_pop ile kuyruktan düşer."""
    if not os.path.exists(QUEUE_FILE):
        send_admin_alert("⚠️ <b>AI Kısayol Bot Uyarısı:</b> <code>kuyruk.json</code> dosyası bulunamadı!")
        raise RuntimeError(f"HATA: '{QUEUE_FILE}' dosyası bulunamadı!")

    with open(QUEUE_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    items = data.get(slot_name, [])
    if not items:
        send_admin_alert(f"🚨 <b>Kuyruk Boşaldı!</b>\n\n<b>{slot_name.upper()}</b> yayını için içerik kalmadı. Yeni 7 günlük <code>kuyruk.json</code> paketini yükle.")
        raise RuntimeError(f"
