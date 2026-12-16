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
        "ig_caption": "Uzun metinleri tek tıkla profesyonel infografiklere dönüştüren ücretsiz araç: Napkin AI ⚡\n\n📌 3 Hazır Kullanım Komutu:\n1) \"Bu 5 adımlı iş sürecini oklarla ilerleyen bir diyagrama çevir.\"\n2) \"Bu ders özetini karşılaştırmalı tablo ve ikonlarla görselleştir.\"\n3) \"Sunumum için bu verileri modern bir zaman çizelgesi haline getir.\"\n\n💾 Kaybetmemek için kaydet, link için yoruma AI yaz!\n⚡ Yarınki yeni bölümü kaçırmamak için @aikisayol.ai profilini takip et.\n#yapayzeka #aiaraçları #tasarım #verimlilik #ücretsizai #aikisayol",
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
        "ig_caption": "Herhangi bir konuyu 5 dakikada öğreten Pareto (80/20) yapay zeka komutu ⚡\n\n📌 Kopyala-Yapıştır Komut:\n\"Bana [KONU] konusunu sıfırdan öğret. Önce konunun %80'ini anlamamı sağlayacak en kritik %20'lik temel prensipleri maddeler halinde özetle. Ardından günlük hayattan somut bir benzetmeyle açıkla ve beni test etmek için 3 uygulamalı soru sor.\"\n\n💾 Kaybetmemek için kaydet!\n⚡ Yarınki yeni bölümü kaçırmamak için @aikisayol.ai profilini takip et.\n#yapayzeka #chatgpt #prompt #öğrenme #verimlilik #aikisayol",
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
        "ig_caption": "PDF dosyalarını ve YouTube videolarını Türkçe podcast yayınına çeviren ücretsiz Google aracı: NotebookLM ⚡\n\n📌 3 Hazır Kullanım Komutu:\n1) \"Yüklediğim tüm kaynaklardaki en kritik 5 maddeyi çıkar.\"\n2) \"Bu belgelerden sınavda çıkabilecek 10 soru ve cevabı hazırla.\"\n3) \"Kaynaklar arasındaki çelişkileri ve ortak noktaları tablolaştır.\"\n\n💾 Kaybetmemek için kaydet, link için yoruma AI yaz!\n⚡ Yarınki yeni bölümü kaçırmamak için @aikisayol.ai profilini takip et.\n#yapayzeka #notebooklm #googleai #aiaraçları #ücretsizai #aikisayol",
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


def get_next_episode_number() -> int:
    history = load_history_list(HISTORY_FILE)
    return max(1, len(history) + 1)


