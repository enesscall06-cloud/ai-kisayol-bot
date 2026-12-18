import os
import re
import sys
import html
import json
import math
import time
import wave
import random
import struct
import asyncio
import textwrap
import subprocess
from datetime import datetime, timezone, timedelta
from io import BytesIO
from urllib.parse import quote, unquote
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

try:
    import numpy as np
except ImportError:
    np = None

try:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    if not hasattr(Image, "ANTIALIAS"):
        Image.ANTIALIAS = Image.Resampling.LANCZOS
except ImportError:
    Image = ImageDraw = ImageFont = ImageFilter = None

try:
    from moviepy.editor import (
        ImageClip,
        AudioFileClip,
        VideoFileClip,
        VideoClip,
        CompositeVideoClip,
        CompositeAudioClip,
        concatenate_videoclips,
        vfx
    )
except ImportError:
    ImageClip = AudioFileClip = VideoFileClip = VideoClip = None
    CompositeVideoClip = CompositeAudioClip = concatenate_videoclips = vfx = None


def ensure_edge_tts():
    try:
        import edge_tts
        return edge_tts
    except ImportError:
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "edge-tts"])
            import edge_tts
            return edge_tts
        except Exception as e:
            print("Bilgi: edge-tts yüklenemedi, müzik moduna geçiliyor:", e)
            return None


EDGE_TTS = ensure_edge_tts()