def pick_dynamic_theme(slot_name: str, episode_num: int) -> dict:
    palette = DYNAMIC_COLOR_PALETTES[episode_num % len(DYNAMIC_COLOR_PALETTES)].copy()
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
    past_str = ", ".join(list(dict.fromkeys([p for p in past_topics if p]))[-80:])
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
2. "hook" alanı maksimum 8 kelime olsun; site adını gizlesin ama SOMUT ÇIKTIYI söylesin (Örn: "Yüklediğin PDF dosyasını Türkçe podcaste çeviren ücretsiz site").
3. "voice_scenes" alanı 3 elemanlı bir dizi olsun: Reels erkek dış seslendirmesi için akıcı, doğal, heyecan uyandıran 3 kısa cümle.
4. "ig_caption" alanı Instagram açıklaması içindir: Aracın 1 cümlelik özetini, hemen altında kopyalanabilir 3 hazır kullanım komutunu (1, 2, 3), takip + kaydetme çağrısını ve 6 niş etiketi (#yapayzeka #aiaraçları vb.) içersin.
5. "first_comment" alanı Instagram gönderisine atılacak ilk yorumdur: Merak uyandıran, yoruma "AI" yazmaya ve Telegram kanalına yönlendiren kısa bir cümle olsun.
6. "tg_text" alanı Telegram HTML etiketleri (<b>, <code>, <i>) içersin; aracın ne yaptığını, ücretsiz limitini ve kopyalanabilir 1 örnek komutu versin.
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
      "ig_caption": "Açıklama özeti...\\n\\n📌 3 Hazır Komut:\\n1) ...\\n2) ...\\n3) ...\\n\\n💾 Kaybetmemek için kaydet, link için yoruma AI yaz!\\n⚡ Yarınki yeni bölümü kaçırmamak için @aikisayol.ai profilini takip et.\\n#yapayzeka #aiaraçları #verimlilik #teknoloji #ücretsizai #aikisayol",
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
      "ig_caption": "Açıklama özeti...\\n\\n📌 Kopyala-Yapıştır Komutlar:\\n1) ...\\n2) ...\\n\\n💾 Kaybetmemek için kaydet!\\n⚡ Yarınki yeni bölümü kaçırmamak için @aikisayol.ai profilini takip et.\\n#yapayzeka #chatgpt #prompt #verimlilik #teknoloji #aikisayol",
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
      "ig_caption": "Açıklama özeti...\\n\\n📌 3 Hazır Komut:\\n1) ...\\n2) ...\\n3) ...\\n\\n💾 Kaydetmeyi unutma, link için yoruma AI yaz!\\n⚡ Yarınki yeni bölümü kaçırmamak için @aikisayol.ai profilini takip et.\\n#yapayzeka #aitools #teknoloji #viral #ücretsizai #aikisayol",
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
        gen_config = {"responseMimeType": "application/json", "temperature": 0.7}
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

        added_counts = []
        for s in ["sabah", "ogle", "aksam"]:
            new_items = generated.get(s, [])
            if isinstance(new_items, list) and new_items:
                filtered = [
                    it for it in new_items
                    if it.get("topic", "").lower().strip() not in past_set
                    and "tome" not in it.get("topic", "").lower()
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
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AIKisayolBot/21.0"}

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


def peek_queue(slot_name: str) -> tuple:
    auto_refill_queue_if_low(min_threshold=3)

    if not os.path.exists(QUEUE_FILE):
        send_admin_alert("⚠️ <b>AI Kısayol Bot:</b> kuyruk.json dosyası bulunamadı!")
        raise RuntimeError("HATA: kuyruk.json bulunamadı")

    with open(QUEUE_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    past_set = {p.lower().strip() for p in load_history_list(HISTORY_FILE)}
    items = data.get(slot_name, [])

    cleaned_items = [
        it for it in items
        if it.get("topic", "").lower().strip() not in past_set
        and "tome" not in it.get("topic", "").lower()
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
            if it.get("topic", "").lower().strip() not in past_set
            and "tome" not in it.get("topic", "").lower()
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


def save_to_history(item: dict, tool_url: str = ""):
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

    records.append({
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "topic": topic,
        "hook": item.get("hook", ""),
        "solution": item.get("solution", ""),
        "url": tool_url or extract_tool_url(item)
    })
    records = records[-120:]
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


def build_textured_cyber_canvas(width: int, height: int, theme: dict):
    canvas = Image.new("RGBA", (width, height), (*theme["bg"], 255))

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
    tall_screenshot,
    scroll_progress: float,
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
        url_text = "https://" + clean_display_url + "  (ÜCRETSİZ)"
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
    inner_h = inner_y2 - inner_y1

    if tall_screenshot is not None and step_num in (1, 2):
        ratio = inner_w / float(tall_screenshot.width)
        scaled_h = max(int(tall_screenshot.height * ratio), inner_h + 40)
        scaled_shot = tall_screenshot.resize((inner_w, scaled_h), Image.Resampling.LANCZOS).convert("RGBA")
        max_y = max(0, scaled_h - inner_h)
        y_off = int(max_y * min(1.0, max(0.0, scroll_progress)))
        cropped = scaled_shot.crop((0, y_off, inner_w, y_off + inner_h))
        canvas.paste(cropped, (inner_x1, inner_y1))

        strip_h = 46
        draw.rectangle([inner_x1, inner_y2 - strip_h, inner_x2, inner_y2], fill=(8, 11, 18, 240))
        if step_num == 1:
            draw.text((inner_x1 + 18, inner_y2 - strip_h + 11), "CANLI WEB ARAYÜZÜ  •  ÜCRETSİZ PLAN AKTİF", fill=accent, font=font_url)
        else:
            draw.text((inner_x1 + 18, inner_y2 - strip_h + 11), "SİTE: " + tr_upper(tool_name)[:26] + "  •  3 HAZIR KOMUT AÇIKLAMADA", fill=secondary, font=font_url)
        return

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


def render_high_retention_frame_rgb(
    step_num: int,
    total_steps: int,
    chunks: list,
    active_chunk_idx: int,
    overall_progress: float,
    scroll_progress: float,
    subtext: str,
    tool_name: str,
    tool_url: str,
    tall_screenshot,
    img_path: str,
    theme: dict
):
    width, height = 1080, 1920
    accent = theme["accent"]

    left_x = 64
    right_x = width - 125

    canvas = build_textured_cyber_canvas(width, height, theme)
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

    draw_dynamic_browser_card(
        canvas=canvas,
        draw=draw,
        x1=left_x, y1=card_y1, x2=right_x, y2=card_y2,
        step_num=step_num,
        sub_idx=active_chunk_idx,
        total_subs=len(chunks),
        tool_name=strip_unsupported_chars(tool_name),
        tool_url=tool_url,
        tall_screenshot=tall_screenshot,
        scroll_progress=scroll_progress,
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

    # Kritik Düzeltme: MoviePy stride/chroma bozulmasını önlemek için 3 kanallı tam opak RGB kaydet
    canvas.convert("RGB").save(img_path, "PNG")


def create_magazine_reels_cover(item: dict, output_path: str, theme: dict, badge_override: str = "", hook_override: str = "", topic_override: str = ""):
    width, height = 1080, 1920
    accent = theme["accent"]
    secondary = theme["secondary"]