def create_resilient_session() -> requests.Session:
    session = requests.Session()
    retry_strategy = Retry(
        total=3,
        backoff_factor=1.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["HEAD", "GET", "POST", "OPTIONS"]
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def create_fast_session() -> requests.Session:
    session = requests.Session()
    retry_strategy = Retry(total=0)
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


HTTP = create_resilient_session()
FAST_HTTP = create_fast_session()


def detect_tr_slot_by_clock() -> str:
    tr_now = datetime.now(timezone.utc) + timedelta(hours=3)
    hr = tr_now.hour
    if 5 <= hr < 11:
        return "sabah"
    elif 11 <= hr < 17:
        return "ogle"
    return "aksam"


raw_slot = sys.argv[1].strip().lower() if len(sys.argv) > 1 and sys.argv[1].strip() else ""
slot = raw_slot if raw_slot in ("sabah", "ogle", "aksam") else detect_tr_slot_by_clock()
mode = sys.argv[2].strip().lower() if len(sys.argv) > 2 else "prepare"


def get_secret(name: str, required: bool = True) -> str:
    val = os.environ.get(name, "").strip()
    if required and not val:
        print("HATA: Eksik GitHub Secret -> " + name)
        sys.exit(1)
    return val


BOT_TOKEN = get_secret("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = get_secret("TELEGRAM_CHANNEL_ID", required=(mode not in ("s4s", "reply-comments", "pinned-covers")))
ADMIN_CHAT_ID = get_secret("ADMIN_CHAT_ID", required=False)
GEMINI_API_KEY = get_secret("GEMINI_API_KEY", required=False)
PEXELS_API_KEY = get_secret("PEXELS_API_KEY", required=False)

IG_USER_ID = get_secret("IG_USER_ID", required=False)
IG_ACCESS_TOKEN = get_secret("IG_ACCESS_TOKEN", required=False)
GITHUB_REPO = os.environ.get("GITHUB_REPO", "enesscall06-cloud/ai-kisayol-bot").strip()

if CHANNEL_ID and not CHANNEL_ID.startswith("@") and not CHANNEL_ID.startswith("-100"):
    CHANNEL_ID = "@" + CHANNEL_ID

QUEUE_FILE = "kuyruk.json"
HISTORY_FILE = "gecmis.txt"
HISTORY_DETAIL_FILE = "gecmis_detay.json"
EPISODE_COUNTER_FILE = "episode_counter.txt"
INSIGHTS_FILE = "insights_summary.json"
AFFILIATE_FILE = "affiliate_links.json"
S4S_VISITED_FILE = "s4s_gecmis.txt"
S4S_REPORTED_FILE = "s4s_raporlanan.txt"
IG_REPLIED_COMMENTS_FILE = "ig_replied_comments.txt"
PENDING_FILE = "pending_post.json"
CAROUSEL_PENDING_FILE = "carousel_pending.json"
REELS_OUTPUT = "reels_output.mp4"
STORY_OUTPUT = "story_output.jpg"
COVER_OUTPUT = "cover_output.jpg"

PIN_COVERS = [
    ("pin_1_start.jpg", "BURADAN BAŞLA", "AI KISAYOL NEDİR? GÜNDE 2 SAAT KAZANDIRAN ARAÇLAR"),
    ("pin_2_top5.jpg", "EN İYİ 5 ARAÇ", "MUTLAKA KAYDETMEN GEREKEN ÜCRETSİZ AI ARŞİVİ"),
    ("pin_3_prompts.jpg", "DEV PROMPT PAKETİ", "KOPYALA-YAPIŞTIR HAZIR YAPAY ZEKA KOMUTLARI")
]

DEFAULT_AFFILIATE_MAP = {
    "elevenlabs.io": "",
    "gamma.app": "",
    "heygen.com": "",
    "make.com": "",
    "perplexity.ai": "",
    "pictory.ai": "",
    "opus.pro": "",
    "synthesia.io": "",
    "descript.com": "",
    "invideo.io": "",
    "canva.com": ""
}

AUTO_MUSIC_URLS = [
    "https://upload.wikimedia.org/wikipedia/commons/4/4e/Broke_For_Free_-_Night_Owl.mp3",
    "https://upload.wikimedia.org/wikipedia/commons/c/c8/Kevin_MacLeod_-_Cipher.mp3",
    "https://upload.wikimedia.org/wikipedia/commons/5/53/Kevin_MacLeod_-_Electrodoodle.mp3",
    "https://upload.wikimedia.org/wikipedia/commons/9/96/Kevin_MacLeod_-_Ouroboros.mp3"
]

DYNAMIC_COLOR_PALETTES = [
    {
        "name": "Altın Sarısı",
        "bg": (8, 11, 18),
        "surface": (17, 23, 36),
        "accent": (255, 204, 0),
        "accent_text": (10, 11, 15),
        "secondary": (0, 230, 118),
        "glow": (255, 204, 0, 90),
    },
    {
        "name": "Elektrik Camgöbeği",
        "bg": (7, 13, 22),
        "surface": (15, 25, 42),
        "accent": (0, 229, 255),
        "accent_text": (6, 12, 20),
        "secondary": (255, 204, 0),
        "glow": (0, 229, 255, 90),
    },
    {
        "name": "Neon Zümrüt",
        "bg": (7, 16, 13),
        "surface": (14, 30, 24),
        "accent": (0, 230, 118),
        "accent_text": (6, 16, 12),
        "secondary": (0, 229, 255),
        "glow": (0, 230, 118, 90),
    },
    {
        "name": "Siber Mor",
        "bg": (12, 8, 22),
        "surface": (23, 16, 40),
        "accent": (179, 102, 255),
        "accent_text": (255, 255, 255),
        "secondary": (0, 229, 255),
        "glow": (179, 102, 255, 95),
    },
    {
        "name": "Turuncu Enerji",
        "bg": (16, 10, 7),
        "surface": (30, 19, 14),
        "accent": (255, 122, 0),
        "accent_text": (12, 8, 5),
        "secondary": (255, 214, 10),
        "glow": (255, 122, 0, 95),
    },
    {
        "name": "Kraliyet Mavisi",
        "bg": (7, 11, 24),
        "surface": (14, 22, 46),
        "accent": (56, 152, 255),
        "accent_text": (255, 255, 255),
        "secondary": (0, 230, 118),
        "glow": (56, 152, 255, 95),
    },
    {
        "name": "Limon Yeşili",
        "bg": (10, 15, 8),
        "surface": (20, 29, 16),
        "accent": (163, 255, 18),
        "accent_text": (10, 15, 8),
        "secondary": (0, 229, 255),
        "glow": (163, 255, 18, 90),
    },
    {
        "name": "Yakut Kırmızısı",
        "bg": (13, 8, 16),
        "surface": (24, 16, 30),
        "accent": (255, 64, 92),
        "accent_text": (255, 255, 255),
        "secondary": (0, 230, 118),
        "glow": (255, 64, 92, 95),
    }
]

SLOT_TAGS = {
    "sabah": "ÜCRETSİZ AI ARACI",
    "ogle": "KOPYALA & ÇALIŞTIR",
    "aksam": "VİRAL AI KISAYOLU"
}

FALLBACK_ITEMS = {
    "sabah": {
        "topic": "Napkin AI",
        "url": "https://www.napkin.ai",
        "hook": "Yazdığın metni saniyeler içinde profesyonel infografiğe çeviren site",
        "solution": "Napkin AI ile ders notlarını ve iş metinlerini tek tıkla akış şemasına dönüştür.",
        "voice_scenes": [
            "Uzun metinleri saniyeler içinde profesyonel infografiklere çeviren ücretsiz bir yapay zeka çıktı.",
            "Aracın adı Napkin AI. Metnini yapıştırıyorsun ve sana onlarca hazır diyagram tasarımı sunuyor.",
            "Hazır komutları açıklamaya bıraktım. Kaydetmeyi unutma, yoruma AI yaz linki göndereyim ve sonraki bölümü kaçırmamak için takip et."
        ],
        "ig_caption": "Uzun metinleri tek tıkla profesyonel infografiklere dönüştüren ücretsiz araç: Napkin AI ⚡\n\n📌 3 Hazır Kullanım Komutu:\n1) \"Bu 5 adımlı iş sürecini oklarla ilerleyen bir diyagrama çevir.\"\n2) \"Bu ders özetini karşılaştırmalı tablo ve ikonlarla görselleştir.\"\n3) \"Sunumum için bu verileri modern bir zaman çizelgesi haline getir.\"\n\n💾 Kaybetmemek için kaydet, link için yoruma AI yaz!\n⚡ Yarınki yeni bölümü kaçırmamak için @aikisayol.ai profilini takip et.",
        "first_comment": "🔗 Doğrudan site linki ve ücretsiz arşivimiz profildeki Telegram kanalımızda (t.me/aikisayol) sabitlendi! Linki DM'den almak için yoruma AI yazabilirsin ⚡",
        "poll_q": "Napkin AI'yi en çok hangi işinde kullanırsın?",
        "poll_opts": ["Sunum & İş Raporu", "İçerik & Sosyal Medya", "Ders Notu & Özet", "Merak ettim deneyeceğim"],
        "tg_text": "☀️ <b>ÜCRETSİZ AI ARACI: Napkin AI</b>\n\nNe yapar: Metinleri tek tıkla düzenlenebilir infografik ve diyagramlara çevirir.\nÜcretsiz plan: Haftalık ücretsiz tasarım kredisi.\n\n📋 <b>Örnek Metin:</b>\n<code>Bir müşterinin web sitesine girişinden satın alma aşamasına kadar geçen 4 adımlı satış hunisi.</code>"
    },
    "ogle": {
        "topic": "Pareto 80/20 Hızlı Öğrenme Komutu",
        "url": "",
        "hook": "Herhangi bir konuyu 5 dakikada öğreten kopyala-yapıştır AI komutu",
        "solution": "80/20 öğrenme komutuyla yeni bir beceriyi saatlerce video izlemeden kavra.",
        "voice_scenes": [
            "Yeni bir konuyu saatlerce video izlemeden beş dakikada öğrenmeni sağlayacak bir yapay zeka komutu var.",
            "Konumuz Pareto öğrenme tekniği. Açıklamadaki komutu kopyalayıp ChatGPT veya Gemini'ye yapıştırman yeterli.",
            "Kaybetmemek için videoyu kaydet ve yarınki yeni kısayolu kaçırmamak için takip etmeyi unutma."
        ],
        "ig_caption": "Herhangi bir konuyu 5 dakikada öğreten Pareto (80/20) yapay zeka komutu ⚡\n\n📌 Kopyala-Yapıştır Komut:\n\"Bana [KONU] konusunu sıfırdan öğret. Önce konunun %80'ini anlamamı sağlayacak en kritik %20'lik temel prensipleri maddeler halinde özetle. Ardından günlük hayattan somut bir benzetmeyle açıkla ve beni test etmek için 3 uygulamalı soru sor.\"\n\n💾 Kaybetmemek için kaydet!\n⚡ Yarınki yeni bölümü kaçırmamak için @aikisayol.ai profilini takip et.",
        "first_comment": "📋 Komutu tek tıkla kopyalamak için profildeki Telegram kanalımıza (t.me/aikisayol) göz atabilirsin! Devamı için yoruma AI yaz ⚡",
        "poll_q": "Yarın öğle saatinde hangi alanda hazır komut gelsin?",
        "poll_opts": ["İçerik Üretimi & Reels", "E-Ticaret & Satış", "Ders & Yabancı Dil", "Otomasyon & Kodlama"],
        "tg_text": "🧠 <b>ÖĞLE KISAYOLU: Pareto 80/20 Hızlı Öğrenme Komutu</b>\n\n📋 <b>Kopyala & Yapıştır Prompt:</b>\n<code>Bana [KONU YAZ] konusunu sıfırdan öğret. Önce konunun %80'ini anlamamı sağlayacak en kritik %20'lik temel prensipleri maddeler halinde özetle. Ardından 12 yaşındaki birine anlatır gibi somut bir benzetmeyle açıkla ve beni test etmek için 3 uygulamalı soru sor.</code>"
    },
    "aksam": {
        "topic": "NotebookLM Google",
        "url": "https://notebooklm.google.com",
        "hook": "Yüklediğin PDF dosyasını Türkçe podcast yayınına çeviren ücretsiz AI",
        "solution": "Google NotebookLM ile ders notlarını ve PDF'lerini iki sunucunun tartıştığı sese dönüştür.",
        "voice_scenes": [
            "Yüklediğin PDF dosyasını iki sunucunun tartıştığı gerçekçi bir Türkçe podcaste çeviren ücretsiz bir araç var.",
            "Aracın adı Google NotebookLM. Kaynaklarını yüklüyorsun, uydurma bilgi olmadan özetleyip seslendiriyor.",
            "Hazır komutları açıklamaya bıraktım. Kaydetmeyi unutma, yoruma AI yaz linki göndereyim ve takip et."
        ],
        "ig_caption": "PDF dosyalarını ve YouTube videolarını Türkçe podcast yayınına çeviren ücretsiz Google aracı: NotebookLM ⚡\n\n📌 3 Hazır Kullanım Komutu:\n1) \"Yüklediğim tüm kaynaklardaki en kritik 5 maddeyi çıkar.\"\n2) \"Bu belgelerden sınavda çıkabilecek 10 soru ve cevabı hazırla.\"\n3) \"Kaynaklar arasındaki çelişkileri ve ortak noktaları tablolaştır.\"\n\n💾 Kaybetmemek için kaydet, link için yoruma AI yaz!\n⚡ Yarınki yeni bölümü kaçırmamak için @aikisayol.ai profilini takip et.",
        "first_comment": "🔥 NotebookLM doğrudan bağlantısı profildeki Telegram kanalımızda (t.me/aikisayol) sabitlendi! Linki DM'den almak için yoruma AI yaz 👇",
        "poll_q": "NotebookLM'in sesli podcast özelliğini denedin mi?",
        "poll_opts": ["Evet, efsane çalışıyor 🔥", "İlk defa duydum deneyeceğim", "Ders çalışırken kullanıyorum", "Sadece özet için kullanıyorum"],
        "tg_text": "🔥 <b>GÜNÜN VİRAL ARACI: Google NotebookLM</b>\n\nNe yapar: PDF, web linki ve YouTube videolarını iki sunucunun tartıştığı Türkçe sesli özete dönüştürür.\n\n📋 <b>Örnek Komut:</b>\n<code>Yüklediğim bu kaynaklardaki en kritik 5 maddeyi çıkar ve bana 1 haftalık uygulama planı hazırla.</code>"
    }
}


def load_history_list(filepath: str = HISTORY_FILE) -> list:
    if not os.path.exists(filepath):
        return []
    with open(filepath, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def load_past_domains() -> set:
    domains = set()
    if os.path.exists(HISTORY_DETAIL_FILE):
        try:
            with open(HISTORY_DETAIL_FILE, "r", encoding="utf-8") as f:
                records = json.load(f)
            for rec in records:
                u = str(rec.get("url", "")).lower().strip()
                if u:
                    clean_d = re.sub(r"^https?://(www\.)?", "", u).split("/")[0].strip()
                    if clean_d and len(clean_d) > 3:
                        domains.add(clean_d)
        except Exception:
            pass
    return domains


def is_item_already_used(item: dict, past_topics_lower: set, past_domains: set) -> bool:
    topic = str(item.get("topic", "")).lower().strip()
    if not topic or "tome" in topic:
        return True
    if topic in past_topics_lower:
        return True
    for pt in past_topics_lower:
        if len(pt) >= 5 and (pt in topic or topic in pt):
            return True
    url = str(item.get("url", "")).lower().strip()
    if url:
        clean_d = re.sub(r"^https?://(www\.)?", "", url).split("/")[0].strip()
        if clean_d in past_domains or "tome.app" in clean_d:
            return True
    return False


def fetch_ig_media_count() -> int:
    if not IG_USER_ID or not IG_ACCESS_TOKEN:
        return 0
    try:
        res = HTTP.get(
            f"https://graph.facebook.com/v21.0/{IG_USER_ID}",
            params={"fields": "media_count", "access_token": IG_ACCESS_TOKEN},
            timeout=12
        )
        if res.ok:
            return int(res.json().get("media_count", 0) or 0)
    except Exception:
        pass
    return 0


def get_next_episode_number() -> int:
    candidates = [75]

    # 1) episode_counter.txt
    if os.path.exists(EPISODE_COUNTER_FILE):
        try:
            with open(EPISODE_COUNTER_FILE, "r", encoding="utf-8") as f:
                val = int(f.read().strip())
                if val > 0:
                    candidates.append(val + 1)
        except Exception:
            pass

    # 2) gecmis_detay.json içindeki en yüksek episode numarası
    if os.path.exists(HISTORY_DETAIL_FILE):
        try:
            with open(HISTORY_DETAIL_FILE, "r", encoding="utf-8") as f:
                records = json.load(f)
            if isinstance(records, list):
                for rec in records:
                    ep = rec.get("episode")
                    if ep and str(ep).isdigit():
                        candidates.append(int(ep) + 1)
        except Exception:
            pass

    # 3) Instagram hesabındaki gerçek gönderi sayısı (dosya silinse bile +1 garantisi)
    ig_count = fetch_ig_media_count()
    if ig_count > 0:
        candidates.append(ig_count + 1)

    next_ep = max(candidates)
    print(f"Hesaplanan Bölüm Numarası: #{next_ep} (Adaylar: {candidates})")
    return next_ep


def save_episode_counter(ep_num: int):
    try:
        with open(EPISODE_COUNTER_FILE, "w", encoding="utf-8") as f:
            f.write(str(int(ep_num)))
    except Exception as e:
        print("Bölüm sayacı kaydedilemedi:", e)


def pick_dynamic_theme(slot_name: str, episode_num: int) -> dict:
    slot_offset = {"sabah": 0, "ogle": 3, "aksam": 5}.get(slot_name, 0)
    idx = (episode_num + slot_offset) % len(DYNAMIC_COLOR_PALETTES)
    palette = DYNAMIC_COLOR_PALETTES[idx].copy()
    base_tag = SLOT_TAGS.get(slot_name, "AI KISAYOL")
    palette["tag"] = f"BÖLÜM #{episode_num} • {base_tag}"
    palette["episode"] = episode_num
    print(f"Seçilen Görsel Tema: {palette['name']} | Bölüm #{episode_num} ({slot_name.upper()})")
    return palette


def tr_upper(text: str) -> str:
    return text.replace("i", "İ").replace("ı", "I").upper()


def strip_unsupported_chars(text: str) -> str:
    cleaned = "".join(ch for ch in text if ord(ch) <= 0x25FF)
    return re.sub(r"\s+", " ", cleaned).strip()


def clean_text_for_turkish_tts(text: str) -> str:
    t = re.sub(r"https?://\S+", "", text)
    t = re.sub(r"t\.me/\S+", "telegram kanalımız", t, flags=re.IGNORECASE)
    t = re.sub(r"\bAI\b", "yapay zeka", t)
    t = re.sub(r"\bURL\b", "bağlantı", t)
    t = re.sub(r"\bPDF\b", "P D F", t)
    t = re.sub(r"\bDM\b", "mesaj kutuna", t)
    t = "".join(ch for ch in t if ch.isalnum() or ch in " .,!?:;-'\"()çğıöşüÇĞİÖŞÜ")
    return re.sub(r"\s+", " ", t).strip()


def load_font(size: int, bold: bool = False):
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


def ensure_affiliate_config() -> dict:
    if not os.path.exists(AFFILIATE_FILE):
        with open(AFFILIATE_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_AFFILIATE_MAP, f, ensure_ascii=False, indent=2)
        return DEFAULT_AFFILIATE_MAP.copy()
    try:
        with open(AFFILIATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return DEFAULT_AFFILIATE_MAP.copy()


def resolve_monetized_url(raw_url: str, topic: str = "") -> str:
    if not raw_url:
        return ""
    aff_map = ensure_affiliate_config()
    lower_url = raw_url.lower()
    lower_topic = topic.lower()
    for domain, ref_link in aff_map.items():
        clean_ref = str(ref_link).strip()
        if not clean_ref or not clean_ref.startswith("http"):
            continue
        brand = domain.split(".")[0]
        if domain.lower() in lower_url or (len(brand) >= 4 and brand in lower_topic):
            print(f"Affiliate link aktif edildi ({domain}) -> {clean_ref}")
            return clean_ref
    return raw_url


def send_admin_alert(message: str, reply_markup: dict = None) -> bool:
    if not ADMIN_CHAT_ID:
        print("HATA: ADMIN_CHAT_ID Secret tanimli degil! Yonetici mesaji gonderilemiyor.")
        return False
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": ADMIN_CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        res = HTTP.post(url, json=payload, timeout=25)
        if not res.ok:
            clean_text = re.sub(r"<[^>]+>", "", message)
            payload["text"] = clean_text[:4000]
            payload.pop("parse_mode", None)
            res = HTTP.post(url, json=payload, timeout=25)
        if not res.ok:
            print("KRITIK: Yonetici bildirimi gonderilemedi:", res.status_code, res.text)
            return False
        return True
    except Exception as e:
        print("KRITIK: Yonetici bildirimi istisnasi:", e)
        return False


def analyze_ig_insights_for_ai_learning() -> list:
    if not IG_USER_ID or not IG_ACCESS_TOKEN:
        return []
    try:
        media_res = HTTP.get(
            f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media",
            params={
                "fields": "id,caption,media_type,like_count,comments_count,timestamp",
                "limit": 15,
                "access_token": IG_ACCESS_TOKEN
            },
            timeout=20
        )
        if not media_res.ok:
            return []

        scored_items = []
        for m in media_res.json().get("data", []):
            mid = m.get("id", "")
            caption = m.get("caption", "")
            first_line = caption.split("\n")[0].strip()[:110] if caption else ""
            if not first_line:
                continue

            likes = int(m.get("like_count", 0) or 0)
            comments = int(m.get("comments_count", 0) or 0)
            views = 0
            saves = 0
            shares = 0

            for metric_query in ["views,saved,shares,reach", "plays,saved,shares,reach", "saved,shares,reach"]:
                ins_res = HTTP.get(
                    f"https://graph.facebook.com/v21.0/{mid}/insights",
                    params={"metric": metric_query, "access_token": IG_ACCESS_TOKEN},
                    timeout=12
                )
                if ins_res.ok:
                    for row in ins_res.json().get("data", []):
                        mname = row.get("name", "")
                        vals = row.get("values", [])
                        val = int(vals[0].get("value", 0)) if vals else 0
                        if mname in ("views", "plays"):
                            views = max(views, val)
                        elif mname == "saved":
                            saves = val
                        elif mname == "shares":
                            shares = val
                    break

            score = (saves * 5.0) + (shares * 4.0) + (comments * 3.0) + (likes * 1.0) + (views * 0.04)
            scored_items.append({
                "id": mid,
                "hook_line": first_line,
                "views": views,
                "saves": saves,
                "shares": shares,
                "likes": likes,
                "score": round(score, 1)
            })

        scored_items.sort(key=lambda x: x["score"], reverse=True)
        top_5 = scored_items[:5]
        if top_5:
            with open(INSIGHTS_FILE, "w", encoding="utf-8") as f:
                json.dump({
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                    "top_performers": top_5
                }, f, ensure_ascii=False, indent=2)
            print(f"Insights Ogrenme Motoru guncellendi -> En yuksek skor: {top_5[0]['score']} ({top_5[0]['hook_line'][:45]}...)")
        return top_5
    except Exception as e:
        print("Bilgi: Insights analizi atlandi:", e)
        return []


def load_top_performing_hooks_context() -> str:
    if not os.path.exists(INSIGHTS_FILE):
        return ""
    try:
        with open(INSIGHTS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        tops = data.get("top_performers", [])
        if not tops:
            return ""
        lines = []
        for idx, t in enumerate(tops[:5], 1):
            lines.append(f"{idx}. \"{t.get('hook_line', '')}\" (İzlenme: {t.get('views', 0)}, Kaydetme: {t.get('saves', 0)}, Paylaşım: {t.get('shares', 0)})")
        return "\n".join(lines)
    except Exception:
        return ""


def auto_refill_queue_if_low(min_threshold: int = 3):
    if not GEMINI_API_KEY:
        print("Bilgi: GEMINI_API_KEY tanımlı olmadığı için otomatik kuyruk doldurma atlandı.")
        return

    if os.path.exists(QUEUE_FILE):
        with open(QUEUE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = {"sabah": [], "ogle": [], "aksam": []}

    needs_refill = any(len(data.get(s, [])) < min_threshold for s in ["sabah", "ogle", "aksam"])
    if not needs_refill:
        return

    print("Kuyruk seviyesi kritik eşiğin altında! Kendini Eğiten Sonsuz Kuyruk Motoru çalıştırılıyor...")
    analyze_ig_insights_for_ai_learning()
    winning_hooks_block = load_top_performing_hooks_context()

    past_topics = load_history_list(HISTORY_FILE)
    for s in ["sabah", "ogle", "aksam"]:
        for it in data.get(s, []):
            past_topics.append(it.get("topic", ""))
    past_str = ", ".join(list(dict.fromkeys([p for p in past_topics if p]))[-120:])
    past_str = f"Tome AI, tome.app, {past_str}" if past_str else "Tome AI, tome.app"

    learning_instruction = ""
    if winning_hooks_block:
        learning_instruction = f"""
HESABIMIZDA EN ÇOK İZLENEN VE KAYDEDİLEN KANCALAR (BUNLARIN MERAK VE FAYDA PSİKOLOJİSİNİ MODEL AL):
{winning_hooks_block}
"""

    prompt = f"""
Sen Türkiye'nin en yüksek takipçi dönüşümüne ve kaydetme oranına sahip yapay zeka kanalı 'AI Kısayol'un baş içerik stratejistisin.
Amacın izleyiciyi ilk 2 saniyede ekrana kilitleyen, videoyu kaydettiren, yoruma yazdıran ve profili takip ettiren içerikler üretmek.
{learning_instruction}
DAHA ÖNCE PAYLAŞILANLAR VE YASAKLILAR (KESİNLİKLE TEKRAR ETME):
{past_str}

GÖREV:
Aşağıdaki JSON şemasına birebir uyan Türkçe içerikler üret:
- "sabah": 5 adet ücretsiz verimlilik/tasarım/araştırma AI aracı (gerçek çalışan web sitesi URL'si ile).
- "ogle": 5 adet iş, içerik üretimi, satış veya öğrenmeyi hızlandıran kopyala-yapıştır prompt paketi ("url" boş "" olabilir, "poll_q" ve "poll_opts" alanlarını mutlaka doldur).
- "aksam": 5 adet viral video, ses, 3D, kodlama veya görsel üreten ücretsiz AI aracı (gerçek çalışan web sitesi URL'si ile).

KURALLAR:
1. Sadece gerçekte var olan ve ücretsiz kullanımı bulunan AI sitelerini yaz (asla uydurma URL yazma ve Tome AI yazma).
2. "hook" alanı maksimum 8 kelime olsun; site adını gizlesin ama SOMUT ÇIKTIYI söylesin.
3. "voice_scenes" alanı 3 elemanlı bir dizi olsun: Reels erkek dış seslendirmesi için akıcı, doğal, heyecan uyandıran 3 kısa cümle.
4. "ig_caption" alanı Instagram açıklaması içindir: Aracın 1 cümlelik özetini, hemen altında kopyalanabilir 3 hazır kullanım komutunu (1, 2, 3), takip + kaydetme çağrısını içersin.
5. "first_comment" alanı Instagram gönderisine atılacak ilk yorumdur: Merak uyandıran, yoruma "AI" yazmaya ve Telegram kanalına yönlendiren kısa bir cümle olsun.
6. "tg_text" alanı Telegram HTML etiketleri (<b>, <code>, <i>) içersin.
7. Yanıt olarak SADECE geçerli bir JSON nesnesi döndür.

JSON FORMATI:
{{
  "sabah": [
    {{
      "topic": "Araç Adı",
      "url": "https://gerceksite.com",
      "hook": "Somut çıktı vaat eden 7-8 kelimelik kanca",
      "solution": "Aracın ne işe yaradığını anlatan 1 net cümle.",
      "voice_scenes": [
        "Saatler süren bu işi saniyeler içinde ücretsiz yapan yeni bir yapay zeka aracı çıktı.",
        "Aracın adı Araç Adı. Ne işe yaradığını anlatan doğal bir cümle.",
        "Hazır komutları açıklamaya bıraktım. Kaydetmeyi unutma, yoruma AI yaz linki hemen göndereyim ve sonraki bölümü kaçırmamak için takip et."
      ],
      "ig_caption": "Açıklama özeti...\\n\\n📌 3 Hazır Komut:\\n1) ...\\n2) ...\\n3) ...\\n\\n💾 Kaybetmemek için kaydet, link için yoruma AI yaz!\\n⚡ Yarınki yeni bölümü kaçırmamak için @aikisayol.ai profilini takip et.",
      "first_comment": "🔗 Doğrudan site linki ve tüm ücretsiz araç arşivimiz profildeki Telegram kanalımızda (t.me/aikisayol) sabitlendi! Linki DM'den almak için yoruma AI yazabilirsin ⚡",
      "poll_q": "Bu aracı hangi işinde kullanırsın?",
      "poll_opts": ["İçerik & Sosyal Medya", "Okul & Araştırma", "İş & Sunum", "Merak ettim deneyeceğim"],
      "tg_text": "☀️ <b>ÜCRETSİZ AI ARACI: Araç Adı</b>\\n\\nNe yapar: ...\\nÜcretsiz plan: ...\\n\\n📋 <b>Örnek Komut:</b>\\n<code>Komut metni</code>"
    }}
  ],
  "ogle": [
    {{
      "topic": "Prompt Başlığı",
      "url": "",
      "hook": "Somut çıktı vaat eden 7-8 kelimelik kanca",
      "solution": "Promptun ne kazandırdığını anlatan 1 net cümle.",
      "voice_scenes": [
        "Çoğu kişinin bilmediği bu yapay zeka komutu işini on kat hızlandıracak.",
        "Konumuz Prompt Başlığı. Tek yapman gereken açıklamadaki komutu kopyalayıp yapıştırmak.",
        "Kaybetmemek için videoyu kaydet ve sonraki bölümü kaçırmamak için takip etmeyi unutma."
      ],
      "ig_caption": "Açıklama özeti...\\n\\n📌 Kopyala-Yapıştır Komutlar:\\n1) ...\\n2) ...\\n\\n💾 Kaybetmemek için kaydet!\\n⚡ Yarınki yeni bölümü kaçırmamak için @aikisayol.ai profilini takip et.",
      "first_comment": "📋 Komutları tek tıkla kopyalamak için profildeki Telegram kanalımıza (t.me/aikisayol) göz atabilirsin! Devamı için yoruma AI yaz ⚡",
      "poll_q": "En çok hangi alanda hazır komut gelsin?",
      "poll_opts": ["İçerik Üretimi", "E-Ticaret & Satış", "Ders & Dil Öğrenme", "Kodlama & Otomasyon"],
      "tg_text": "🧠 <b>ÖĞLE KISAYOLU: Prompt Başlığı</b>\\n\\n📋 <b>Kopyala & Yapıştır Prompt:</b>\\n<code>Detaylı prompt metni...</code>"
    }}
  ],
  "aksam": [
    {{
      "topic": "Viral Araç Adı",
      "url": "https://gerceksite.com",
      "hook": "Somut çıktı vaat eden 7-8 kelimelik kanca",
      "solution": "Aracın ne işe yaradığını anlatan 1 net cümle.",
      "voice_scenes": [
        "Sosyal medyada herkesin konuştuğu o ücretsiz yapay zeka aracını sonunda bulduk.",
        "Aracın adı Viral Araç Adı. Tek tıkla saniyeler içinde profesyonel sonuç üretiyor.",
        "Linki mesaj kutuna göndermem için yoruma AI yaz ve yarınki bölümü kaçırmamak için takip et."
      ],
      "ig_caption": "Açıklama özeti...\\n\\n📌 3 Hazır Komut:\\n1) ...\\n2) ...\\n3) ...\\n\\n💾 Kaydetmeyi unutma, link için yoruma AI yaz!\\n⚡ Yarınki yeni bölümü kaçırmamak için @aikisayol.ai profilini takip et.",
      "first_comment": "🔥 Bu aracın doğrudan bağlantısı ve kopyalanabilir promptları profildeki Telegram kanalımızda (t.me/aikisayol) sabitlendi! DM için yoruma AI yaz 👇",
      "poll_q": "Bu tarz araçların devamı gelsin mi?",
      "poll_opts": ["Kesinlikle evet 🔥", "Video araçları ağırlıklı olsun", "Görsel/Tasarım ağırlıklı olsun", "Hepsi harika"],
      "tg_text": "🔥 <b>GÜNÜN VİRAL ARACI: Viral Araç Adı</b>\\n\\nNe yapar: ...\\n\\n📋 <b>Örnek Komut:</b>\\n<code>Komut metni</code>"
    }}
  ]
}}
"""
    model_candidates = [
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-3-flash-preview"
    ]

    last_error = ""
    success_model = None
    raw_text = ""

    for model_name in model_candidates:
        api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
        gen_config = {"responseMimeType": "application/json", "temperature": 0.85}
        if "2.5" in model_name or "3" in model_name:
            gen_config["thinkingConfig"] = {"thinkingBudget": 0}

        try:
            res = HTTP.post(
                api_url,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": gen_config
                },
                timeout=45
            )
            if res.status_code == 404:
                last_error = f"{model_name} -> 404 Not Found"
                continue
            res.raise_for_status()
            raw_text = res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            success_model = model_name
            break
        except Exception as err:
            last_error = f"{model_name} -> {str(err)[:100]}"

    if not success_model or not raw_text:
        print("UYARI: Sonsuz kuyruk doldurma hatası:", last_error)
        send_admin_alert("⚠️ <b>Sonsuz Kuyruk Uyarısı:</b> " + html.escape(last_error))
        return

    try:
        raw_text = re.sub(r"^```json\s*|\s*```$", "", raw_text, flags=re.MULTILINE).strip()
        generated = json.loads(raw_text)
        past_set = {p.lower().strip() for p in load_history_list(HISTORY_FILE)}
        past_domains = load_past_domains()

        added_counts = []
        for s in ["sabah", "ogle", "aksam"]:
            new_items = generated.get(s, [])
            if isinstance(new_items, list) and new_items:
                filtered = [
                    it for it in new_items
                    if not is_item_already_used(it, past_set, past_domains)
                ]
                data.setdefault(s, []).extend(filtered)
                added_counts.append(f"{s.upper()}: +{len(filtered)}")

        with open(QUEUE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        msg = f"♾️ <b>Kendini Eğiten Kuyruk Motoru ({html.escape(success_model)}):</b> Yeni içerikler eklendi ({', '.join(added_counts)})."
        print(msg)
        send_admin_alert(msg)
    except Exception as e:
        print("UYARI: JSON ayrıştırma hatası:", e)
        send_admin_alert("⚠️ <b>Sonsuz Kuyruk Uyarısı:</b> JSON hatası -> " + html.escape(str(e)[:120]))


def extract_tool_url(item: dict) -> str:
    direct_url = str(item.get("url", "")).strip()
    if direct_url.startswith("http"):
        return direct_url
    tg_text = str(item.get("tg_text", ""))
    urls = re.findall(r"https?://[^\s<>\"']+", tg_text)
    for u in urls:
        clean_u = u.rstrip(".,;:!?)")
        if "t.me/" not in clean_u and "telegram" not in clean_u:
            return clean_u
    return ""


def fetch_tall_scrolling_screenshot(target_url: str, target_w: int = 859):
    if not target_url or Image is None:
        return None
    shot_url = f"https://s0.wp.com/mshots/v1/{quote(target_url, safe='')}?w=1280&h=2400"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AIKisayolBot/22.0"}

    for _ in range(2):
        try:
            r = HTTP.get(shot_url, headers=headers, timeout=20)
            if r.ok and len(r.content) > 25000:
                img = Image.open(BytesIO(r.content)).convert("RGB")
                ratio = target_w / float(img.width)
                new_h = max(int(img.height * ratio), 900)
                img = img.resize((target_w, new_h), Image.Resampling.LANCZOS)
                return img
            time.sleep(3)
        except Exception as e:
            print("Uzun site ekran görüntüsü alınamadı:", e)
            break
    return None


def fetch_pexels_broll_clip(duration_sec: float, width: int = 1080, height: int = 1920):
    if not PEXELS_API_KEY or VideoFileClip is None:
        return None
    queries = ["abstract technology dark", "digital data network", "artificial intelligence neon", "cyber matrix code"]
    q = random.choice(queries)
    try:
        res = HTTP.get(
            "https://api.pexels.com/videos/search",
            headers={"Authorization": PEXELS_API_KEY},
            params={"query": q, "orientation": "portrait", "size": "medium", "per_page": 6},
            timeout=15
        )
        if not res.ok:
            return None
        videos = res.json().get("videos", [])
        random.shuffle(videos)
        for v in videos:
            for vf in v.get("video_files", []):
                if vf.get("width", 0) >= 720 and vf.get("file_type") == "video/mp4":
                    vr = HTTP.get(vf["link"], timeout=25)
                    if vr.ok and len(vr.content) > 100000:
                        with open("pexels_broll.mp4", "wb") as f:
                            f.write(vr.content)
                        clip = VideoFileClip("pexels_broll.mp4").without_audio()
                        if clip.duration < duration_sec and vfx is not None:
                            clip = clip.fx(vfx.loop, duration=duration_sec)
                        else:
                            clip = clip.subclip(0, duration_sec)
                        clip = clip.resize((width, height))
                        return clip
    except Exception as e:
        print("Bilgi: Pexels B-Roll alınamadı, dinamik siber arka plan kullanılıyor:", e)
    return None


def peek_queue(slot_name: str) -> tuple:
    auto_refill_queue_if_low(min_threshold=3)

    if not os.path.exists(QUEUE_FILE):
        send_admin_alert("⚠️ <b>AI Kısayol Bot:</b> kuyruk.json dosyası bulunamadı!")
        raise RuntimeError("HATA: kuyruk.json bulunamadı")

    with open(QUEUE_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    past_set = {p.lower().strip() for p in load_history_list(HISTORY_FILE)}
    past_domains = load_past_domains()
    items = data.get(slot_name, [])

    cleaned_items = [
        it for it in items
        if not is_item_already_used(it, past_set, past_domains)
    ]
    if len(cleaned_items) != len(items):
        data[slot_name] = cleaned_items
        with open(QUEUE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        items = cleaned_items

    if not items:
        auto_refill_queue_if_low(min_threshold=5)
        with open(QUEUE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        items = [
            it for it in data.get(slot_name, [])
            if not is_item_already_used(it, past_set, past_domains)
        ]

    if not items:
        return FALLBACK_ITEMS.get(slot_name, FALLBACK_ITEMS["sabah"]), 0

    return items[0], len(items) - 1


def commit_queue_pop(slot_name: str, published_topic: str = ""):
    if not os.path.exists(QUEUE_FILE):
        return
    with open(QUEUE_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    items = data.get(slot_name, [])
    if not items:
        return

    if published_topic:
        target_low = published_topic.lower().strip()
        new_items = [it for it in items if it.get("topic", "").lower().strip() != target_low]
        if len(new_items) == len(items) and items:
            new_items.pop(0)
        data[slot_name] = new_items
    else:
        items.pop(0)
        data[slot_name] = items

    with open(QUEUE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    auto_refill_queue_if_low(min_threshold=3)


def save_to_history(item: dict, tool_url: str = "", ep_num: int = 0):
    topic = item.get("topic", "AI Kısayol").strip()
    existing_history = {p.lower().strip() for p in load_history_list(HISTORY_FILE)}
    if topic.lower() not in existing_history:
        with open(HISTORY_FILE, "a", encoding="utf-8") as f:
            f.write(topic + "\n")

    records = []
    if os.path.exists(HISTORY_DETAIL_FILE):
        try:
            with open(HISTORY_DETAIL_FILE, "r", encoding="utf-8") as f:
                records = json.load(f)
        except Exception:
            records = []

    rec = {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "topic": topic,
        "hook": item.get("hook", ""),
        "solution": item.get("solution", ""),
        "url": tool_url or extract_tool_url(item)
    }
    if ep_num > 0:
        rec["episode"] = int(ep_num)

    records.append(rec)
    records = records[-180:]
    with open(HISTORY_DETAIL_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)


def split_dynamic_chunks(text: str, words_per_chunk: int = 3) -> list:
    words = text.strip().split()
    if len(words) <= words_per_chunk:
        return [text.strip()]
    chunks = [" ".join(words[i:i + words_per_chunk]) for i in range(0, len(words), words_per_chunk)]
    if len(chunks) > 1 and len(chunks[-1].split()) == 1:
        chunks[-2] = chunks[-2] + " " + chunks[-1]
        chunks.pop()
    return chunks[:3]


def build_textured_cyber_canvas(width: int, height: int, theme: dict, transparent_bg: bool = False):
    bg_alpha = 185 if transparent_bg else 255
    canvas = Image.new("RGBA", (width, height), (*theme["bg"], bg_alpha))

    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([50, 110, width - 80, 920], fill=theme["glow"])
    gdraw.ellipse([180, 980, width - 40, 1580], fill=(*theme["secondary"], 42))
    glow = glow.filter(ImageFilter.GaussianBlur(165))
    canvas = Image.alpha_composite(canvas, glow)

    grid = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(grid)
    dot_col = (255, 255, 255, 18)
    for gx in range(36, width, 44):
        for gy in range(36, height, 44):
            ddraw.rectangle([gx, gy, gx + 2, gy + 2], fill=dot_col)
    canvas = Image.alpha_composite(canvas, grid)
    return canvas


def draw_dynamic_browser_card(
    canvas,
    draw,
    x1: int, y1: int, x2: int, y2: int,
    step_num: int,
    sub_idx: int,
    total_subs: int,
    tool_name: str,
    tool_url: str,
    has_live_scroll: bool,
    theme: dict
):
    accent = theme["accent"]
    secondary = theme["secondary"]

    draw.rounded_rectangle([x1, y1, x2, y2], radius=24, fill=(11, 15, 24, 255), outline=(255, 255, 255, 95), width=2)
    draw.rounded_rectangle([x1, y1, x2, y1 + 48], radius=24, fill=(22, 29, 44, 255))
    draw.rectangle([x1, y1 + 24, x2, y1 + 48], fill=(22, 29, 44, 255))

    for idx, col in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        cx = x1 + 26 + idx * 20
        draw.ellipse([cx - 6, y1 + 18, cx + 6, y1 + 30], fill=col)

    font_url = load_font(19, bold=True)
    font_ui_bold = load_font(24, bold=True)
    font_ui_sm = load_font(20, bold=False)

    clean_display_url = tool_url.replace("https://", "").replace("http://", "").rstrip("/") if tool_url else "prompt-kisayolu.ai"
    if step_num == 1:
        url_text = "https://canli-kaydirma.ai  (ÜCRETSİZ TEST)"
        url_col = accent
    else:
        url_text = "https://" + clean_display_url
        url_col = secondary

    draw.rounded_rectangle([x1 + 104, y1 + 10, x2 - 20, y1 + 38], radius=9, fill=(9, 12, 19, 255))
    draw.text((x1 + 118, y1 + 13), url_text[:44], fill=url_col, font=font_url)

    body_y = y1 + 58
    prog_ratio = min(1.0, (sub_idx + 1) / max(1, total_subs))
    bar_w = int((x2 - x1 - 40) * prog_ratio)
    draw.rounded_rectangle([x1 + 20, body_y, x2 - 20, body_y + 9], radius=4, fill=(28, 34, 48, 255))
    draw.rounded_rectangle([x1 + 20, body_y, x1 + 20 + bar_w, body_y + 9], radius=4, fill=accent)

    content_y = body_y + 18
    inner_x1, inner_y1, inner_x2, inner_y2 = x1 + 16, content_y, x2 - 16, y2 - 16
    inner_w = inner_x2 - inner_x1

    if has_live_scroll and step_num in (1, 2):
        draw.rectangle([inner_x1, inner_y1, inner_x2, inner_y2], fill=(0, 0, 0, 0))
        strip_h = 46
        draw.rectangle([inner_x1, inner_y2 - strip_h, inner_x2, inner_y2], fill=(8, 11, 18, 240))
        if step_num == 1:
            draw.text((inner_x1 + 18, inner_y2 - strip_h + 11), "CANLI WEB ARAYÜZÜ  •  ÜCRETSİZ PLAN AKTİF", fill=accent, font=font_url)
        else:
            draw.text((inner_x1 + 18, inner_y2 - strip_h + 11), "SİTE: " + tr_upper(tool_name)[:26] + "  •  3 HAZIR KOMUT AÇIKLAMADA", fill=secondary, font=font_url)
        return (inner_x1, inner_y1, inner_w, inner_y2 - inner_y1 - strip_h)

    if step_num == 1:
        draw.rounded_rectangle([inner_x1, inner_y1, inner_x2, inner_y2], radius=14, fill=(14, 22, 34, 255), outline=accent, width=2)
        draw.text((inner_x1 + 20, inner_y1 + 20), "> KOPYALA & YAPIŞTIR AI KOMUTU HAZIRLANDI", fill=accent, font=font_ui_bold)
        draw.text((inner_x1 + 20, inner_y1 + 72), "+ Manuel yazmaya göre 10x daha hızlı sonuç", fill=(235, 242, 255), font=font_ui_sm)
        draw.text((inner_x1 + 20, inner_y1 + 114), "+ ChatGPT, Gemini ve Claude ile %100 uyumlu", fill=secondary, font=font_ui_sm)
    elif step_num == 2:
        draw.rounded_rectangle([inner_x1, inner_y1, inner_x2, inner_y2], radius=14, fill=(14, 28, 26, 255), outline=secondary, width=2)
        draw.text((inner_x1 + 20, inner_y1 + 20), "KONU: " + tr_upper(tool_name)[:32], fill=secondary, font=font_ui_bold)
        draw.text((inner_x1 + 20, inner_y1 + 72), "- Tam komut metni aşağıdaki açıklamada hazır", fill=(235, 242, 255), font=font_ui_sm)
        draw.text((inner_x1 + 20, inner_y1 + 114), "- Tek tıkla kopyalamak için Telegram'a da atıldı", fill=accent, font=font_ui_sm)
    else:
        ep_next = theme.get("episode", 1) + 1
        draw.rounded_rectangle([inner_x1, inner_y1, inner_x2, inner_y2], radius=14, fill=(20, 26, 42, 255), outline=accent, width=2)
        draw.text((inner_x1 + 22, inner_y1 + 20), "1. KAYBETMEMEK İÇİN SAĞ ALTTAN KAYDET", fill=accent, font=font_ui_bold)
        draw.text((inner_x1 + 22, inner_y1 + 72), "2. YORUMA 'AI' YAZ -> LİNK DM'DEN GELSİN", fill=(240, 245, 255), font=font_ui_sm)
        draw.text((inner_x1 + 22, inner_y1 + 114), f"3. BÖLÜM #{ep_next}'İ KAÇIRMAMAK İÇİN TAKİP ET", fill=secondary, font=font_ui_bold)
    return None


def render_high_retention_overlay(
    step_num: int,
    total_steps: int,
    chunks: list,
    active_chunk_idx: int,
    overall_progress: float,
    subtext: str,
    tool_name: str,
    tool_url: str,
    has_live_scroll: bool,
    has_video_broll: bool,
    img_path: str,
    theme: dict
) -> tuple:
    width, height = 1080, 1920
    accent = theme["accent"]

    left_x = 64
    right_x = width - 125

    needs_alpha = has_video_broll or (has_live_scroll and step_num in (1, 2))
    canvas = build_textured_cyber_canvas(width, height, theme, transparent_bg=has_video_broll)
    draw = ImageDraw.Draw(canvas)

    seg_gap = 14
    seg_w = (right_x - left_x - (seg_gap * (total_steps - 1))) // total_steps
    for s in range(total_steps):
        sx = left_x + s * (seg_w + seg_gap)
        fill_col = accent if s < step_num else (45, 52, 68, 255)
        draw.rounded_rectangle([sx, 152, sx + seg_w, 164], radius=6, fill=fill_col)

    font_tag = load_font(21, bold=True)
    tag_text = tr_upper(strip_unsupported_chars(theme["tag"]))
    tbbox = draw.textbbox((0, 0), tag_text, font=font_tag)
    tw = (tbbox[2] - tbbox[0]) + 38
    draw.rounded_rectangle([left_x, 196, left_x + tw, 248], radius=12, fill=accent)
    draw.text((left_x + 19, 210), tag_text, fill=theme["accent_text"], font=font_tag)
    draw.text((right_x - 205, 210), "@aikisayol.ai", fill=(195, 205, 225, 255), font=font_tag)

    font_active = load_font(54, bold=True)
    font_inactive = load_font(44, bold=True)
    cur_y = 274

    for c_idx, ch_text in enumerate(chunks):
        is_active = (c_idx == active_chunk_idx)
        clean_ch = tr_upper(strip_unsupported_chars(ch_text))
        wrapped = textwrap.fill(clean_ch, width=18)
        fnt = font_active if is_active else font_inactive

        bbox = draw.multiline_textbbox((0, 0), wrapped, font=fnt, spacing=10)
        th = bbox[3] - bbox[1]
        pad_v = 11 if is_active else 6
        bh = th + pad_v * 2

        if is_active:
            draw.rounded_rectangle([left_x, cur_y, right_x, cur_y + bh], radius=18, fill=accent)
            draw.multiline_text((left_x + 24, cur_y + pad_v - 3), wrapped, fill=theme["accent_text"], font=fnt, spacing=10)
        else:
            draw.multiline_text((left_x + 20, cur_y + pad_v), wrapped, fill=(155, 166, 188, 255), font=fnt, spacing=9)

        cur_y += bh + 8

    clean_sub = strip_unsupported_chars(subtext)
    font_sub = load_font(27, bold=False)
    wrapped_sub = textwrap.fill(clean_sub, width=38)
    sub_y = min(max(cur_y + 10, 675), 735)
    draw.multiline_text((left_x + 4, sub_y), wrapped_sub, fill=(220, 228, 245, 255), font=font_sub, spacing=8)

    card_y1 = 855
    card_y2 = 1235

    viewport_box = draw_dynamic_browser_card(
        canvas=canvas,
        draw=draw,
        x1=left_x, y1=card_y1, x2=right_x, y2=card_y2,
        step_num=step_num,
        sub_idx=active_chunk_idx,
        total_subs=len(chunks),
        tool_name=strip_unsupported_chars(tool_name),
        tool_url=tool_url,
        has_live_scroll=has_live_scroll,
        theme=theme
    )

    cta_y1 = 1265
    cta_y2 = 1387
    draw.rounded_rectangle([left_x, cta_y1, right_x, cta_y2], radius=20, fill=(*theme["surface"], 255), outline=accent, width=2)
    font_cta_big = load_font(24, bold=True)
    font_cta_sm = load_font(21, bold=False)

    ep_next = theme.get("episode", 1) + 1
    if step_num == 1:
        draw.text((left_x + 22, cta_y1 + 20), "3 HAZIR KULLANIM KOMUTUNU AÇIKLAMAYA BIRAKTIM", fill=accent, font=font_cta_big)
        draw.text((left_x + 22, cta_y1 + 68), "Kaybetmemek için şimdi sağ alttan Kaydet'e bas", fill=(205, 215, 232, 255), font=font_cta_sm)
    elif step_num == 2:
        draw.text((left_x + 22, cta_y1 + 20), "DOĞRUDAN LİNK & KOMUTLAR HEMEN AŞAĞIDA", fill=accent, font=font_cta_big)
        draw.text((left_x + 22, cta_y1 + 68), "Yoruma 'AI' yazarsan linki DM'den de gönderiyorum", fill=(205, 215, 232, 255), font=font_cta_sm)
    else:
        draw.text((left_x + 22, cta_y1 + 20), f"BÖLÜM #{ep_next}'İ KAÇIRMAMAK İÇİN TAKİP ET", fill=accent, font=font_cta_big)
        draw.text((left_x + 22, cta_y1 + 68), "Tüm araçların tıklanabilir arşivi -> t.me/aikisayol", fill=(235, 240, 250, 255), font=font_cta_sm)

    pbar_y = cta_y2 + 18
    pbar_w = int((right_x - left_x) * min(1.0, max(0.08, overall_progress)))
    draw.rounded_rectangle([left_x, pbar_y, right_x, pbar_y + 8], radius=4, fill=(32, 38, 52, 255))
    draw.rounded_rectangle([left_x, pbar_y, left_x + pbar_w, pbar_y + 8], radius=4, fill=theme["secondary"])

    if needs_alpha:
        canvas.save(img_path, "PNG")
    else:
        canvas.convert("RGB").save(img_path, "PNG")
    return viewport_box


def create_magazine_reels_cover(item: dict, output_path: str, theme: dict, badge_override: str = "", hook_override: str = "", topic_override: str = ""):
    width, height = 1080, 1920
    accent = theme["accent"]
    secondary = theme["secondary"]
    ep_num = theme.get("episode", 1)

    topic = strip_unsupported_chars(topic_override or item.get("topic", "AI Kısayol"))
    hook = strip_unsupported_chars(hook_override or item.get("hook", "Saatler süren işi saniyeler içinde bitiren ücretsiz AI"))

    canvas = build_textured_cyber_canvas(width, height, theme)
    draw = ImageDraw.Draw(canvas)

    box_x1, box_y1, box_x2, box_y2 = 72, 310, width - 72, 1610
    draw.rounded_rectangle([box_x1, box_y1, box_x2, box_y2], radius=42, fill=theme["surface"], outline=accent, width=4)

    font_ep = load_font(28, bold=True)
    font_hero = load_font(62, bold=True)
    font_topic = load_font(38, bold=True)
    font_foot = load_font(25, bold=True)

    badge_txt = badge_override or f"AI KISAYOL  •  BÖLÜM #{ep_num}"
    bb = draw.textbbox((0, 0), badge_txt, font=font_ep)
    bw = (bb[2] - bb[0]) + 52
    draw.rounded_rectangle([118, 375, 118 + bw, 442], radius=16, fill=accent)
    draw.text((144, 392), badge_txt, fill=theme["accent_text"], font=font_ep)

    wrapped_hook = textwrap.fill(tr_upper(hook), width=17)
    draw.multiline_text((118, 505), wrapped_hook, fill=(255, 255, 255), font=font_hero, spacing=20)

    hb = draw.multiline_textbbox((118, 505), wrapped_hook, font=font_hero, spacing=20)
    pill_y1 = max(hb[3] + 55, 1210)
    pill_y2 = pill_y1 + 145

    draw.rounded_rectangle([118, pill_y1, width - 118, pill_y2], radius=24, fill=(10, 14, 22), outline=secondary, width=3)
    draw.text((152, pill_y1 + 24), "ÜCRETSİZ AI ARŞİVİ:", fill=secondary, font=font_foot)
    draw.text((152, pill_y1 + 68), tr_upper(topic)[:26], fill=(255, 255, 255), font=font_topic)

    draw.text((122, 1515), "@aikisayol.ai  •  HER GÜN 1 YENİ AI KISAYOLU", fill=(185, 198, 220), font=font_foot)

    canvas.convert("RGB").save(output_path, "JPEG", quality=95)
    print(f"Kapak Görseli oluşturuldu -> {output_path}")


def ensure_pinned_showcase_covers():
    for idx, (filename, badge_txt, hook_txt) in enumerate(PIN_COVERS):
        if os.path.exists(filename):
            continue
        theme = DYNAMIC_COLOR_PALETTES[idx % len(DYNAMIC_COLOR_PALETTES)].copy()
        theme["episode"] = idx + 1
        create_magazine_reels_cover(
            item={},
            output_path=filename,
            theme=theme,
            badge_override=badge_txt,
            hook_override=hook_txt,
            topic_override="@AIKISAYOL.AI REHBERİ"
        )


async def _synthesize_edge_tts_async(spoken_text: str, output_path: str, voice: str = "tr-TR-AhmetNeural", rate: str = "+10%"):
    communicate = EDGE_TTS.Communicate(spoken_text, voice, rate=rate, pitch="-2Hz")
    await communicate.save(output_path)


def generate_turkish_male_voiceover(spoken_text: str, output_mp3: str) -> float:
    if EDGE_TTS is None or AudioFileClip is None:
        return 0.0
    clean_spoken = clean_text_for_turkish_tts(spoken_text)
    if not clean_spoken:
        return 0.0
    raw_mp3 = "raw_" + os.path.basename(output_mp3)
    try:
        asyncio.run(_synthesize_edge_tts_async(clean_spoken, raw_mp3, voice="tr-TR-AhmetNeural", rate="+10%"))
        if os.path.exists(raw_mp3) and os.path.getsize(raw_mp3) > 1500:
            trim_cmd = [
                "ffmpeg", "-y", "-i", raw_mp3,
                "-af", "silenceremove=start_periods=1:start_duration=0.05:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_duration=0.08:start_threshold=-45dB,areverse",
                "-ar", "48000", "-b:a", "128k",
                output_mp3
            ]
            subprocess.run(trim_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.exists(raw_mp3):
                os.remove(raw_mp3)
            clip = AudioFileClip(output_mp3)
            dur = float(clip.duration)
            clip.close()
            return dur
    except Exception as e:
        print("Bilgi: Türkçe erkek dış ses üretilemedi, müzik moduna geçiliyor:", e)
    return 0.0


def synthesize_transition_sfx(duration_sec: float, scene_transitions: list, sfx_path: str = "sfx_whoosh.wav"):
    sample_rate = 48000
    total_samples = int(duration_sec * sample_rate)
    with wave.open(sfx_path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(total_samples):
            t = i / sample_rate
            sig = 0.0
            if t < 0.16:
                sig += math.sin(2 * math.pi * 920.0 * t) * math.exp(-22.0 * t) * 0.45
            for tr in scene_transitions:
                dt = t - tr
                if 0.0 <= dt <= 0.19:
                    prog = dt / 0.19
                    freq = 280.0 + 940.0 * prog
                    sig += math.sin(2 * math.pi * freq * t) * math.sin(math.pi * prog) * 0.50
            val = int(max(-32767, min(32767, sig * 32767 * 0.25)))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(frames)
    return AudioFileClip(sfx_path).set_duration(duration_sec)


def fetch_automatic_background_track(duration_sec: float, scene_transitions: list, volume_scale: float = 0.18):
    candidates = AUTO_MUSIC_URLS[:]
    random.shuffle(candidates)
    headers = {"User-Agent": "AIKisayolBot/22.0 (https://t.me/aikisayol)"}

    sfx_clip = synthesize_transition_sfx(duration_sec, scene_transitions)

    for url in candidates:
        try:
            r = HTTP.get(url, headers=headers, timeout=25)
            if r.ok and len(r.content) > 50000:
                with open("auto_track.mp3", "wb") as f:
                    f.write(r.content)
                clip = AudioFileClip("auto_track.mp3")
                start_offset = 18.0 if clip.duration > (duration_sec + 20.0) else 0.0
                if clip.duration >= duration_sec + start_offset:
                    sub = clip.subclip(start_offset, start_offset + duration_sec)
                else:
                    sub = clip.audio_loop(duration=duration_sec)
                music_bed = sub.volumex(volume_scale)
                if CompositeAudioClip is not None:
                    return CompositeAudioClip([music_bed, sfx_clip]).set_duration(duration_sec)
                return music_bed
        except Exception:
            pass

    sample_rate = 48000
    total_samples = int(duration_sec * sample_rate)
    with wave.open("bg_music.wav", "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(total_samples):
            t = i / sample_rate
            beat_env = math.exp(-5.8 * (t % 0.44))
            bass = math.sin(2 * math.pi * 58.27 * t) * 0.58 * beat_env
            val = int(max(-32767, min(32767, bass * 32767 * (0.35 * volume_scale))))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(frames)
    synth_bed = AudioFileClip("bg_music.wav").set_duration(duration_sec)
    if CompositeAudioClip is not None:
        return CompositeAudioClip([synth_bed, sfx_clip]).set_duration(duration_sec)
    return synth_bed


def transcode_to_instagram_reels_spec(raw_mp4: str, final_mp4: str):
    cmd = [
        "ffmpeg", "-y",
        "-i", raw_mp4,
        "-vf", "scale=1080:1920:flags=lanczos,fps=30,format=yuv420p",
        "-c:v", "libx264",
        "-profile:v", "high",
        "-level:v", "4.0",
        "-preset", "medium",
        "-crf", "20",
        "-maxrate", "8000k",
        "-bufsize", "16000k",
        "-g", "60",
        "-keyint_min", "60",
        "-sc_threshold", "0",
        "-c:a", "aac",
        "-b:a", "128k",
        "-ar", "48000",
        "-ac", "2",
        "-shortest",
        "-movflags", "+faststart",
        final_mp4
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if os.path.exists(raw_mp4):
        try:
            os.remove(raw_mp4)
        except Exception:
            pass


def create_high_retention_loop_reels(item: dict, output_video: str, slot_name: str, theme: dict) -> bool:
    topic = item.get("topic", "AI Kısayol")
    hook = item.get("hook", item.get("s1", "Saatler süren işi 15 saniyede bitiren AI"))
    solution = item.get("solution", item.get("s2", topic + " ile işlemlerini ücretsiz tamamla."))
    tool_url = extract_tool_url(item)
    ep_next = theme.get("episode", 1) + 1

    tall_screenshot = fetch_tall_scrolling_screenshot(tool_url, target_w=859) if tool_url else None
    has_live_scroll = (tall_screenshot is not None and np is not None and VideoClip is not None)

    custom_voice_scenes = item.get("voice_scenes", [])
    if isinstance(custom_voice_scenes, list) and len(custom_voice_scenes) >= 3:
        voice_texts = [str(custom_voice_scenes[0]), str(custom_voice_scenes[1]), str(custom_voice_scenes[2])]
    else:
        voice_texts = [
            f"{hook}. Çoğu kişi bunu hâlâ manuel yaparak saatlerini kaybediyor.",
            f"Aracın adı {topic}. {solution}",
            f"Hazır komutları açıklamaya bıraktım. Kaydetmeyi unutma, yoruma AI yaz linki hemen göndereyim ve bölüm {ep_next}'i kaçırmamak için takip et!"
        ]

    scenes_data = [
        {"headline": hook, "subtext": "Çoğu kişi bunu hâlâ manuel yaparak saatlerini kaybediyor:", "voice": voice_texts[0]},
        {"headline": "ARAÇ: " + topic, "subtext": solution, "voice": voice_texts[1]},
        {"headline": "KOMUTLAR AÇIKLAMADA KAYDET", "subtext": f"Yoruma AI yaz link gelsin — Bölüm #{ep_next} için takip et:", "voice": voice_texts[2]}
    ]

    scene_durs = []
    voice_audio_clips = []
    transition_times = []
    elapsed = 0.0
    has_voiceover = False

    for idx, sc in enumerate(scenes_data):
        if idx > 0:
            transition_times.append(elapsed)
        voice_file = f"voice_scene_{idx}.mp3"
        v_dur = generate_turkish_male_voiceover(sc["voice"], voice_file)
        if v_dur > 0.3:
            has_voiceover = True
            sdur = max(2.6, v_dur + 0.20)
            v_clip = AudioFileClip(voice_file).set_start(elapsed).volumex(1.22)
            voice_audio_clips.append(v_clip)
        else:
            sdur = 3.2
        scene_durs.append(sdur)
        elapsed += sdur

    total_duration = round(elapsed, 2)
    broll_clip = fetch_pexels_broll_clip(total_duration, width=1080, height=1920)
    has_video_broll = (broll_clip is not None)

    overlay_clips = []
    total_sub_steps = sum(len(split_dynamic_chunks(s["headline"], 3)) for s in scenes_data)
    step_counter = 0
    viewport_box = None
    scroll_duration = scene_durs[0] + scene_durs[1]

    for idx, sc in enumerate(scenes_data):
        sdur = scene_durs[idx]
        chunks = split_dynamic_chunks(sc["headline"], words_per_chunk=3)
        cdur = sdur / max(1, len(chunks))

        for c_idx in range(len(chunks)):
            step_counter += 1
            overall_prog = step_counter / max(1, total_sub_steps)
            frame_file = f"ret_scene_{idx}_{c_idx}.png"
            vbox = render_high_retention_overlay(
                step_num=idx + 1,
                total_steps=len(scenes_data),
                chunks=chunks,
                active_chunk_idx=c_idx,
                overall_progress=overall_prog,
                subtext=sc["subtext"],
                tool_name=topic,
                tool_url=tool_url,
                has_live_scroll=has_live_scroll,
                has_video_broll=has_video_broll,
                img_path=frame_file,
                theme=theme
            )
            if vbox is not None and viewport_box is None:
                viewport_box = vbox
            clip = ImageClip(frame_file).set_duration(cdur)
            overlay_clips.append(clip)

    foreground_concat = concatenate_videoclips(overlay_clips, method="compose")

    layers = []
    if has_video_broll:
        layers.append(broll_clip)

    if has_live_scroll and viewport_box is not None and scroll_duration > 0.5:
        vx, vy, vw, vh = viewport_box
        resized_tall = tall_screenshot.resize((vw, max(int(tall_screenshot.height * (vw / tall_screenshot.width)), vh + 120)), Image.Resampling.LANCZOS)
        tall_arr = np.array(resized_tall, dtype=np.uint8)
        max_scroll_y = max(1, tall_arr.shape[0] - vh)

        def make_scroll_frame(t):
            prog = min(1.0, max(0.0, t / scroll_duration))
            eased = prog * prog * (3.0 - 2.0 * prog)
            y0 = int(max_scroll_y * eased)
            return tall_arr[y0:y0 + vh, 0:vw, :3]

        scroll_clip = VideoClip(make_scroll_frame, duration=scroll_duration).set_position((vx, vy)).set_start(0.0)
        layers.append(scroll_clip)

    layers.append(foreground_concat)

    if len(layers) > 1 and CompositeVideoClip is not None:
        final_visual = CompositeVideoClip(layers, size=(1080, 1920)).set_duration(total_duration)
    else:
        final_visual = foreground_concat.set_duration(total_duration)

    bg_vol = 0.14 if has_voiceover else 0.75
    bg_audio = fetch_automatic_background_track(total_duration, transition_times, volume_scale=bg_vol)

    if has_voiceover and voice_audio_clips and CompositeAudioClip is not None:
        final_audio = CompositeAudioClip([bg_audio] + voice_audio_clips).set_duration(total_duration)
    else:
        final_audio = bg_audio

    raw_temp_video = "raw_" + os.path.basename(output_video)
    final_video = final_visual.set_audio(final_audio)
    final_video.write_videofile(
        raw_temp_video,
        fps=30,
        codec="libx264",
        audio_codec="aac",
        audio_fps=48000,
        ffmpeg_params=["-pix_fmt", "yuv420p"],
        verbose=False,
        logger=None
    )

    transcode_to_instagram_reels_spec(raw_temp_video, output_video)

    print(
        f"Reels oluşturuldu (IG Master Spec) -> Süre: {total_duration:.1f}s | Erkek Ses (0ms trim): {'Evet' if has_voiceover else 'Hayır'} | "
        f"Canlı Scroll: {'Evet' if has_live_scroll else 'Hayır'} | Pexels B-Roll: {'Evet' if has_video_broll else 'Hayır'}"
    )
    return has_voiceover


def create_autonomous_story_image(item: dict, output_path: str, slot_name: str, theme: dict):
    accent = theme["accent"]
    secondary = theme["secondary"]
    ep_num = theme.get("episode", 1)
    topic = strip_unsupported_chars(item.get("topic", "Yeni AI Aracı"))
    hook = strip_unsupported_chars(item.get("hook", item.get("s1", "Saatler süren işi 15 saniyede bitiren AI")))
    solution = strip_unsupported_chars(item.get("solution", item.get("s2", topic + " ile işlemlerini ücretsiz tamamla.")))

    width, height = 1080, 1920
    canvas = build_textured_cyber_canvas(width, height, theme)
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle([64, 210, width - 64, 1610], radius=44, fill=theme["surface"], outline=accent, width=3)

    font_badge = load_font(24, bold=True)
    font_hero = load_font(56, bold=True)
    font_sub = load_font(33, bold=False)
    font_tool = load_font(31, bold=True)
    font_cta = load_font(26, bold=True)

    draw.rounded_rectangle([110, 270, 580, 332], radius=14, fill=accent)
    draw.text((134, 286), f"BÖLÜM #{ep_num}  •  YENİ AI KISAYOLU", fill=theme["accent_text"], font=font_badge)

    wrapped_hook = textwrap.fill(tr_upper(hook), width=19)
    draw.multiline_text((110, 385), wrapped_hook, fill=(255, 255, 255), font=font_hero, spacing=18)

    hb = draw.multiline_textbbox((110, 385), wrapped_hook, font=font_hero, spacing=18)
    sub_y = hb[3] + 38

    wrapped_sol = textwrap.fill(solution, width=32)
    draw.multiline_text((110, sub_y), wrapped_sol, fill=(195, 206, 225), font=font_sub, spacing=14)

    box_y1, box_y2 = 1115, 1415
    draw.rounded_rectangle([110, box_y1, width - 110, box_y2], radius=28, fill=(10, 14, 22), outline=secondary, width=2)
    draw.text((146, box_y1 + 28), "ARAÇ ADI: " + tr_upper(topic), fill=secondary, font=font_tool)
    draw.text((146, box_y1 + 88), "1. Son Reels açıklamasındaki 3 komutu kopyala", fill=(230, 236, 248), font=font_badge)
    draw.text((146, box_y1 + 136), "2. Doğrudan tıklanabilir site linki profildeki", fill=(230, 236, 248), font=font_badge)
    draw.text((146, box_y1 + 180), "   Telegram kanalında (t.me/aikisayol)", fill=accent, font=font_cta)

    draw.rounded_rectangle([110, 1465, width - 110, 1550], radius=20, fill=accent)
    draw.text((168, 1492), "PROFİLE GİR  >>>  TELEGRAM LİNKİNE TIKLA", fill=theme["accent_text"], font=font_cta)

    canvas.convert("RGB").save(output_path, "JPEG", quality=95)


def collect_weekly_top_tools(limit: int = 5) -> list:
    collected = []
    seen = set()

    if os.path.exists(HISTORY_DETAIL_FILE):
        try:
            with open(HISTORY_DETAIL_FILE, "r", encoding="utf-8") as f:
                records = json.load(f)
            for rec in reversed(records):
                t = str(rec.get("topic", "")).strip()
                u = str(rec.get("url", "")).strip()
                if t and t.lower() not in seen and u.startswith("http"):
                    seen.add(t.lower())
                    collected.append({
                        "topic": t,
                        "hook": rec.get("hook", ""),
                        "solution": rec.get("solution", "İşini saniyeler içinde hızlandıran ücretsiz yapay zeka aracı."),
                        "url": u
                    })
                if len(collected) >= limit:
                    break
        except Exception:
            pass

    if len(collected) < limit and os.path.exists(QUEUE_FILE):
        try:
            with open(QUEUE_FILE, "r", encoding="utf-8") as f:
                qdata = json.load(f)
            for s in ["aksam", "sabah", "ogle"]:
                for it in qdata.get(s, []):
                    t = str(it.get("topic", "")).strip()
                    u = extract_tool_url(it)
                    if t and t.lower() not in seen and u.startswith("http"):
                        seen.add(t.lower())
                        collected.append({
                            "topic": t,
                            "hook": it.get("hook", ""),
                            "solution": it.get("solution", "İşini saniyeler içinde hızlandıran ücretsiz yapay zeka aracı."),
                            "url": u
                        })
                    if len(collected) >= limit:
                        break
                if len(collected) >= limit:
                    break
        except Exception:
            pass

    return collected[:limit]


def render_carousel_slide_image(
    slide_idx: int,
    total_slides: int,
    title: str,
    subtitle: str,
    body_text: str,
    footer_badge: str,
    output_path: str,
    theme: dict
):
    width, height = 1080, 1350
    accent = theme["accent"]
    secondary = theme["secondary"]

    canvas = build_textured_cyber_canvas(width, height, theme)
    draw = ImageDraw.Draw(canvas)

    draw.rounded_rectangle([56, 56, width - 56, height - 56], radius=40, fill=theme["surface"], outline=accent, width=3)

    font_top = load_font(23, bold=True)
    font_big = load_font(56, bold=True)
    font_mid = load_font(34, bold=True)
    font_body = load_font(30, bold=False)

    pill_txt = f"AI KISAYOL ÖZEL DOSYA  •  {slide_idx}/{total_slides}"
    pb = draw.textbbox((0, 0), pill_txt, font=font_top)
    pw = (pb[2] - pb[0]) + 44
    draw.rounded_rectangle([104, 108, 104 + pw, 166], radius=14, fill=accent)
    draw.text((126, 123), pill_txt, fill=theme["accent_text"], font=font_top)
    draw.text((width - 280, 123), "@aikisayol.ai", fill=(195, 206, 225), font=font_top)

    wrapped_title = textwrap.fill(tr_upper(strip_unsupported_chars(title)), width=18)
    draw.multiline_text((104, 225), wrapped_title, fill=(255, 255, 255), font=font_big, spacing=16)
    tb = draw.multiline_textbbox((104, 225), wrapped_title, font=font_big, spacing=16)

    cur_y = tb[3] + 34
    if subtitle:
        wrapped_sub = textwrap.fill(strip_unsupported_chars(subtitle), width=30)
        draw.multiline_text((104, cur_y), wrapped_sub, fill=secondary, font=font_mid, spacing=12)
        sb = draw.multiline_textbbox((104, cur_y), wrapped_sub, font=font_mid, spacing=12)
        cur_y = sb[3] + 34

    if body_text:
        box_y2 = min(1110, cur_y + 340)
        draw.rounded_rectangle([104, cur_y, width - 104, box_y2], radius=24, fill=(10, 14, 22), outline=(255, 255, 255, 70), width=2)
        wrapped_body = textwrap.fill(strip_unsupported_chars(body_text), width=33)
        draw.multiline_text((136, cur_y + 32), wrapped_body, fill=(228, 235, 248), font=font_body, spacing=14)

    draw.rounded_rectangle([104, 1165, width - 104, 1245], radius=18, fill=(10, 14, 22), outline=accent, width=2)
    draw.text((138, 1190), tr_upper(strip_unsupported_chars(footer_badge))[:46], fill=accent, font=font_top)

    canvas.convert("RGB").save(output_path, "JPEG", quality=95)


def run_prepare_carousel():
    tools = collect_weekly_top_tools(limit=5)
    if len(tools) < 3:
        raise RuntimeError("HATA: Carousel olusturmak icin yeterli arac kaydi bulunamadi.")

    ep_num = get_next_episode_number()
    theme = pick_dynamic_theme("aksam", ep_num)
    slide_files = []

    s1_file = "carousel_slide_1.jpg"
    render_carousel_slide_image(
        slide_idx=1,
        total_slides=len(tools) + 2,
        title="HAFTANIN EN İYİ 5 ÜCRETSİZ AI ARACI",
        subtitle="Saatler süren işleri saniyelere indiren, mutlaka kaydetmen gereken seçki:",
        body_text="Bu kaydırmalı rehberde her aracın ne işe yaradığını ve ücretsiz kullanım adresini tek tek listeledik.",
        footer_badge="SAĞA KAYDIR -> 5 ARACI KEŞFET  •  KAYDETMEYİ UNUTMA",
        output_path=s1_file,
        theme=theme
    )
    slide_files.append(s1_file)

    caption_lines = [
        "🔥 HAFTANIN EN İYİ 5 ÜCRETSİZ YAPAY ZEKA ARACI (Kaydetmeyi Unutma!)\n"
    ]
    for idx, t in enumerate(tools, 1):
        sfile = f"carousel_slide_{idx + 1}.jpg"
        clean_domain = t["url"].replace("https://", "").replace("http://", "").rstrip("/") if t["url"] else "t.me/aikisayol"
        render_carousel_slide_image(
            slide_idx=idx + 1,
            total_slides=len(tools) + 2,
            title=f"#{idx}  {t['topic']}",
            subtitle=t.get("hook", "Ücretsiz Yapay Zeka Kısayolu"),
            body_text=f"{t['solution']}\n\nSite Adresi: {clean_domain}",
            footer_badge=f"SİTE: {clean_domain}  •  KAYDET & SONRAKİNE GEÇ ->",
            output_path=sfile,
            theme=theme
        )
        slide_files.append(sfile)
        caption_lines.append(f"{idx}️⃣ {t['topic']} ({clean_domain}) — {t['solution']}")

    last_file = f"carousel_slide_{len(tools) + 2}.jpg"
    render_carousel_slide_image(
        slide_idx=len(tools) + 2,
        total_slides=len(tools) + 2,
        title="TÜM LİNKLER TEK TIKLA PROFİLDE!",
        subtitle="Her gün yeni 1 ücretsiz yapay zeka aracı ve hazır komutlar paylaşıyoruz.",
        body_text="1. Bu gönderiyi sağ alttan KAYDET\n2. Yorumlara 'AI' yaz -> Linkler DM kutuna gelsin\n3. Yarınki yeni aracı kaçırmamak için @aikisayol.ai profilini TAKİP ET",
        footer_badge="ÜCRETSİZ ARŞİV -> T.ME/AIKISAYOL  •  TAKİP ET",
        output_path=last_file,
        theme=theme
    )
    slide_files.append(last_file)

    tr_tags = ["#yapayzeka", "#aiaraçları", "#ücretsizai", "#verimlilik", "#teknoloji", "#aikisayol"]
    en_tags = random.sample(["#ai", "#aitools", "#artificialintelligence", "#productivity", "#aitips", "#automation"], 4)
    caption_lines.append(
        "\n💾 Bu listeyi kaybetmemek için şimdi KAYDET!\n"
        "💬 Yorumlara 'AI' yaz, tıklanabilir linkleri DM kutuna göndereyim.\n"
        "⚡ Her gün yeni ücretsiz AI araçları için @aikisayol.ai profilini takip et!\n\n"
        + " ".join(tr_tags[:5] + en_tags)
    )

    with open(CAROUSEL_PENDING_FILE, "w", encoding="utf-8") as f:
        json.dump({
            "slides": slide_files,
            "caption": "\n".join(caption_lines),
            "tools": tools
        }, f, ensure_ascii=False, indent=2)

    print(f"PREPARE CAROUSEL TAMAMLANDI -> {len(slide_files)} slayt hazırlandı.")


def upload_binary_to_ig_resumable(local_path: str, media_type: str, caption: str = "", is_carousel_item: bool = False) -> str:
    if not IG_USER_ID or not IG_ACCESS_TOKEN or not os.path.exists(local_path):
        return ""

    file_size = os.path.getsize(local_path)
    create_url = f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media"

    data = {
        "media_type": media_type,
        "upload_type": "resumable",
        "access_token": IG_ACCESS_TOKEN
    }
    if caption:
        data["caption"] = caption[:2200]
    if media_type == "REELS":
        data["share_to_feed"] = "true"
    if is_carousel_item:
        data["is_carousel_item"] = "true"

    res = HTTP.post(create_url, data=data, timeout=45)
    if not res.ok:
        print(f"IG Resumable konteyner oluşturma hatası ({media_type}):", res.text)
        return ""

    res_json = res.json()
    creation_id = res_json.get("id", "")
    upload_uri = res_json.get("uri", f"https://rupload.facebook.com/ig-api-upload/v21.0/{creation_id}")

    if not creation_id:
        return ""

    with open(local_path, "rb") as f:
        binary_data = f.read()

    up_headers = {
        "Authorization": f"OAuth {IG_ACCESS_TOKEN}",
        "offset": "0",
        "file_size": str(file_size)
    }
    up_res = HTTP.post(upload_uri, headers=up_headers, data=binary_data, timeout=180)
    if not up_res.ok:
        print(f"IG Resumable dosya yükleme hatası ({local_path}):", up_res.status_code, up_res.text)
        return ""

    if not wait_for_ig_container(creation_id, max_wait_sec=180):
        return ""

    return creation_id


def publish_instagram_carousel(slide_files: list, caption: str, first_comment: str = "") -> str:
    if not IG_USER_ID or not IG_ACCESS_TOKEN or len(slide_files) < 2:
        return ""

    child_ids = []
    for idx, sfile in enumerate(slide_files, 1):
        cid = upload_binary_to_ig_resumable(sfile, media_type="IMAGE", is_carousel_item=True)
        if not cid:
            print(f"Carousel slayt {idx} yüklenemedi: {sfile}")
            return ""
        child_ids.append(cid)

    parent_res = HTTP.post(
        f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media",
        data={
            "media_type": "CAROUSEL",
            "children": ",".join(child_ids),
            "caption": caption[:2200],
            "access_token": IG_ACCESS_TOKEN
        },
        timeout=45
    )
    if not parent_res.ok:
        print("Carousel ana konteyner hatası:", parent_res.text)
        return ""

    creation_id = parent_res.json().get("id", "")
    if not creation_id or not wait_for_ig_container(creation_id, max_wait_sec=90):
        return ""

    pub_res = HTTP.post(
        f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media_publish",
        data={
            "creation_id": creation_id,
            "access_token": IG_ACCESS_TOKEN
        },
        timeout=45
    )
    if not pub_res.ok:
        print("Carousel yayınlama hatası:", pub_res.text)
        return ""

    media_id = pub_res.json().get("id", "")
    if media_id and first_comment:
        post_instagram_first_comment(media_id, first_comment)
    return media_id


def run_publish_carousel():
    if not os.path.exists(CAROUSEL_PENDING_FILE):
        run_prepare_carousel()

    with open(CAROUSEL_PENDING_FILE, "r", encoding="utf-8") as f:
        cdata = json.load(f)

    slide_files = cdata.get("slides", [])
    caption = cdata.get("caption", "")
    tools = cdata.get("tools", [])

    first_comment = (
        "🔗 Listedeki 5 aracın doğrudan tıklanabilir linkleri profildeki Telegram kanalımızda (t.me/aikisayol) "
        "tek mesajda sabitlendi! Linkleri DM'den almak için yoruma AI yazabilirsin ⚡"
    )
    media_id = publish_instagram_carousel(slide_files, caption, first_comment=first_comment)

    tg_lines = ["🏆 <b>HAFTANIN EN İYİ 5 ÜCRETSİZ AI ARACI</b>\n"]
    for idx, t in enumerate(tools, 1):
        m_url = resolve_monetized_url(t.get("url", ""), t.get("topic", ""))
        link_part = f' — <a href="{html.escape(m_url)}">Siteyi Aç</a>' if m_url else ""
        tg_lines.append(f"{idx}. <b>{html.escape(t['topic'])}</b>: {html.escape(t['solution'])}{link_part}")
    tg_lines.append("\n📲 <i>Beğendiysen arkadaşlarınla paylaşmayı unutma!</i>")
    send_telegram_message("\n".join(tg_lines), pin_this=True)

    if os.path.exists(CAROUSEL_PENDING_FILE):
        os.remove(CAROUSEL_PENDING_FILE)

    report = (
        f"🎠 <b>Haftalık Carousel Yayını Tamamlandı!</b>\n"
        f"• <b>Slayt Sayısı:</b> {len(slide_files)} sayfa\n"
        f"• <b>IG Carousel:</b> {'Yayında (' + media_id + ')' if media_id else 'Atlandı/Hata'}\n"
        f"• <b>Telegram Özet:</b> Gönderildi & Sabitlendi"
    )
    print(report)
    send_admin_alert(report)


def send_telegram_poll(question: str, options: list):
    if not question or not options or len(options) < 2 or not CHANNEL_ID:
        return
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPoll"
    try:
        payload = {
            "chat_id": CHANNEL_ID,
            "question": question[:255],
            "options": [str(opt)[:100] for opt in options[:6]],
            "is_anonymous": True
        }
        res = HTTP.post(url, json=payload, timeout=30)
        if not res.ok:
            print("Telegram anket API hatası:", res.status_code, res.text)
    except Exception as e:
        print("Telegram anket gönderilemedi:", e)


def send_telegram_message(text: str, tool_url: str = "", pin_this: bool = False):
    if not CHANNEL_ID:
        return False
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    buttons = []
    if tool_url and tool_url.startswith("http"):
        buttons.append([{"text": "🚀 ARACI ŞİMDİ ÜCRETSİZ AÇ", "url": tool_url}])
    share_text = quote("Her gün ücretsiz yapay zeka araçları ve hazır komutlar paylaşan kanal 👇")
    buttons.append([{"text": "📲 ARKADAŞINA PAYLAŞ", "url": f"https://t.me/share/url?url=https://t.me/aikisayol&text={share_text}"}])
    reply_markup = {"inline_keyboard": buttons}

    for attempt in range(1, 5):
        try:
            payload = {
                "chat_id": CHANNEL_ID,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
                "reply_markup": reply_markup
            }
            res = HTTP.post(url, json=payload, timeout=30)
            if not res.ok:
                payload.pop("parse_mode", None)
                res = HTTP.post(url, json=payload, timeout=30)
            res.raise_for_status()

            msg_id = res.json().get("result", {}).get("message_id")
            if pin_this and msg_id:
                pin_url = f"https://api.telegram.org/bot{BOT_TOKEN}/pinChatMessage"
                HTTP.post(pin_url, json={
                    "chat_id": CHANNEL_ID,
                    "message_id": msg_id,
                    "disable_notification": True
                }, timeout=20)
            return True
        except Exception as e:
            print("Telegram gönderim denemesi", attempt, "başarısız:", e)
            time.sleep(3)
    return False


def wait_for_ig_container(creation_id: str, max_wait_sec: int = 180) -> bool:
    status_url = f"https://graph.facebook.com/v21.0/{creation_id}"
    start = time.time()
    while time.time() - start < max_wait_sec:
        try:
            res = HTTP.get(status_url, params={
                "fields": "status_code,status",
                "access_token": IG_ACCESS_TOKEN
            }, timeout=20)
            data = res.json()
            code = data.get("status_code", "")
            if code == "FINISHED":
                return True
            if code in ("ERROR", "EXPIRED"):
                print("Instagram konteyner hatası:", data)
                return False
        except Exception as e:
            print("Instagram durum kontrolü hatası:", e)
        time.sleep(5)
    return False


def post_instagram_first_comment(media_id: str, comment_text: str) -> str:
    if not media_id or not comment_text or not IG_ACCESS_TOKEN:
        return ""
    comment_url = f"https://graph.facebook.com/v21.0/{media_id}/comments"
    for attempt in range(1, 4):
        time.sleep(4 * attempt)
        try:
            res = HTTP.post(comment_url, data={
                "message": comment_text[:2000],
                "access_token": IG_ACCESS_TOKEN
            }, timeout=30)
            if res.ok:
                cid = res.json().get("id", "")
                print(f"IG ilk yorum başarıyla atıldı (Deneme {attempt}): {cid}")
                return cid
            print(f"IG ilk yorum deneme {attempt} hatası:", res.status_code, res.text)
        except Exception as e:
            print(f"IG ilk yorum deneme {attempt} istisnası:", e)
    return ""


def send_instagram_private_dm_for_comment(comment_id: str, dm_text: str) -> bool:
    if not IG_USER_ID or not IG_ACCESS_TOKEN or not comment_id:
        return False
    dm_url = f"https://graph.facebook.com/v21.0/{IG_USER_ID}/messages"
    try:
        res = HTTP.post(
            dm_url,
            params={"access_token": IG_ACCESS_TOKEN},
            json={
                "recipient": {"comment_id": comment_id},
                "message": {"text": dm_text[:1000]}
            },
            timeout=25
        )
        return res.ok
    except Exception:
        return False


def fetch_ig_account_stats() -> str:
    if not IG_USER_ID or not IG_ACCESS_TOKEN:
        return ""
    try:
        res = HTTP.get(
            f"https://graph.facebook.com/v21.0/{IG_USER_ID}",
            params={
                "fields": "followers_count,media_count",
                "access_token": IG_ACCESS_TOKEN
            },
            timeout=15
        )
        if res.ok:
            d = res.json()
            followers = d.get("followers_count", 0)
            media_cnt = d.get("media_count", 0)
            return f"👥 Takipçi: <b>{followers}</b> • 🎬 Toplam Gönderi: <b>{media_cnt}</b>"
    except Exception:
        pass
    return ""


def load_handle_set(filepath: str) -> set:
    if not os.path.exists(filepath):
        return set()
    with open(filepath, "r", encoding="utf-8") as f:
        return {line.strip().lower().lstrip("@") for line in f if line.strip()}


def append_handle_set(filepath: str, usernames: list):
    if not usernames:
        return
    existing = load_handle_set(filepath)
    with open(filepath, "a", encoding="utf-8") as f:
        for u in usernames:
            clean = u.strip().lower().lstrip("@")
            if clean and clean not in existing:
                f.write(clean + "\n")
                existing.add(clean)


def reply_to_instagram_mentions(replied_ids: set, newly_replied: list) -> int:
    if not IG_USER_ID or not IG_ACCESS_TOKEN:
        return 0
    mention_replies = 0
    try:
        res = HTTP.get(
            f"https://graph.facebook.com/v21.0/{IG_USER_ID}",
            params={
                "fields": "mentioned_comment.limit(5){id,text,username},mentioned_media.limit(5){id,caption,username}",
                "access_token": IG_ACCESS_TOKEN
            },
            timeout=20
        )
        if not res.ok:
            return 0
        data = res.json()

        for mc in data.get("mentioned_comment", {}).get("data", []):
            mc_id = str(mc.get("id", "")).strip()
            mc_user = str(mc.get("username", "")).strip()
            if not mc_id or ("mention_" + mc_id) in replied_ids or mc_user.lower() == "aikisayol.ai":
                continue
            r = HTTP.post(
                f"https://graph.facebook.com/v21.0/{IG_USER_ID}/mentions",
                data={
                    "comment_id": mc_id,
                    "message": f"Etiket için teşekkürler @{mc_user} ⚡ Her gün yeni ücretsiz yapay zeka araçları ve hazır komutlar için sayfamıza bekliyoruz 🚀",
                    "access_token": IG_ACCESS_TOKEN
                },
                timeout=20
            )
            if r.ok:
                mention_replies += 1
                newly_replied.append("mention_" + mc_id)

        for mm in data.get("mentioned_media", {}).get("data", []):
            mm_id = str(mm.get("id", "")).strip()
            mm_user = str(mm.get("username", "")).strip()
            if not mm_id or ("mention_" + mm_id) in replied_ids or mm_user.lower() == "aikisayol.ai":
                continue
            r = HTTP.post(
                f"https://graph.facebook.com/v21.0/{IG_USER_ID}/mentions",
                data={
                    "media_id": mm_id,
                    "message": f"Harika paylaşım @{mm_user} ⚡ Günlük ücretsiz yapay zeka araçları arşivimiz için profilimize göz atabilirsiniz 🚀",
                    "access_token": IG_ACCESS_TOKEN
                },
                timeout=20
            )
            if r.ok:
                mention_replies += 1
                newly_replied.append("mention_" + mm_id)
    except Exception as e:
        print("Mentions kontrol hatası:", e)
    return mention_replies


def run_instagram_comment_auto_responder(max_replies: int = 20):
    if not IG_USER_ID or not IG_ACCESS_TOKEN:
        print("Bilgi: IG_USER_ID veya IG_ACCESS_TOKEN eksik, yorum yanıtlayıcı atlandı.")
        return

    replied_ids = load_handle_set(IG_REPLIED_COMMENTS_FILE)
    newly_replied = []
    public_reply_count = 0
    dm_sent_count = 0

    link_reply_templates = [
        "Selam @{user} ⚡ Aracın doğrudan bağlantısı ve kopyalanabilir komutları profilimizdeki Telegram kanalında (t.me/aikisayol) sabitlendi! Ayrıca DM kutunu da kontrol edebilirsin 🚀",
        "Merhaba @{user} 🚀 İstediğin aracın linkini DM kutuna gönderdim! Tüm ücretsiz araç arşivimize profildeki Telegram linkinden (t.me/aikisayol) tek tıkla ulaşabilirsin ⚡",
        "Selam @{user} 🔥 Bağlantıyı mesaj kutuna ilettim, ayrıca profilimizdeki Telegram kanalında (t.me/aikisayol) hazır komutlarıyla birlikte sabitlendi!"
    ]
    general_reply_templates = [
        "Teşekkürler @{user} ⚡ Her gün paylaştığımız yeni ücretsiz AI araçlarını kaçırmamak için takip etmeyi unutma 🚀",
        "Çok teşekkürler @{user} 🔥 Yarınki yeni yapay zeka kısayolu için profilimizi takipte kal, tüm arşiv profil linkinde ⚡",
        "Eyvallah @{user} 🚀 Her gün 1 yeni ücretsiz AI aracı paylaşıyoruz, profildeki Telegram kanalımıza da bekleriz ⚡"
    ]

    try:
        media_res = HTTP.get(
            f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media",
            params={
                "fields": "id,caption,permalink,timestamp",
                "limit": 8,
                "access_token": IG_ACCESS_TOKEN
            },
            timeout=25
        )
        if not media_res.ok:
            print("IG medya listesi alınamadı:", media_res.text)
            return

        media_list = media_res.json().get("data", [])
        for media in media_list:
            media_id = media.get("id", "")
            caption = media.get("caption", "")
            url_match = re.search(r"(?:https?://)?[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(?:/[^\s]*)?", caption)
            raw_found = url_match.group(0).rstrip(".,;!)") if url_match else "https://t.me/aikisayol"
            base_link = raw_found if raw_found.startswith("http") else ("https://" + raw_found)
            extracted_link = resolve_monetized_url(base_link, caption[:80])

            c_res = HTTP.get(
                f"https://graph.facebook.com/v21.0/{media_id}/comments",
                params={
                    "fields": "id,text,username,timestamp,replies{id,username}",
                    "limit": 35,
                    "access_token": IG_ACCESS_TOKEN
                },
                timeout=25
            )
            if not c_res.ok:
                continue

            for c in c_res.json().get("data", []):
                cid = str(c.get("id", "")).strip()
                ctext = str(c.get("text", "")).strip()
                cuser = str(c.get("username", "")).strip()

                if not cid or cid in replied_ids or cuser.lower() == "aikisayol.ai":
                    continue
                if public_reply_count >= max_replies:
                    break

                existing_replies = c.get("replies", {}).get("data", [])
                if any(r.get("username", "").lower() == "aikisayol.ai" for r in existing_replies):
                    newly_replied.append(cid)
                    continue

                wants_link = any(k in ctext.lower() for k in [
                    "ai", "link", "site", "nedir", "isim", "adı", "adi", "at", "gönder", "istiyorum", "merak", "prompt", "komut"
                ])
                if wants_link:
                    reply_msg = random.choice(link_reply_templates).format(user=cuser)
                else:
                    reply_msg = random.choice(general_reply_templates).format(user=cuser)

                rep_res = HTTP.post(
                    f"https://graph.facebook.com/v21.0/{cid}/replies",
                    data={
                        "message": reply_msg[:1000],
                        "access_token": IG_ACCESS_TOKEN
                    },
                    timeout=25
                )
                if rep_res.ok:
                    public_reply_count += 1
                    newly_replied.append(cid)
                    if wants_link:
                        dm_body = (
                            f"Selam! İstediğin yapay zeka aracının doğrudan bağlantısı: {extracted_link}\n\n"
                            f"Her gün paylaştığımız tüm ücretsiz araç ve kopyala-yapıştır komut arşivi için Telegram kanalımız: https://t.me/aikisayol ⚡"
                        )
                        if send_instagram_private_dm_for_comment(cid, dm_body):
                            dm_sent_count += 1
                time.sleep(1.5)

        mention_count = reply_to_instagram_mentions(replied_ids, newly_replied)
        append_handle_set(IG_REPLIED_COMMENTS_FILE, newly_replied)

        if public_reply_count > 0 or mention_count > 0:
            send_admin_alert(
                f"💬 <b>Instagram Etkileşim Botu:</b> {public_reply_count} yoruma yanıt verildi "
                f"({dm_sent_count} DM gönderildi, {mention_count} etiket yanıtlandı)."
            )
        print(f"IG Etkileşim Botu tamamlandı: {public_reply_count} yorum, {dm_sent_count} DM, {mention_count} etiket.")
    except Exception as e:
        print("IG Yorum Yanıtlayıcı hatası:", e)


def publish_instagram_reels_direct(local_video_path: str, caption: str, first_comment: str = "") -> tuple:
    if not IG_USER_ID or not IG_ACCESS_TOKEN or not os.path.exists(local_video_path):
        print("Bilgi: Instagram bilgileri veya video dosyası eksik, Reels paylaşımı atlandı.")
        return "", ""

    creation_id = upload_binary_to_ig_resumable(local_video_path, media_type="REELS", caption=caption)
    if not creation_id:
        return "", ""

    pub_url = f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media_publish"
    pub_res = HTTP.post(pub_url, data={
        "creation_id": creation_id,
        "access_token": IG_ACCESS_TOKEN
    }, timeout=45)
    if not pub_res.ok:
        print("IG Reels yayınlama hatası:", pub_res.text)
        return "", ""

    media_id = pub_res.json().get("id", "")
    comment_id = post_instagram_first_comment(media_id, first_comment) if media_id else ""
    return media_id, comment_id


def publish_instagram_story_direct(local_image_path: str) -> str:
    if not IG_USER_ID or not IG_ACCESS_TOKEN or not os.path.exists(local_image_path):
        return ""

    creation_id = upload_binary_to_ig_resumable(local_image_path, media_type="STORIES")
    if not creation_id:
        return ""

    pub_url = f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media_publish"
    pub_res = HTTP.post(pub_url, data={
        "creation_id": creation_id,
        "access_token": IG_ACCESS_TOKEN
    }, timeout=45)
    if not pub_res.ok:
        print("IG Story yayınlama hatası:", pub_res.text)
        return ""
    return pub_res.json().get("id", "")


def extract_prompts_from_tg_text(tg_text: str) -> list:
    if not tg_text:
        return []
    codes = re.findall(r"<code>(.*?)</code>", tg_text, flags=re.DOTALL | re.IGNORECASE)
    cleaned = []
    for c in codes:
        txt = re.sub(r"<[^>]+>", "", html.unescape(c)).strip()
        if len(txt) >= 12:
            cleaned.append(txt)
    return cleaned


def build_ig_caption(item: dict, tool_url: str, episode_num: int) -> str:
    topic = item.get("topic", "AI Kısayol")
    sol = item.get("solution", item.get("reels_cap", ""))

    # 1) Ana açıklama gövdesini al
    if item.get("ig_caption"):
        cap = re.sub(r"\n#[^\n]+$", "", item["ig_caption"].strip()).strip()
    else:
        cap = (
            f"⚡ BÖLÜM #{episode_num} | {topic} — {sol}\n\n"
            f"💾 Kaybetmemek için şimdi KAYDET, doğrudan link için yoruma 'AI' yaz!\n"
            f"🚀 Bölüm #{episode_num + 1}'i kaçırmamak için @aikisayol.ai profilini takip et."
        )

    # 2) Açıklamada gerçek prompt/komut var mı kontrol et; yoksa OTOMATİK ekle!
    has_prompt_in_cap = bool(
        re.search(r"1[\)\.]\s*[\"“']|kopyala[- ]yapıştır|hazır\s+(?:kullanım\s+)?komut|örnek\s+komut", cap, flags=re.IGNORECASE)
    )
    if not has_prompt_in_cap:
        tg_prompts = extract_prompts_from_tg_text(str(item.get("tg_text", "")))
        if tg_prompts:
            prompt_block = "\n\n📌 Hazır Kopyala-Yapıştır Komut:\n" + "\n".join(
                f'{i}) "{p}"' for i, p in enumerate(tg_prompts[:3], 1)
            )
        else:
            prompt_block = (
                f"\n\n📌 {topic} İçin 3 Hazır Kullanım Komutu:\n"
                f'1) "{topic} ile bana başlangıç seviyesinde adım adım bir uygulama planı hazırla."\n'
                f'2) "{topic} kullanarak içerik üretim süremi yarıya indirecek 5 pratik ipucu ver."\n'
                f'3) "Bu çıktıyı sosyal medyada paylaşabileceğim kısa ve dikkat çekici bir özet haline getir."'
            )
        cap = f"{cap}{prompt_block}"

    if tool_url and tool_url not in cap:
        cap += f"\n\n🔗 Site: {tool_url.replace('https://', '').replace('http://', '').rstrip('/')}"

    tr_tags = ["#yapayzeka", "#aiaraçları", "#ücretsizai", "#verimlilik", "#teknoloji", "#otomasyon", "#aikisayol"]
    en_tags = random.sample(["#ai", "#aitools", "#artificialintelligence", "#productivity", "#aitips", "#automation", "#chatgpt"], 4)
    all_tags = " ".join(tr_tags[:5] + en_tags)
    return f"{cap}\n\n{all_tags}"


def build_ig_first_comment(item: dict) -> str:
    if item.get("first_comment"):
        return item["first_comment"].strip()
    return (
        "🔗 Bu aracın doğrudan tıklanabilir linki ve kopyala-yapıştır komutları profildeki "
        "Telegram kanalımızda (t.me/aikisayol) sabitlendi! Linki DM'den almak için yoruma AI yazabilirsin ⚡"
    )


def parse_sub_count(subs_str: str) -> int:
    if not subs_str or subs_str == "?":
        return 0
    s = subs_str.upper().replace(" ", "").replace(",", ".").strip()
    try:
        if "M" in s:
            return int(float(re.sub(r"[^0-9.]", "", s)) * 1_000_000)
        if "K" in s:
            return int(float(re.sub(r"[^0-9.]", "", s)) * 1_000)
        digits = re.sub(r"[^0-9]", "", s)
        return int(digits) if digits else 0
    except Exception:
        return 0


def format_sub_count(num: int) -> str:
    if num <= 0:
        return "?"
    if num >= 1_000_000:
        return f"{num / 1_000_000:.1f}M"
    if num >= 1_000:
        return f"{num / 1_000:.1f}K"
    return str(num)


def discover_from_telegram_directories_and_search(reported_set: set) -> list:
    ignore_paths = {
        "s", "joinchat", "share", "addstickers", "addlist", "boost",
        "giftcode", "proxy", "socks", "setlanguage", "durov", "telegram",
        "aikisayol", "iv", "login", "contact", "faq", "apps", "c", "bg"
    }
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
        "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7"
    }
    discovered = []

    def extract_handles_from_html(raw_html: str):
        decoded = unquote(raw_html)
        found = re.findall(r"(?:https?://)?(?:www\.)?t\.me/(?:s/)?([a-zA-Z0-9_]{5,32})", decoded)
        for h in found:
            hl = h.lower()
            if hl not in ignore_paths and hl not in reported_set and not hl.endswith("bot"):
                if h not in discovered:
                    discovered.append(h)

    dir_urls = [
        "https://telegramchannels.me/tr",
        "https://telegramchannels.me/channels?lang=tr",
        "https://tlgrm.eu/channels",
        "https://combot.org/telegram/top/groups?lng=tr"
    ]
    for durl in dir_urls:
        try:
            r = FAST_HTTP.get(durl, headers=headers, timeout=10)
            if r.ok:
                extract_handles_from_html(r.text)
        except Exception:
            pass
        time.sleep(0.35)

    search_queries = [
        'site:t.me "reklam" "abone"',
        'site:t.me "tanıtım" "abone"',
        'site:t.me "ingilizce" "kelime" "abone"',
        'site:t.me "indirim" "fırsat" "abone"',
        'site:t.me "yapay zeka" "abone"',
        'site:t.me "girişimcilik" OR "e-ticaret" "abone"',
        'site:t.me "pdf" OR "kitap" "abone"',
        'site:t.me "kişisel gelişim" "abone"',
        'site:t.me "teknoloji" "yazılım" "abone"',
        'site:t.me "film" OR "dizi" "abone"',
        'site:t.me "sosyal medya" "tasarım" "abone"',
        'site:t.me "borsa" OR "finans" "abone"'
    ]
    for q in random.sample(search_queries, 5):
        for engine_url in [
            f"https://www.bing.com/search?q={quote(q)}&count=30",
            f"https://search.yahoo.com/search?p={quote(q)}"
        ]:
            try:
                r = FAST_HTTP.get(engine_url, headers=headers, timeout=10)
                if r.ok:
                    extract_handles_from_html(r.text)
            except Exception:
                pass
            time.sleep(0.35)

    return discovered


def fetch_s4s_candidates_from_gemini(reported_set: set) -> list:
    if not GEMINI_API_KEY:
        return []
    excluded = ", ".join(list(reported_set)[-120:])
    prompt = f"""
Türkiye'de Telegram'da gerçekten var olan ve aktif paylaşım yapan; yapay zeka, teknoloji, eğitim, İngilizce, kitap/PDF, indirim/fırsat, girişimcilik, kişisel gelişim, sosyal medya veya kültür-sanat kategorilerindeki 30 Telegram kanalının kullanıcı adını (username) listele.

DAHA ÖNCE RAPORLANANLAR (BUNLARI YAZMA):
{excluded}

KURALLAR:
- Sadece gerçekte var olan, bilinen veya aktif Türkçe Telegram kanallarının kullanıcı adlarını yaz.
- Başında @ olmadan sadece JSON dizisi döndür: ["kanal1", "kanal2"]
"""
    for model_name in ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-3-flash-preview"]:
        api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
        gen_config = {"responseMimeType": "application/json", "temperature": 0.9}
        if "2.5" in model_name or "3" in model_name:
            gen_config["thinkingConfig"] = {"thinkingBudget": 0}
        try:
            res = HTTP.post(
                api_url,
                json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gen_config},
                timeout=30
            )
            if not res.ok:
                continue
            raw = res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            raw = re.sub(r"^```json\s*|\s*```$", "", raw, flags=re.MULTILINE).strip()
            items = json.loads(raw)
            if isinstance(items, list):
                return [str(x).strip().lstrip("@") for x in items if str(x).strip()]
        except Exception as e:
            print("S4S Gemini aday hatasi:", e)
    return []


def detect_channel_niche(title_and_desc: str) -> str:
    txt = title_and_desc.lower()
    if any(k in txt for k in ["ingilizce", "english", "kelime", "dil", "ielts", "toefl", "almanca", "ispanyolca"]):
        return "Dil & Eğitim"
    if any(k in txt for k in ["ticaret", "girişim", "para", "kazan", "amazon", "etsy", "shopify", "borsa", "kripto", "finans", "yatırım"]):
        return "Girişim & Finans"
    if any(k in txt for k in ["indirim", "fırsat", "kampanya", "kupon", "bedava", "ücretsiz", "aktüel"]):
        return "Fırsat & İndirim"
    if any(k in txt for k in ["kitap", "pdf", "ders", "yks", "kpss", "sınav", "öğrenci", "not", "üniversite"]):
        return "Öğrenci & Kitap"
    if any(k in txt for k in ["gelişim", "psikoloji", "motivasyon", "verimlilik", "alışkanlık", "sözler"]):
        return "Kişisel Gelişim"
    if any(k in txt for k in ["tasarım", "canva", "instagram", "tiktok", "pazarlama", "sosyal medya", "reklam"]):
        return "Sosyal Medya & Tasarım"
    if any(k in txt for k in ["film", "dizi", "sinema", "müzik", "oyun", "steam", "epic"]):
        return "Kültür, Oyun & Eğlence"
    if any(k in txt for k in ["yapay zeka", "ai", "yazılım", "kod", "teknoloji", "uygulama"]):
        return "Teknoloji & AI"
    return "Genel & Bilgi"


def verify_via_telegram_bot_api(clean_user: str) -> dict:
    try:
        res = FAST_HTTP.get(
            f"https://api.telegram.org/bot{BOT_TOKEN}/getChat",
            params={"chat_id": f"@{clean_user}"},
            timeout=8
        )
        if not res.ok:
            return {"exists": False}
        data = res.json()
        if not data.get("ok"):
            return {"exists": False}
        chat = data.get("result", {})
        ctype = chat.get("type", "")
        if ctype not in ("channel", "supergroup"):
            return {"exists": False}

        cnt_res = FAST_HTTP.get(
            f"https://api.telegram.org/bot{BOT_TOKEN}/getChatMemberCount",
            params={"chat_id": f"@{clean_user}"},
            timeout=8
        )
        member_count = cnt_res.json().get("result", 0) if cnt_res.ok else 0
        return {
            "exists": True,
            "type": ctype,
            "title": chat.get("title", clean_user),
            "description": chat.get("description", ""),
            "member_count": member_count
        }
    except Exception:
        return {"exists": False}


def is_personal_telegram_user(handle: str, cache: dict) -> bool:
    hl = handle.lower().strip().lstrip("@")
    if hl in cache:
        return cache[hl]

    channel_words = (
        "duyuru", "kanal", "channel", "haber", "arsiv", "arşiv", "resmi",
        "official", "grup", "group", "sohbet", "chat", "yedek", "backup",
        "reklam", "ilan", "promo", "medya", "media", "tv", "gazete", "dergi"
    )
    if hl.endswith("bot") or any(w in hl for w in channel_words):
        cache[hl] = False
        return False

    api_check = verify_via_telegram_bot_api(hl)
    if api_check.get("exists"):
        cache[hl] = False
        return False

    try:
        r = FAST_HTTP.get(
            f"https://t.me/{hl}",
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AIKisayolS4S/9.0"},
            timeout=7
        )
        if r.ok:
            page = r.text
            if "tgme_page_title" not in page:
                cache[hl] = False
                return False
            extra_match = re.search(r'class="tgme_page_extra"[^>]*>(.*?)</div>', page, flags=re.DOTALL)
            extra_txt = extra_match.group(1).lower() if extra_match else ""
            if any(k in extra_txt for k in ["subscriber", "member", "abone", "üye", "bot"]):
                cache[hl] = False
                return False
            cache[hl] = True
            return True
    except Exception:
        pass

    cache[hl] = False
    return False


def extract_prioritized_handles(text_blob: str, pattern: str) -> list:
    prioritized = []
    contact_ctx = re.findall(
        r"(?:admin|reklam|ileti[sş]im|i[sş]birli[gğ]i|tan[ıi]t[ıi]m|y[oö]netici|kurucu|sahibi|contact|ads|promo|dm|ula[sş])[^@\n]{0,45}" + pattern,
        text_blob,
        flags=re.IGNORECASE
    )
    for h in contact_ctx:
        if h not in prioritized:
            prioritized.append(h)

    all_found = re.findall(pattern, text_blob)
    for h in all_found:
        if h not in prioritized:
            prioritized.append(h)
    return prioritized


def inspect_telegram_channel_deep(username: str, user_check_cache: dict) -> dict:
    clean_user = username.strip().lstrip("@")
    url = f"https://t.me/s/{clean_user}"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AIKisayolS4S/9.0"}

    ignore = {
        clean_user.lower(), "aikisayol", "telegram", "joinchat",
        "share", "addstickers", "addlist", "boost", "giftcode",
        "proxy", "socks", "setlanguage", "durov", "iv", "s"
    }
    handle_pattern = r"(?:@|https?://t\.me/(?:s/)?)([a-zA-Z0-9_]{4,32})"

    title_text = ""
    desc_text = ""
    sub_num = 0
    subs_display = "?"
    days_ago = None
    bio_handles = []
    post_handles = []
    exists = False

    try:
        r = FAST_HTTP.get(url, headers=headers, timeout=9)
        if r.ok and ("tgme_channel_info" in r.text or "tgme_page_title" in r.text):
            exists = True
            html_body = r.text

            title_match = re.search(r'class="tgme_(?:channel_info_header|page)_title"[^>]*>(.*?)</div>', html_body, flags=re.DOTALL)
            if title_match:
                title_text = re.sub(r"<[^>]+>", " ", title_match.group(1)).strip()

            sub_match = re.search(r'class="counter_value">([^<]+)</span>', html_body)
            if not sub_match:
                sub_match = re.search(r'class="tgme_page_extra"[^>]*>([^<]+)</div>', html_body)
            if sub_match:
                subs_display = sub_match.group(1).strip()
                sub_num = parse_sub_count(subs_display)
                if sub_num > 0:
                    subs_display = format_sub_count(sub_num)

            desc_match = re.search(r'class="tgme_(?:channel_info|page)_description"[^>]*>(.*?)</div>', html_body, flags=re.DOTALL)
            desc_html = desc_match.group(1) if desc_match else ""
            desc_text = re.sub(r"<[^>]+>", " ", desc_html).strip()

            bio_handles = extract_prioritized_handles(desc_html, handle_pattern)
            post_handles = extract_prioritized_handles(html_body[-50000:], handle_pattern)

            dates = re.findall(r'datetime="(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[^"]*)"', html_body)
            parsed_dates = []
            for d_str in dates:
                try:
                    dt = datetime.fromisoformat(d_str.replace("Z", "+00:00"))
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    parsed_dates.append(dt)
                except Exception:
                    pass
            if parsed_dates:
                last_dt = max(parsed_dates)
                days_ago = max(0, (datetime.now(timezone.utc) - last_dt).days)
    except Exception:
        pass

    if not exists or sub_num == 0:
        api_info = verify_via_telegram_bot_api(clean_user)
        if api_info.get("exists"):
            exists = True
            if not title_text:
                title_text = api_info.get("title", clean_user)
            if not desc_text:
                desc_text = api_info.get("description", "")
                for h in extract_prioritized_handles(desc_text, handle_pattern):
                    if h not in bio_handles:
                        bio_handles.append(h)
            if api_info.get("member_count", 0) > 0:
                sub_num = api_info["member_count"]
                subs_display = format_sub_count(sub_num)

    if not exists:
        return {"valid": False, "snowball": []}

    candidate_handles = list(dict.fromkeys(bio_handles + post_handles))
    admin_handle = ""
    non_admin_channels = []

    checked_admins = 0
    for h in candidate_handles:
        hl = h.lower()
        if hl in ignore or hl.endswith("bot"):
            continue
        if not admin_handle and checked_admins < 4:
            checked_admins += 1
            if is_personal_telegram_user(h, user_check_cache):
                admin_handle = h
                continue
        non_admin_channels.append(h)

    snowball_channels = list(dict.fromkeys([
        h for h in (non_admin_channels + candidate_handles)
        if h.lower() not in ignore and not h.lower().endswith("bot") and h.lower() != admin_handle.lower()
    ]))[:15]

    if sub_num > 250000 or (0 < sub_num < 80):
        return {"valid": False, "snowball": snowball_channels}

    if days_ago is not None and days_ago > 45:
        return {"valid": False, "snowball": snowball_channels}

    niche_label = detect_channel_niche(f"{title_text} {desc_text}")
    activity_str = "Bugün aktif" if days_ago == 0 else (f"{days_ago} gün önce aktif" if days_ago is not None else "Aktif kanal")

    return {
        "valid": True,
        "channel": clean_user,
        "title": (title_text or clean_user)[:45],
        "niche": niche_label,
        "subs": subs_display,
        "sub_num": sub_num,
        "days_ago": days_ago if days_ago is not None else 15,
        "activity_str": activity_str,
        "admin": admin_handle,
        "snowball": snowball_channels
    }


def run_daily_s4s_hunter(max_found: int = 8):
    if not ADMIN_CHAT_ID:
        raise RuntimeError("HATA: ADMIN_CHAT_ID GitHub Secrets icinde tanimli degil!")

    reported = load_handle_set(S4S_REPORTED_FILE)
    visited = load_handle_set(S4S_VISITED_FILE)

    if len(visited) > 2500:
        visited_list = load_history_list(S4S_VISITED_FILE)[-1200:]
        with open(S4S_VISITED_FILE, "w", encoding="utf-8") as f:
            for item in visited_list:
                f.write(item + "\n")
        visited = set(visited_list)

    web_candidates = discover_from_telegram_directories_and_search(reported)
    gemini_candidates = fetch_s4s_candidates_from_gemini(reported)

    real_network_hubs = [
        "webtekno", "shiftdeletenet", "donanimhaber", "bundlehaber", "pusholder",
        "bpthaber", "bosunatiklama", "darkwebhaber", "evrimagaci", "kayiprihtim",
        "onedio", "listelist", "yemekcom", "nefisyemektarifleri", "eksisozluk",
        "indirimkodu", "firsatbufirsat", "donanimhaberfirsat", "sicakfirsatlar",
        "yapayzeka", "yapayzekaturkiye", "teknoloji", "yazilim", "siberguvenlik",
        "ingilizce", "ingilizcekelime", "ingilizceogren", "yds", "kpss", "yks",
        "kitap", "pdfkitap", "kitapozetleri", "edebiyat", "psikoloji", "kisiselgelisim",
        "eticaret", "girisimcilik", "finans", "borsa", "ekonomi", "kriptopara",
        "sinema", "film", "dizi", "muzik", "oyun", "steam", "sosyalmedya", "tasarim"
    ]
    random.shuffle(real_network_hubs)

    queue_pool = []
    seen_in_pool = set()

    def push_to_pool(handle_list: list, front: bool = False):
        for raw_h in handle_list:
            clean = raw_h.strip().lstrip("@")
            cl = clean.lower()
            if not clean or cl in reported or cl in seen_in_pool or cl.endswith("bot"):
                continue
            seen_in_pool.add(cl)
            if front:
                queue_pool.insert(0, clean)
            else:
                queue_pool.append(clean)

    unvisited_web = [c for c in web_candidates if c.lower() not in visited]
    unvisited_gem = [c for c in gemini_candidates if c.lower() not in visited]
    unvisited_hubs = [c for c in real_network_hubs if c.lower() not in visited]
    revisit_hubs = [c for c in real_network_hubs if c.lower() in visited]

    push_to_pool(unvisited_web)
    push_to_pool(unvisited_gem)
    push_to_pool(unvisited_hubs)
    push_to_pool(revisit_hubs[:15])

    verified = []
    newly_visited = []
    user_check_cache = {}
    max_inspections = 130
    inspections = 0

    while queue_pool and inspections < max_inspections and len(verified) < max_found:
        cand = queue_pool.pop(0)
        cl = cand.lower()
        if cl in reported:
            continue

        newly_visited.append(cl)
        inspections += 1
        info = inspect_telegram_channel_deep(cand, user_check_cache)

        snowballs = info.get("snowball", [])
        if snowballs:
            fresh_sb = [s for s in snowballs if s.lower() not in visited and s.lower() not in reported]
            push_to_pool(fresh_sb, front=True)

        if info.get("valid"):
            verified.append(info)
            reported.add(cl)

        time.sleep(0.18)

    append_handle_set(S4S_VISITED_FILE, newly_visited)
    append_handle_set(S4S_REPORTED_FILE, [v["channel"] for v in verified])

    if not verified:
        ok = send_admin_alert(
            f"🔍 <b>S4S Kanal Avcısı:</b> {inspections} kanal düğümü tarandı ancak kriterlere uyan yeni kanal bulunamadı. "
            f"Bir sonraki turda yeni dizin sayfaları taranacak."
        )
        if not ok:
            raise RuntimeError("Telegram yonetici mesaji gonderilemedi. ADMIN_CHAT_ID degerini kontrol et.")
        return

    verified.sort(key=lambda x: (0 if x.get("admin") else 1, x.get("days_ago", 99)))

    short_pitch = (
        "Selam! @aikisayol (Ücretsiz AI Araçları & Kısayollar) kanalının yöneticisiyim. "
        "Uygun görürsen karşılıklı tanıtım (S4S) yaparak birbirimize aktif takipçi kazandırabiliriz ⚡"
    )
    encoded_pitch = quote(short_pitch)

    chunk_size = 4
    for batch_start in range(0, len(verified), chunk_size):
        batch = verified[batch_start:batch_start + chunk_size]
        lines = []
        if batch_start == 0:
            lines.append(f"🚀 <b>S4S AKTİF KANAL & ADMİN RAPORU</b> ({len(verified)} Kanal / {inspections} Tarama)\n")

        keyboard_rows = []
        for offset, v in enumerate(batch):
            num = batch_start + offset + 1
            ch_safe = html.escape(v["channel"])
            niche_safe = html.escape(v["niche"])
            subs_safe = html.escape(str(v["subs"]))
            act_safe = html.escape(v["activity_str"])
            ch_link = f"https://t.me/{v['channel']}"

            if v["admin"]:
                adm_safe = html.escape(v["admin"])
                dm_link = f"https://t.me/{v['admin']}?text={encoded_pitch}"
                contact_line = f"👤 Doğrulanmış Admin: @{adm_safe}"
                keyboard_rows.append([
                    {"text": f"📨 {num}. @{v['admin']}'e S4S At", "url": dm_link},
                    {"text": "📢 Kanalı Gör", "url": ch_link}
                ])
            else:
                contact_line = "👤 Admin: Biyografide kişisel hesap yok (Yorumlardan ulaş)"
                keyboard_rows.append([
                    {"text": f"📢 {num}. @{v['channel']} Kanalını Aç", "url": ch_link}
                ])

            lines.append(
                f"{num}. 📢 <a href=\"{ch_link}\">@{ch_safe}</a> [{niche_safe}]\n"
                f"   📊 {subs_safe} abone • 🕒 {act_safe}\n"
                f"   {contact_line}"
            )

        if batch_start + chunk_size >= len(verified):
            lines.append(
                f"\n📋 <b>Tek Dokunuşla Kopyalanabilir S4S Mesajı:</b>\n"
                f"<code>{html.escape(short_pitch)}</code>"
            )

        ok = send_admin_alert("\n\n".join(lines), reply_markup={"inline_keyboard": keyboard_rows})
        if not ok:
            raise RuntimeError("S4S raporu hazirlandi ama Telegram'a gonderilemedi. ADMIN_CHAT_ID kontrol et.")
        time.sleep(0.5)

    print(f"S4S Avcısı tamamlandı: {len(verified)} yeni aktif kanal raporlandı.")


def run_prepare(slot_name: str):
    ensure_affiliate_config()
    ensure_pinned_showcase_covers()

    item, remaining = peek_queue(slot_name)
    if "tome" in item.get("topic", "").lower() or "tome.app" in item.get("url", "").lower():
        item = FALLBACK_ITEMS.get(slot_name, FALLBACK_ITEMS["sabah"])

    ep_num = get_next_episode_number()
    ts_tag = int(time.time())

    reels_file = f"reels_ep_{ep_num}_{ts_tag}.mp4"
    story_file = f"story_ep_{ep_num}_{ts_tag}.jpg"
    cover_file = f"cover_ep_{ep_num}_{ts_tag}.jpg"

    raw_url = extract_tool_url(item)
    monetized_url = resolve_monetized_url(raw_url, item.get("topic", ""))
    ig_caption = build_ig_caption(item, raw_url, ep_num)
    first_comment = build_ig_first_comment(item)
    theme = pick_dynamic_theme(slot_name, ep_num)

    has_voice = create_high_retention_loop_reels(item, reels_file, slot_name, theme)
    create_magazine_reels_cover(item, cover_file, theme)
    create_autonomous_story_image(item, story_file, slot_name, theme)

    pending_payload = {
        "slot": slot_name,
        "episode": ep_num,
        "theme_name": theme["name"],
        "has_voice": has_voice,
        "reels_file": reels_file,
        "story_file": story_file,
        "cover_file": cover_file,
        "item": item,
        "tool_url": monetized_url or raw_url,
        "raw_url": raw_url,
        "ig_caption": ig_caption,
        "first_comment": first_comment,
        "remaining_after": remaining
    }
    with open(PENDING_FILE, "w", encoding="utf-8") as f:
        json.dump(pending_payload, f, ensure_ascii=False, indent=2)

    print(f"PREPARE TAMAMLANDI -> Bölüm #{ep_num} | Dosya: {reels_file} | Konu: {item.get('topic')}")


def run_publish(slot_name: str):
    if not os.path.exists(PENDING_FILE):
        raise RuntimeError("HATA: pending_post.json bulunamadi, prepare adimi basarisiz olmus olabilir!")

    with open(PENDING_FILE, "r", encoding="utf-8") as f:
        pending = json.load(f)

    item = pending["item"]
    if "tome" in item.get("topic", "").lower() or "tome.app" in item.get("url", "").lower():
        item = FALLBACK_ITEMS.get(slot_name, FALLBACK_ITEMS["sabah"])

    ep_num = pending.get("episode", get_next_episode_number())
    theme_name = pending.get("theme_name", "Dinamik")
    has_voice = pending.get("has_voice", False)
    reels_file = pending.get("reels_file", REELS_OUTPUT)
    story_file = pending.get("story_file", STORY_OUTPUT)
    cover_file = pending.get("cover_file", COVER_OUTPUT)

    raw_url = pending.get("raw_url", extract_tool_url(item))
    tool_url = pending.get("tool_url", resolve_monetized_url(raw_url, item.get("topic", "")))
    ig_caption = pending.get("ig_caption", build_ig_caption(item, raw_url, ep_num))
    first_comment = pending.get("first_comment", build_ig_first_comment(item))

    topic = item.get("topic", "AI Kısayol")
    print(f"Instagram Resumable Upload başlatılıyor -> {reels_file} & {story_file}")

    ig_reels_id, ig_comment_id = publish_instagram_reels_direct(reels_file, ig_caption, first_comment)
    ig_story_id = publish_instagram_story_direct(story_file)

    tg_text = item.get("tg_text", f"⚡ <b>{html.escape(topic)}</b>\n\n{html.escape(item.get('solution', ''))}")
    tg_ok = send_telegram_message(tg_text, tool_url=tool_url, pin_this=(slot_name == "aksam"))

    poll_q = item.get("poll_q", "")
    poll_opts = item.get("poll_opts", [])
    if poll_q and isinstance(poll_opts, list) and len(poll_opts) >= 2:
        send_telegram_poll(poll_q, poll_opts)

    save_to_history(item, tool_url=raw_url, ep_num=ep_num)
    save_episode_counter(ep_num)
    commit_queue_pop(slot_name, published_topic=topic)

    for tmp_f in [PENDING_FILE, reels_file, story_file, cover_file]:
        if os.path.exists(tmp_f):
            try:
                os.remove(tmp_f)
            except Exception:
                pass

    top_hooks = analyze_ig_insights_for_ai_learning()
    audio_label = "Erkek AI Ses (0ms) + Efekt + Müzik" if has_voice else "Dinamik Müzik + Efekt"
    ig_stats = fetch_ig_account_stats()
    report = (
        f"✅ <b>Yayın Tamamlandı (Bölüm #{ep_num} • {html.escape(slot_name.upper())} • {html.escape(theme_name)})</b>\n"
        f"• <b>Konu:</b> {html.escape(topic)}\n"
        f"• <b>Ses & Görsel:</b> {audio_label} + Canlı Scroll\n"
        f"• <b>IG Reels:</b> {'Yayında (' + ig_reels_id + ')' if ig_reels_id else 'Atlandı/Hata'}\n"
        f"• <b>IG İlk Yorum:</b> {'Atıldı (' + ig_comment_id + ')' if ig_comment_id else 'Atlandı/Hata'}\n"
        f"• <b>IG Story:</b> {'Yayında' if ig_story_id else 'Atlandı/Hata'}\n"
        f"• <b>Telegram:</b> {'Gönderildi' if tg_ok else 'Hata'}"
    )
    if ig_stats:
        report += f"\n• {ig_stats}"
    if top_hooks:
        best = top_hooks[0]
        report += f"\n• 🏆 <b>En İyi Kanca:</b> {html.escape(best['hook_line'][:48])}... ({best['saves']} kaydetme)"
    print(report)
    send_admin_alert(report)

    run_instagram_comment_auto_responder(max_replies=20)

    if slot_name == "aksam":
        run_daily_s4s_hunter(max_found=8)


if __name__ == "__main__":
    if mode == "prepare":
        run_prepare(slot)
    elif mode == "publish":
        run_publish(slot)
    elif mode == "prepare-carousel":
        run_prepare_carousel()
    elif mode == "publish-carousel":
        run_publish_carousel()
    elif mode == "pinned-covers":
        ensure_pinned_showcase_covers()
    elif mode == "s4s":
        run_daily_s4s_hunter(max_found=8)
    elif mode == "reply-comments":
        run_instagram_comment_auto_responder(max_replies=25)
    else:
        run_prepare(slot)
        run_publish(slot)
