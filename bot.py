import os
import re
import sys
import json
import math
import time
import wave
import signal
import random
import struct
import textwrap
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from io import BytesIO
from urllib.parse import quote
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

try:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    if not hasattr(Image, "ANTIALIAS"):
        Image.ANTIALIAS = Image.Resampling.LANCZOS
except ImportError:
    Image = ImageDraw = ImageFont = ImageFilter = None

try:
    from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips
except ImportError:
    ImageClip = AudioFileClip = concatenate_videoclips = None

class HardTimeoutError(Exception):
    pass

def _alarm_handler(signum, frame):
    raise HardTimeoutError("55 saniye üst sınırı doldu")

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

def get_secret(name: str, required: bool = True) -> str:
    val = os.environ.get(name, "").strip()
    if required and not val:
        print("HATA: Eksik GitHub Secret -> " + name)
        sys.exit(1)
    return val

BOT_TOKEN = get_secret("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = get_secret("TELEGRAM_CHANNEL_ID")
ADMIN_CHAT_ID = get_secret("ADMIN_CHAT_ID", required=False)
GEMINI_API_KEY = get_secret("GEMINI_API_KEY", required=False)

IG_USER_ID = get_secret("IG_USER_ID", required=False)
IG_ACCESS_TOKEN = get_secret("IG_ACCESS_TOKEN", required=False)
GITHUB_REPO = os.environ.get("GITHUB_REPO", "enesscall06-cloud/ai-kisayol-bot").strip()

if not CHANNEL_ID.startswith("@") and not CHANNEL_ID.startswith("-100"):
    CHANNEL_ID = "@" + CHANNEL_ID

slot = sys.argv[1] if len(sys.argv) > 1 else "aksam"
mode = sys.argv[2] if len(sys.argv) > 2 else "prepare"

QUEUE_FILE = "kuyruk.json"
HISTORY_FILE = "gecmis.txt"
S4S_HISTORY_FILE = "s4s_gecmis.txt"

IGNORED_HANDLES = {
    "s", "share", "joinchat", "addstickers", "proxy", "socks",
    "setlanguage", "iv", "c", "bg", "login", "telegram", "durov",
    "aikisayol", "botfather", "telemetr", "tgstat", "resolve",
    "instagram", "youtube", "twitter", "openai", "chatgpt", "google",
    "apple", "microsoft", "github", "whatsapp", "tiktok", "linkedin",
    "facebook", "spotify", "netflix", "discord", "steam", "binance",
    "android", "windows", "linux", "python", "javascript", "gmail"
}

VERIFIED_TR_SEEDS = [
    "webtekno", "shiftdeletenet", "donanimhaber", "evrimagaci", "webrazzi",
    "btkakademi", "patikadev", "kodluyoruz", "teknoseyir", "bundlehaber",
    "bpthaber", "pusholder", "darkwebhaber", "aykiricomtr", "solcugazete",
    " Haber", "sondakika", "ekonomim", "bloomberght", "indirimkaplani",
    "firsatlar", "amazonindirimleri", "sicakfirsatlar", "firsatbufirsat",
    "turkiyeyapayzeka", "yapayzeka", "yapayzekaturkiye", "yazilim",
    "siberguvenlik", "linuxturkiye", "pythonturkiye", "ingilizce",
    "yds", "ydskelime", "kitap", "pdfarsiv", "kripto", "borsa",
    "girisimcilik", "eticaret", "dijitalpazarlama", "oyun", "sinema",
    "bilim", "tarih", "psikoloji", "kisiselgelisim", "finans",
    "teknolojihaberleri", "mobiluygulama", "ucretsizkurs", "udemy",
    "canva", "tasarim", "yazilimcilar", "developertr", "veri_bilimi"
]

TR_KEYWORDS = (
    "haber", "teknoloji", "yazılım", "yapay", "zeka", "indirim", "fırsat",
    "eğitim", "kitap", "kanal", "ücretsiz", "türkiye", "bilgi", "bilim",
    "oyun", "film", "dizi", "ekonomi", "borsa", "kripto", "spor", "gündem",
    "reklam", "iletişim", "yönetici", "admin", "abone", "paylaşım", "sohbet",
    "kampanya", "kupon", "ders", "sınav", "İngilizce", "girişim", "ticaret"
)

AUTO_MUSIC_URLS = [
    "https://upload.wikimedia.org/wikipedia/commons/4/4e/Broke_For_Free_-_Night_Owl.mp3",
    "https://upload.wikimedia.org/wikipedia/commons/c/c8/Kevin_MacLeod_-_Cipher.mp3",
    "https://upload.wikimedia.org/wikipedia/commons/5/53/Kevin_MacLeod_-_Electrodoodle.mp3",
    "https://upload.wikimedia.org/wikipedia/commons/9/96/Kevin_MacLeod_-_Ouroboros.mp3"
]

SLOT_THEMES = {
    "sabah": {
        "bg": (7, 9, 13),
        "surface": (16, 20, 29),
        "accent": (255, 204, 0),
        "accent_text": (10, 11, 15),
        "secondary": (0, 230, 118),
        "glow": (255, 204, 0, 85),
        "tag": "KİMSENİN PAYLAŞMADIĞI SİTE"
    },
    "ogle": {
        "bg": (6, 10, 18),
        "surface": (14, 21, 36),
        "accent": (0, 229, 255),
        "accent_text": (6, 12, 20),
        "secondary": (255, 204, 0),
        "glow": (0, 229, 255, 85),
        "tag": "KOPYALA & ANINDA ÇALIŞTIR"
    },
    "aksam": {
        "bg": (10, 6, 12),
        "surface": (21, 14, 26),
        "accent": (255, 56, 76),
        "accent_text": (255, 255, 255),
        "secondary": (0, 230, 118),
        "glow": (255, 56, 76, 90),
        "tag": "BU SİTEYİ MUTLAKA KAYDET"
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

def send_admin_alert(message: str, reply_markup: dict = None):
    if not ADMIN_CHAT_ID:
        return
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
        res = FAST_HTTP.post(url, json=payload, timeout=(4, 10))
        if not res.ok:
            print("Yönetici bildirimi hatası:", res.status_code, res.text)
    except Exception as e:
        print("Yönetici bildirimi gönderilemedi:", e)

def load_history_list(filepath: str = HISTORY_FILE) -> list:
    if not os.path.exists(filepath):
        return []
    with open(filepath, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]

def append_s4s_history(handles: list):
    if not handles:
        return
    existing = load_history_list(S4S_HISTORY_FILE)
    merged = list(dict.fromkeys(existing + [h.lower() for h in handles]))[-2500:]
    with open(S4S_HISTORY_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(merged) + "\n")

def is_likely_turkish(text: str) -> bool:
    if not text:
        return False
    if any(ch in text for ch in "çğıİöşüÇĞÖŞÜ"):
        return True
    low = text.lower()
    return any(kw in low for kw in TR_KEYWORDS)

def extract_tg_handles_from_text(text: str, self_handle: str) -> list:
    if not text:
        return []
    found = re.findall(r"(?:https?://t\.me/(?:s/)?|tg://resolve\?domain=|@)([a-zA-Z0-9_]{5,32})", text)
    out = []
    self_low = self_handle.lstrip("@").lower()
    for h in found:
        hl = h.lower()
        if hl != self_low and hl not in IGNORED_HANDLES and not hl.endswith("bot"):
            out.append(h)
    return list(dict.fromkeys(out))

def fetch_reddit_telegram_channels(seen_channels: set) -> list:
    """Reddit kamusal JSON aramasından Türk kullanıcıların paylaştığı gerçek t.me/ linklerini toplar."""
    headers = {"User-Agent": "AIKisayolS4SBot/7.1 (by /u/aikisayol)"}
    queries = [
        "t.me telegram kanali",
        "t.me yapay zeka OR yazilim OR teknoloji",
        "t.me indirim OR firsat OR egitim"
    ]
    random.shuffle(queries)
    found = []

    for q in queries[:2]:
        try:
            r = requests.get(
                "https://www.reddit.com/search.json",
                params={"q": q, "limit": 50, "sort": "new"},
                headers=headers,
                timeout=(3, 5)
            )
            if r.ok:
                raw_str = json.dumps(r.json(), ensure_ascii=False)
                for h in re.findall(r"t\.me/(?:s/)?([a-zA-Z0-9_]{5,32})", raw_str):
                    hl = h.lower()
                    if hl not in seen_channels and hl not in IGNORED_HANDLES and not hl.endswith("bot"):
                        found.append(h)
        except Exception:
            pass

    return list(dict.fromkeys(found))

def fetch_ai_s4s_candidates_fast(seen_channels: set) -> tuple:
    if not GEMINI_API_KEY:
        return [], "Anahtar Yok"

    seen_sample = ", ".join(list(seen_channels)[-60:])
    prompt = f"""
Türkiye'de yayın yapan, Türkçe içerikli ve gerçekte var olduğundan emin olduğun aktif Telegram kanallarının kullanıcı adlarını (handle) listele.
Kategoriler: Teknoloji Haberleri, Yapay Zeka, Yazılım, Siber Güvenlik, İndirim/Fırsat, Ücretsiz Eğitim/PDF, İngilizce, Ekonomi/Finans, Girişimcilik, E-Ticaret.
DAHA ÖNCE BAKILANLARI YAZMA: {seen_sample}
Sadece gerçek Türkçe Telegram kanallarının '@' olmadan kullanıcı adlarını içeren 30 elemanlı JSON dizisi döndür: ["kanal1", "kanal2"]
"""
    last_err = "Bilinmiyor"
    for model_name in ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-3-flash-preview"]:
        api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
        gen_config = {"responseMimeType": "application/json", "temperature": 0.85}
        if "2.5" in model_name or "3" in model_name:
            gen_config["thinkingConfig"] = {"thinkingBudget": 0}

        try:
            res = FAST_HTTP.post(
                api_url,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": gen_config
                },
                timeout=(5, 16)
            )
            if not res.ok:
                last_err = f"{model_name} HTTP {res.status_code}"
                continue
            raw_text = res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            raw_text = re.sub(r"^```json\s*|\s*```$", "", raw_text, flags=re.MULTILINE).strip()
            arr = json.loads(raw_text)
            if isinstance(arr, list):
                cleaned = []
                for x in arr:
                    c = re.sub(r"[^a-zA-Z0-9_]", "", str(x).lstrip("@"))
                    if len(c) >= 5 and c.lower() not in seen_channels and c.lower() not in IGNORED_HANDLES and not c.lower().endswith("bot"):
                        cleaned.append(c)
                return cleaned, f"{model_name} ({len(cleaned)})"
        except Exception as e:
            last_err = f"{model_name} {type(e).__name__}"
            continue

    return [], last_err

def resolve_channel_contact(description: str, pinned_text: str, web_raw_html: str, linked_chat_id, channel_handle: str) -> tuple:
    ch_low = channel_handle.lstrip("@").lower()
    blocked = IGNORED_HANDLES | {ch_low}
    plain_web = re.sub(r"<[^>]+>", " ", web_raw_html or "")
    meta_text = (description or "") + "\n" + (pinned_text or "")
    combined_text = meta_text + "\n" + plain_web

    priority_pat = r"(?:iletişim|iletisim|reklam|admin|yönetici|yonetici|işbirliği|isbirligi|dm|ulaşım|ulasim|kurucu|owner|sponsor|s4s|tanıtım|tanitim|contact)[^@a-zA-Z0-9_]{0,40}(?:@|https?://t\.me/|t\.me/)([a-zA-Z0-9_]{5,32})"
    for cand in re.findall(priority_pat, combined_text, flags=re.IGNORECASE):
        cl = cand.lower()
        if cl not in blocked:
            return ("@" + cand, "bot" if cl.endswith("bot") else "admin")

    meta_candidates = re.findall(r"(?:@|https?://t\.me/|t\.me/)([a-zA-Z0-9_]{5,32})", meta_text, flags=re.IGNORECASE)
    for cand in meta_candidates:
        cl = cand.lower()
        if cl not in blocked and not cl.endswith("bot"):
            return ("@" + cand, "admin")

    for cand in meta_candidates:
        cl = cand.lower()
        if cl not in blocked and cl.endswith("bot"):
            return ("@" + cand, "bot")

    if linked_chat_id:
        try:
            lr = FAST_HTTP.get(
                f"https://api.telegram.org/bot{BOT_TOKEN}/getChat",
                params={"chat_id": linked_chat_id},
                timeout=(3, 4)
            )
            if lr.ok:
                l_user = lr.json().get("result", {}).get("username", "")
                if l_user:
                    return ("@" + l_user, "grup")
        except Exception:
            pass

    return ("", "")

def inspect_candidate_via_bot_api(handle: str) -> dict:
    """
    Telegram Bot API (getChat + getChatMemberCount) ile kanalı kesin olarak doğrular,
    ardından t.me/s/ sayfasından son gönderi tarihini ve partner linklerini çeker.
    """
    clean_h = handle.strip().lstrip("@")
    out = {
        "handle": clean_h,
        "valid_channel": False,
        "members": 0,
        "title": clean_h,
        "is_turkish": False,
        "days_ago": None,
        "contact": "",
        "contact_type": "",
        "discovered_peers": []
    }

    try:
        chat_res = FAST_HTTP.get(
            f"https://api.telegram.org/bot{BOT_TOKEN}/getChat",
            params={"chat_id": f"@{clean_h}"},
            timeout=(3, 4)
        )
        if not chat_res.ok:
            return out

        chat_info = chat_res.json().get("result", {})
        if chat_info.get("type") != "channel":
            return out

        out["valid_channel"] = True
        title = strip_unsupported_chars(chat_info.get("title", clean_h)) or clean_h
        out["title"] = title
        desc = chat_info.get("description", "") or ""
        pinned = chat_info.get("pinned_message", {}) or {}
        pinned_text = (pinned.get("text", "") or "") + "\n" + (pinned.get("caption", "") or "")
        linked_id = chat_info.get("linked_chat_id")

        cnt_res = FAST_HTTP.get(
            f"https://api.telegram.org/bot{BOT_TOKEN}/getChatMemberCount",
            params={"chat_id": f"@{clean_h}"},
            timeout=(3, 4)
        )
        members = cnt_res.json().get("result", 0) if cnt_res.ok else 0
        out["members"] = members

        # Best-effort t.me/s/ kontrolü (engellense veya kapalı olsa bile Bot API verisi yeterli)
        raw_html = ""
        try:
            wr = requests.get(
                f"https://t.me/s/{clean_h}",
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/127.0.0.0"},
                timeout=(2, 3)
            )
            if wr.ok:
                raw_html = wr.text
                timestamps = re.findall(r'<time[^>]+datetime="([^"]+)"', raw_html)
                latest_dt = None
                for ts in timestamps:
                    try:
                        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                        if latest_dt is None or dt > latest_dt:
                            latest_dt = dt
                    except Exception:
                        continue
                if latest_dt is not None:
                    out["days_ago"] = max(0, (datetime.now(timezone.utc) - latest_dt).days)
        except Exception:
            pass

        combined_meta = title + "\n" + desc + "\n" + pinned_text
        plain_web = re.sub(r"<[^>]+>", " ", raw_html[-12000:]) if raw_html else ""
        out["is_turkish"] = is_likely_turkish(combined_meta + "\n" + plain_web)

        # Kartopu için biyografi, sabitlenen mesaj ve web önizlemesindeki diğer kanalları çıkar
        peers = extract_tg_handles_from_text(desc + "\n" + pinned_text + "\n" + raw_html, clean_h)
        out["discovered_peers"] = peers[:25]

        contact_handle, contact_type = resolve_channel_contact(desc, pinned_text, raw_html, linked_id, clean_h)
        out["contact"] = contact_handle if contact_handle else ("@" + clean_h)
        out["contact_type"] = contact_type if contact_type else "kanal"

    except Exception:
        pass

    return out

def run_daily_s4s_hunter(target_count: int = 3):
    if not ADMIN_CHAT_ID:
        print("UYARI: ADMIN_CHAT_ID secret değeri boş! DM atılamıyor.")
        return

    start_ts = time.time()
    print("[0.0s] S4S Hedef Avcısı V7.1 (Bot API + Çok Kaynaklı Kartopu) başlatıldı...")

    if hasattr(signal, "SIGALRM"):
        signal.signal(signal.SIGALRM, _alarm_handler)
        signal.alarm(55)

    seen_channels = set(c.lower() for c in load_history_list(S4S_HISTORY_FILE))
    own_handle = CHANNEL_ID.lstrip("@").lower()
    seen_channels.update(IGNORED_HANDLES | {own_handle})

    pitch_text = (
        "Selam dostum, @aikisayol kanalının yöneticisiyim. Kitlelerimiz birebir örtüşüyor. "
        "Karşılıklı olarak 24 saatlik kanal tanıtımı (S4S) yapalım mı? İkimiz de sıfır maliyetle organik abone kazanmış oluruz."
    )
    encoded_pitch = quote(pitch_text)

    tier1_direct = []   # Türkçe kanal + doğrudan @admin / @bot
    tier2_group = []    # Türkçe kanal + bağlı sohbet grubu
    tier3_channel = []  # Doğrulanmış Türkçe kanal
    newly_checked = []
    stats = {"checked": 0, "valid_ch": 0, "tr_ch": 0}

    try:
        seed_clean = [re.sub(r"[^a-zA-Z0-9_]", "", s) for s in VERIFIED_TR_SEEDS]
        seed_pool = [s for s in seed_clean if len(s) >= 4 and s.lower() not in seen_channels]
        random.shuffle(seed_pool)

        reddit_pool = fetch_reddit_telegram_channels(seen_channels)
        ai_pool, ai_status = fetch_ai_s4s_candidates_fast(seen_channels)

        candidate_queue = list(dict.fromkeys(reddit_pool + seed_pool + ai_pool))
        print(f"[{round(time.time() - start_ts, 1)}s] Tohum: {len(seed_pool)} | Reddit: {len(reddit_pool)} | AI: {ai_status} | Toplam: {len(candidate_queue)}")

        for wave in (1, 2):
            if len(tier1_direct) >= target_count or (time.time() - start_ts) > 42:
                break

            batch = []
            while candidate_queue and len(batch) < 35:
                cand = candidate_queue.pop(0)
                cl = cand.lower()
                if cl not in seen_channels and cl not in IGNORED_HANDLES and not cl.endswith("bot"):
                    seen_channels.add(cl)
                    newly_checked.append(cl)
                    batch.append(cand)

            if not batch:
                break

            with ThreadPoolExecutor(max_workers=5) as executor:
                futures = {executor.submit(inspect_candidate_via_bot_api, h): h for h in batch}
                for fut in as_completed(futures):
                    if (time.time() - start_ts) > 45:
                        break
                    try:
                        res = fut.result()
                        stats["checked"] += 1

                        if not res["valid_channel"]:
                            continue
                        stats["valid_ch"] += 1

                        # Geçerli kanalın biyografi/sabit mesajından çıkan partner kanalları 2. tura ekle
                        for peer in res["discovered_peers"]:
                            if peer.lower() not in seen_channels:
                                candidate_queue.insert(0, peer)

                        if not (20 <= res["members"] <= 500000):
                            continue

                        if res["days_ago"] is not None and res["days_ago"] > 240:
                            continue

                        if not res["is_turkish"]:
                            continue
                        stats["tr_ch"] += 1

                        entry = {
                            "handle": "@" + res["handle"],
                            "title": res["title"],
                            "members": res["members"],
                            "contact": res["contact"],
                            "contact_type": res["contact_type"],
                            "days_ago": res["days_ago"]
                        }

                        if res["contact_type"] in ("admin", "bot"):
                            tier1_direct.append(entry)
                            print(f"[{round(time.time() - start_ts, 1)}s] T1 HEDEF: @{res['handle']} ({res['members']}) -> {res['contact']}")
                        elif res["contact_type"] == "grup":
                            tier2_group.append(entry)
                            print(f"[{round(time.time() - start_ts, 1)}s] T2 HEDEF: @{res['handle']} ({res['members']}) -> {res['contact']}")
                        else:
                            tier3_channel.append(entry)
                            print(f"[{round(time.time() - start_ts, 1)}s] T3 HEDEF: @{res['handle']} ({res['members']})")

                    except HardTimeoutError:
                        raise
                    except Exception:
                        continue

    except HardTimeoutError:
        print("55 saniye alarmı tetiklendi, tarama güvenli şekilde sonlandırıldı.")
    finally:
        if hasattr(signal, "SIGALRM"):
            signal.alarm(0)
        append_s4s_history(newly_checked)

    discovered = (tier1_direct + tier2_group + tier3_channel)[:target_count]
    elapsed_sec = round(time.time() - start_ts, 1)

    if not discovered:
        send_admin_alert(
            f"ℹ️ <b>S4S Avcısı Raporu ({elapsed_sec} sn):</b> Yeni uygun kanal bulunamadı.\n"
            f"📊 <i>Tarama: {stats['checked']} aday • {stats['valid_ch']} gerçek kanal • {stats['tr_ch']} Türkçe kanal</i>\n"
            f"🔍 <i>Kaynaklar: Tohum {len(seed_pool)} • Reddit {len(reddit_pool)} • AI: {ai_status}</i>"
        )
        return

    lines = [
        f"🤝 <b>GÜNLÜK S4S HEDEFLERİ HAZIR ({elapsed_sec} sn)</b>",
        "<i>Doğrulanmış aktif Türk kanalları aşağıda. Butona bastığında mesaj penceresi hazır metinle açılır:</i>\n"
    ]
    buttons = []

    for idx, ch in enumerate(discovered, 1):
        if ch["days_ago"] is None:
            activity_str = "🟢 Doğrulanmış Aktif Kanal"
        elif ch["days_ago"] == 0:
            activity_str = "🟢 Bugün aktif"
        else:
            activity_str = f"🟢 {ch['days_ago']} gün önce aktif"

        type_badge = {
            "admin": "👤 Admin",
            "bot": "🤖 İletişim Botu",
            "grup": "💬 Sohbet Grubu",
            "kanal": "📢 Kanal Profili"
        }.get(ch["contact_type"], "👤 İletişim")

        lines.append(
            f"{idx}️⃣ <b>{ch['title']}</b> ({ch['handle']})\n"
            f"   👥 <b>{ch['members']} Abone</b> | {activity_str} | {type_badge}: <b>{ch['contact']}</b>"
        )
        c_clean = ch["contact"].lstrip("@")
        if ch["contact_type"] == "admin":
            target_link = f"https://t.me/{c_clean}?text={encoded_pitch}"
            btn_label = f"💬 {idx}. {ch['contact']} DM Aç ({ch['members']} Abone)"
        elif ch["contact_type"] == "bot":
            target_link = f"https://t.me/{c_clean}?start=s4s"
            btn_label = f"🤖 {idx}. {ch['contact']} Botuna Yaz ({ch['members']} Abone)"
        elif ch["contact_type"] == "grup":
            target_link = f"https://t.me/{c_clean}"
            btn_label = f"👥 {idx}. {ch['contact']} Grubuna Gir ({ch['members']} Abone)"
        else:
            target_link = f"https://t.me/{c_clean}"
            btn_label = f"📢 {idx}. {ch['handle']} Kanalını Aç ({ch['members']} Abone)"

        buttons.append([{"text": btn_label, "url": target_link}])

    lines.append(f"\n📋 <b>Tek Tıkla Kopyala-Yapıştır Mesajı:</b>\n<code>{pitch_text}</code>")

    send_admin_alert("\n".join(lines), reply_markup={"inline_keyboard": buttons})
    print(f"[{elapsed_sec}s] S4S Avcısı tamamlandı: {len(discovered)} hedef gönderildi.")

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

    print("Kuyruk seviyesi kritik eşiğin altında! Sonsuz Kuyruk Motoru çalıştırılıyor...")
    past_topics = load_history_list(HISTORY_FILE)
    for s in ["sabah", "ogle", "aksam"]:
        for it in data.get(s, []):
            past_topics.append(it.get("topic", ""))
    past_str = ", ".join(list(dict.fromkeys([p for p in past_topics if p]))[-80:])

    prompt = f"""
Sen Türkiye'nin en popüler 'Yapay Zeka Araçları ve Pratik Otomasyon İpuçları' kanalı olan 'AI Kısayol'un baş içerik stratejistisin.
Kuyruktaki içerikler azaldığı için yeni, gerçek, güncel ve ücretsiz planı olan yapay zeka araçları ile yüksek dönüşümlü prompt şablonları üreteceksin.

DAHA ÖNCE PAYLAŞILANLAR (BUNLARI KESİNLİKLE TEKRAR ETME):
{past_str}

GÖREV:
Aşağıdaki JSON şemasına birebir uyan, Türkçe yazılmış, merak uyandıran kancalara (hook) sahip yeni içerikler üret:
- "sabah": 5 adet ücretsiz verimlilik/tasarım/araştırma AI aracı (gerçek çalışan web sitesi URL'si ile).
- "ogle": 5 adet iş, satış, otomasyon veya öğrenme hızlandıran kopyala-yapıştır prompt şablonu (url alanı boş "" olabilir, ayrıca "poll_q" ve "poll_opts" anket alanlarını doldur).
- "aksam": 5 adet viral video, ses, 3D, kodlama veya görsel üreten ücretsiz AI aracı (gerçek çalışan web sitesi URL'si ile).

KURALLAR:
1. Sadece gerçekte var olan ve ücretsiz deneme/kullanım sunan güncel AI sitelerini yaz (uydurma URL kesinlikle yazma).
2. "hook" alanı maksimum 10 kelime olsun ve site adını gizleyerek merak uyandırsın.
3. "tg_text" alanı Telegram HTML etiketleri (<b>, <code>, <i>) içersin ve sonunda link bulunsun.
4. Yanıt olarak SADECE geçerli bir JSON nesnesi döndür.

JSON FORMATI:
{{
  "sabah": [
    {{
      "topic": "Araç Adı",
      "url": "https://gerceksite.com",
      "hook": "Merak uyandıran kısa kanca cümlesi",
      "solution": "Aracın ne işe yaradığını anlatan 1 net cümle.",
      "reels_cap": "Instagram açıklaması için 1 cümlelik özet.",
      "tg_text": "☀️ <b>GÜNÜN ÜCRETSİZ AI ARACI: Araç Adı</b>\\n\\nAçıklama...\\n\\n🔗 <b>Hemen Ücretsiz Dene:</b> https://gerceksite.com"
    }}
  ],
  "ogle": [
    {{
      "topic": "Prompt Başlığı",
      "url": "",
      "hook": "Merak uyandıran kısa kanca cümlesi",
      "solution": "Promptun ne kazandırdığını anlatan 1 net cümle.",
      "reels_cap": "Instagram açıklaması için 1 cümlelik özet.",
      "poll_q": "Kısa etkileşim anketi sorusu?",
      "poll_opts": ["Seçenek 1", "Seçenek 2", "Seçenek 3", "Seçenek 4"],
      "tg_text": "🧠 <b>ÖĞLE KISAYOLU: Prompt Başlığı</b>\\n\\n📋 <b>Kopyala & Yapıştır Prompt:</b>\\n<code>Prompt metni...</code>"
    }}
  ],
  "aksam": [
    {{
      "topic": "Viral Araç Adı",
      "url": "https://gerceksite.com",
      "hook": "Merak uyandıran kısa kanca cümlesi",
      "solution": "Aracın ne işe yaradığını anlatan 1 net cümle.",
      "reels_cap": "Instagram açıklaması için 1 cümlelik özet.",
      "tg_text": "🔥 <b>AKŞAM VİRALİ: Viral Araç Adı</b>\\n\\nAçıklama...\\n\\n🔗 <b>Hemen Ücretsiz Dene:</b> https://gerceksite.com"
    }}
  ]
}}
"""
    model_candidates = [
        "gemini-2.5-flash",
        "gemini-2.0-flash",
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
        print("UYARI: Sonsuz kuyruk doldurma sırasında hata oluştu:", last_error)
        send_admin_alert("⚠️ <b>Sonsuz Kuyruk Uyarısı:</b> Otomatik içerik üretimi sırasında hata oluştu -> " + last_error)
        return

    try:
        raw_text = re.sub(r"^```json\s*|\s*```$", "", raw_text, flags=re.MULTILINE).strip()
        generated = json.loads(raw_text)

        added_counts = []
        for s in ["sabah", "ogle", "aksam"]:
            new_items = generated.get(s, [])
            if isinstance(new_items, list) and new_items:
                data.setdefault(s, []).extend(new_items)
                added_counts.append(f"{s.upper()}: +{len(new_items)}")

        with open(QUEUE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        msg = f"♾️ <b>Sonsuz Kuyruk Motoru Devrede ({success_model})!</b> Yeni içerikler eklendi ({', '.join(added_counts)})."
        print(msg)
        send_admin_alert(msg)
    except Exception as e:
        print("UYARI: JSON ayrıştırma hatası:", e)
        send_admin_alert("⚠️ <b>Sonsuz Kuyruk Uyarısı:</b> JSON işleme hatası -> " + str(e)[:120])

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

def fetch_real_website_screenshot(target_url: str, box_w: int, box_h: int):
    if not target_url or Image is None:
        return None
    shot_url = f"https://s0.wp.com/mshots/v1/{quote(target_url, safe='')}?w=1280&h=800"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AIKisayolBot/7.1"}

    for attempt in range(2):
        try:
            r = HTTP.get(shot_url, headers=headers, timeout=18)
            if r.ok and len(r.content) > 22000:
                img = Image.open(BytesIO(r.content)).convert("RGB")
                img = img.resize((box_w, box_h), Image.Resampling.LANCZOS)
                return img
            time.sleep(3)
        except Exception as e:
            print("Canlı site ekran görüntüsü alınamadı:", e)
            break
    return None

def peek_queue(slot_name: str) -> tuple:
    auto_refill_queue_if_low(min_threshold=3)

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

    items.pop(0)
    data[slot_name] = items

    with open(QUEUE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    auto_refill_queue_if_low(min_threshold=3)

def save_to_history(topic_summary: str):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(topic_summary.strip() + "\n")

def split_dynamic_chunks(text: str, words_per_chunk: int = 3) -> list:
    words = text.strip().split()
    if len(words) <= words_per_chunk:
        return [text.strip()]
    chunks = [" ".join(words[i:i + words_per_chunk]) for i in range(0, len(words), words_per_chunk)]
    if len(chunks) > 1 and len(chunks[-1].split()) == 1:
        chunks[-2] = chunks[-2] + " " + chunks[-1]
        chunks.pop()
    return chunks[:4]

def draw_dynamic_browser_card(
    canvas,
    draw,
    x1: int, y1: int, x2: int, y2: int,
    step_num: int,
    sub_idx: int,
    total_subs: int,
    tool_name: str,
    tool_url: str,
    site_screenshot,
    theme: dict
):
    accent = theme["accent"]
    secondary = theme["secondary"]

    draw.rounded_rectangle([x1, y1, x2, y2], radius=24, fill=(12, 15, 22), outline=(255, 255, 255, 65), width=2)
    draw.rounded_rectangle([x1, y1, x2, y1 + 48], radius=24, fill=(24, 29, 40))
    draw.rectangle([x1, y1 + 24, x2, y1 + 48], fill=(24, 29, 40))

    for idx, col in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        cx = x1 + 26 + idx * 22
        draw.ellipse([cx - 6, y1 + 18, cx + 6, y1 + 30], fill=col)

    font_url = load_font(20, bold=True)
    font_ui_bold = load_font(24, bold=True)
    font_ui_sm = load_font(20, bold=False)

    clean_display_url = tool_url.replace("https://", "").replace("http://", "").rstrip("/") if tool_url else (tool_name.lower().replace(" ", "") + ".ai")
    if step_num == 1:
        url_text = "https://[SİTE ADI SONRAKİ SANİYEDE]"
        url_col = accent
    else:
        url_text = "https://" + clean_display_url + "  (ÜCRETSİZ)"
        url_col = secondary

    draw.rounded_rectangle([x1 + 110, y1 + 10, x2 - 24, y1 + 38], radius=10, fill=(10, 13, 19))
    draw.text((x1 + 126, y1 + 13), url_text[:46], fill=url_col, font=font_url)

    body_y = y1 + 60
    prog_ratio = min(1.0, (sub_idx + 1) / max(1, total_subs))
    bar_w = int((x2 - x1 - 44) * prog_ratio)
    draw.rounded_rectangle([x1 + 22, body_y, x2 - 22, body_y + 10], radius=5, fill=(28, 34, 48))
    draw.rounded_rectangle([x1 + 22, body_y, x1 + 22 + bar_w, body_y + 10], radius=5, fill=accent)

    content_y = body_y + 20
    inner_x1, inner_y1, inner_x2, inner_y2 = x1 + 18, content_y, x2 - 18, y2 - 16
    inner_w = inner_x2 - inner_x1
    inner_h = inner_y2 - inner_y1

    if site_screenshot is not None and step_num in (1, 2):
        shot_resized = site_screenshot.resize((inner_w, inner_h), Image.Resampling.LANCZOS)
        if step_num == 1:
            blurred = shot_resized.filter(ImageFilter.GaussianBlur(14))
            canvas.paste(blurred, (inner_x1, inner_y1))
            overlay = Image.new("RGBA", (inner_w, inner_h), (8, 10, 16, 135))
            canvas.alpha_composite(overlay, (inner_x1, inner_y1))
            badge_w, badge_h = 460, 64
            bx = inner_x1 + (inner_w - badge_w) // 2
            by = inner_y1 + (inner_h - badge_h) // 2
            draw.rounded_rectangle([bx, by, bx + badge_w, by + badge_h], radius=16, fill=accent)
            draw.text((bx + 36, by + 18), "CANLI SİTE AÇILIYOR... >>>", fill=theme["accent_text"], font=font_ui_bold)
        else:
            canvas.paste(shot_resized, (inner_x1, inner_y1))
            strip_h = 46
            strip = Image.new("RGBA", (inner_w, strip_h), (8, 11, 18, 220))
            canvas.alpha_composite(strip, (inner_x1, inner_y2 - strip_h))
            draw.text((inner_x1 + 18, inner_y2 - strip_h + 11), "CANLI ARAYÜZ: " + tr_upper(tool_name) + " (ÜCRETSİZ ERİŞİM)", fill=secondary, font=font_url)
        return

    if step_num == 1:
        mid = (x1 + x2) // 2
        draw.rounded_rectangle([x1 + 22, content_y, mid - 10, y2 - 20], radius=16, fill=(30, 20, 24), outline=(255, 56, 76, 110), width=2)
        draw.text((x1 + 38, content_y + 14), "MANUEL YÖNTEM", fill=(255, 95, 110), font=font_url)
        draw.text((x1 + 38, content_y + 52), "X  2+ Saat Zaman Kaybı", fill=(195, 200, 210), font=font_ui_sm)
        draw.text((x1 + 38, content_y + 88), "X  Pahalı Abonelikler", fill=(195, 200, 210), font=font_ui_sm)

        draw.rounded_rectangle([mid + 10, content_y, x2 - 22, y2 - 20], radius=16, fill=(16, 34, 28), outline=secondary, width=2)
        draw.text((mid + 26, content_y + 14), "BU AI KISAYOLU", fill=secondary, font=font_url)
        draw.text((mid + 26, content_y + 52), "✓  Sadece 15 Saniye", fill=(255, 255, 255), font=font_ui_sm)
        draw.text((mid + 26, content_y + 88), "✓  %100 Ücretsiz Plan", fill=(255, 255, 255), font=font_ui_sm)

    elif step_num == 2:
        draw.text((x1 + 26, content_y + 6), "AKTİF ARAÇ: " + tr_upper(tool_name), fill=(255, 255, 255), font=font_ui_bold)
        draw.text((x1 + 26, content_y + 48), "• Kurulum veya kredi kartı gerekmez", fill=(195, 205, 222), font=font_ui_sm)
        draw.text((x1 + 26, content_y + 84), "• Tarayıcıdan tek tıkla anında çalışır", fill=(195, 205, 222), font=font_ui_sm)

    else:
        draw.rounded_rectangle([x1 + 22, content_y, x2 - 22, y2 - 20], radius=16, fill=(20, 26, 40), outline=accent, width=2)
        draw.text((x1 + 38, content_y + 14), "YORUMA 'LİNK' YAZ  >>>  DM'DEN AL!", fill=accent, font=font_ui_bold)
        draw.text((x1 + 38, content_y + 56), "Veya profildeki Telegram kanalından (t.me/aikisayol)", fill=(230, 236, 248), font=font_ui_sm)
        draw.text((x1 + 38, content_y + 90), "doğrudan tıklanabilir linke anında ulaş!", fill=secondary, font=font_url)

def render_high_retention_frame(
    step_num: int,
    total_steps: int,
    chunks: list,
    active_chunk_idx: int,
    subtext: str,
    tool_name: str,
    tool_url: str,
    site_screenshot,
    img_path: str,
    theme: dict
):
    width, height = 1080, 1920
    accent = theme["accent"]

    canvas = Image.new("RGBA", (width, height), (*theme["bg"], 255))
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([100, 140, width - 100, 940], fill=theme["glow"])
    glow = glow.filter(ImageFilter.GaussianBlur(150))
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
    draw.rounded_rectangle([70, 192, 70 + tw, 248], radius=12, fill=accent)
    draw.text((94, 206), tag_text, fill=theme["accent_text"], font=font_tag)
    draw.text((width - 275, 206), "@aikisayol.ai", fill=(175, 185, 205), font=font_tag)

    font_active = load_font(66, bold=True)
    font_inactive = load_font(54, bold=True)
    cur_y = 280

    for c_idx, ch_text in enumerate(chunks):
        is_active = (c_idx == active_chunk_idx)
        clean_ch = tr_upper(strip_unsupported_chars(ch_text))
        wrapped = textwrap.fill(clean_ch, width=18)
        fnt = font_active if is_active else font_inactive

        bbox = draw.multiline_textbbox((0, 0), wrapped, font=fnt, spacing=14)
        th = bbox[3] - bbox[1]
        pad_v = 16 if is_active else 6
        bh = th + pad_v * 2

        if is_active:
            draw.rounded_rectangle([70, cur_y, width - 70, cur_y + bh], radius=20, fill=accent)
            draw.multiline_text((98, cur_y + pad_v - 4), wrapped, fill=theme["accent_text"], font=fnt, spacing=14)
        else:
            draw.multiline_text((94, cur_y + pad_v), wrapped, fill=(140, 150, 172), font=fnt, spacing=12)

        cur_y += bh + 10

    clean_sub = strip_unsupported_chars(subtext)
    font_sub = load_font(33, bold=False)
    wrapped_sub = textwrap.fill(clean_sub, width=36)
    draw.multiline_text((74, max(cur_y + 14, 735)), wrapped_sub, fill=(205, 215, 232), font=font_sub, spacing=12)

    draw_dynamic_browser_card(
        canvas=canvas,
        draw=draw,
        x1=70, y1=915, x2=width - 70, y2=1275,
        step_num=step_num,
        sub_idx=active_chunk_idx,
        total_subs=len(chunks),
        tool_name=strip_unsupported_chars(tool_name),
        tool_url=tool_url,
        site_screenshot=site_screenshot,
        theme=theme
    )

    draw.rounded_rectangle([70, 1315, width - 70, 1445], radius=22, fill=theme["surface"], outline=accent, width=2)
    font_cta_big = load_font(29, bold=True)
    font_cta_sm = load_font(23, bold=False)

    if step_num < 3:
        draw.text((100, 1340), "SİTENİN ADINI SONRAKİ SANİYEDE VERİYORUM  >>>", fill=accent, font=font_cta_big)
        draw.text((100, 1390), "Kaybolmaması için sağ alttan Kaydetmeyi unutma", fill=(190, 200, 218), font=font_cta_sm)
    else:
        draw.text((100, 1340), "YORUMA 'LİNK' YAZ  >>>  DM'DEN HEMEN ATAYIM!", fill=accent, font=font_cta_big)
        draw.text((100, 1390), "Tüm linkler aynı anda t.me/aikisayol kanalında paylaşıldı", fill=(235, 240, 250), font=font_cta_sm)

    canvas.convert("RGB").save(img_path, "JPEG", quality=95)

def fetch_automatic_background_track(duration_sec: float, scene_transitions: list):
    candidates = AUTO_MUSIC_URLS[:]
    random.shuffle(candidates)
    headers = {"User-Agent": "AIKisayolBot/7.1 (https://t.me/aikisayol)"}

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
                return sub.volumex(0.75)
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
            ping = math.sin(2 * math.pi * 880.0 * t) * math.exp(-18.0 * t) * 0.55 if t < 0.2 else 0.0
            beat_env = math.exp(-5.8 * (t % 0.44))
            bass = math.sin(2 * math.pi * 58.27 * t) * 0.58 * beat_env
            whoosh = 0.0
            for tr in scene_transitions:
                if 0.0 <= (t - tr) <= 0.18:
                    prog = (t - tr) / 0.18
                    freq = 320.0 + 880.0 * prog
                    whoosh += math.sin(2 * math.pi * freq * t) * math.sin(math.pi * prog) * 0.45
            val = int(max(-32767, min(32767, (ping + bass + whoosh) * 32767 * 0.26)))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(frames)
    return AudioFileClip("bg_music.wav").set_duration(duration_sec)

def create_high_retention_loop_reels(item: dict, output_video: str, slot_name: str):
    theme = SLOT_THEMES.get(slot_name, SLOT_THEMES["aksam"])
    topic = item.get("topic", "AI Kısayol")
    hook = item.get("hook", item.get("s1", "Bu ücretsiz yapay zeka saatlerini kurtaracak!"))
    solution = item.get("solution", item.get("s2", topic + " ile işlemlerini saniyeler içinde tamamla."))
    tool_url = extract_tool_url(item)

    site_screenshot = fetch_real_website_screenshot(tool_url, 904, 260) if tool_url else None

    scenes_data = [
        {"headline": hook, "subtext": "Çoğu kişi bunu hâlâ manuel yaparak saatlerini kaybediyor:", "chunk_dur": 0.72},
        {"headline": "SİTENİN ADI: " + topic, "subtext": solution, "chunk_dur": 0.80},
        {"headline": "YORUMA LİNK YAZ HEMEN ATAYIM", "subtext": "Doğrudan tıklanabilir link profildeki Telegram kanalında da sabitlendi.", "chunk_dur": 0.70}
    ]

    clips = []
    transition_times = []
    elapsed = 0.0

    for idx, sc in enumerate(scenes_data):
        if idx > 0:
            transition_times.append(elapsed)

        chunks = split_dynamic_chunks(sc["headline"], words_per_chunk=3)
        cdur = sc["chunk_dur"]

        for c_idx in range(len(chunks)):
            frame_file = f"ret_scene_{idx}_{c_idx}.jpg"
            render_high_retention_frame(
                step_num=idx + 1,
                total_steps=len(scenes_data),
                chunks=chunks,
                active_chunk_idx=c_idx,
                subtext=sc["subtext"],
                tool_name=topic,
                tool_url=tool_url,
                site_screenshot=site_screenshot,
                img_path=frame_file,
                theme=theme
            )
            clip = (
                ImageClip(frame_file)
                .set_duration(cdur)
                .resize(lambda t, d=cdur, bz=1.0 + 0.012 * c_idx: bz + 0.022 * (t / d))
                .set_position("center")
            )
            clips.append(clip)
            elapsed += cdur

    video_concat = concatenate_videoclips(clips, method="compose")
    bg_audio = fetch_automatic_background_track(video_concat.duration, transition_times)

    final_video = video_concat.set_audio(bg_audio)
    final_video.write_videofile(output_video, fps=24, codec="libx264", audio_codec="aac", verbose=False, logger=None)

def create_autonomous_story_image(item: dict, output_path: str, slot_name: str):
    theme = SLOT_THEMES.get(slot_name, SLOT_THEMES["aksam"])
    accent = theme["accent"]
    secondary = theme["secondary"]
    topic = strip_unsupported_chars(item.get("topic", "Yeni AI Aracı"))
    hook = strip_unsupported_chars(item.get("hook", item.get("s1", "Bu ücretsiz yapay zeka saatlerini kurtaracak!")))
    solution = strip_unsupported_chars(item.get("solution", item.get("s2", topic + " ile işlemlerini saniyeler içinde tamamla.")))

    width, height = 1080, 1920
    canvas = Image.new("RGBA", (width, height), (*theme["bg"], 255))
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([80, 180, width - 80, 1080], fill=theme["glow"])
    glow = glow.filter(ImageFilter.GaussianBlur(170))
    canvas = Image.alpha_composite(canvas, glow)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle([64, 210, width - 64, 1610], radius=44, fill=theme["surface"], outline=accent, width=3)

    font_badge = load_font(25, bold=True)
    font_hero = load_font(60, bold=True)
    font_sub = load_font(34, bold=False)
    font_tool = load_font(32, bold=True)
    font_cta = load_font(27, bold=True)

    draw.rounded_rectangle([110, 270, 525, 332], radius=14, fill=accent)
    draw.text((136, 286), "YENİ AI KISAYOLU YAYINDA", fill=theme["accent_text"], font=font_badge)

    wrapped_hook = textwrap.fill(tr_upper(hook), width=19)
    draw.multiline_text((110, 385), wrapped_hook, fill=(255, 255, 255), font=font_hero, spacing=18)

    hb = draw.multiline_textbbox((110, 385), wrapped_hook, font=font_hero, spacing=18)
    sub_y = hb[3] + 38

    wrapped_sol = textwrap.fill(solution, width=32)
    draw.multiline_text((110, sub_y), wrapped_sol, fill=(195, 206, 225), font=font_sub, spacing=14)

    box_y1, box_y2 = 1115, 1415
    draw.rounded_rectangle([110, box_y1, width - 110, box_y2], radius=28, fill=(10, 14, 22), outline=secondary, width=2)
    draw.text((146, box_y1 + 28), "ARAÇ ADI: " + tr_upper(topic), fill=secondary, font=font_tool)
    draw.text((146, box_y1 + 88), "1. Son Reels videosuna 'LİNK' yorumu at", fill=(230, 236, 248), font=font_badge)
    draw.text((146, box_y1 + 136), "2. Doğrudan link & komut profildeki", fill=(230, 236, 248), font=font_badge)
    draw.text((146, box_y1 + 180), "   Telegram kanalında (t.me/aikisayol)", fill=accent, font=font_cta)

    draw.rounded_rectangle([110, 1465, width - 110, 1550], radius=20, fill=accent)
    draw.text((168, 1492), "PROFİLE GİR  >>>  TELEGRAM LİNKİNE TIKLA", fill=theme["accent_text"], font=font_cta)

    canvas.convert("RGB").save(output_path, "JPEG", quality=95)

def send_telegram_poll(question: str, options: list):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPoll"
    try:
        payload = {
            "chat_id": CHANNEL_ID,
            "question": question[:255],
            "options": json.dumps(options[:6], ensure_ascii=False),
            "is_anonymous": True
        }
        HTTP.post(url, json=payload, timeout=30)
    except Exception as e:
        print("Telegram anket gönderilemedi:", e)

def send_telegram_message(text: str, tool_url: str = "", pin_this: bool = False):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    buttons = []
    if tool_url and tool_url.startswith("http"):
        buttons.append([{"text": "🚀 ARACI ŞİMDİ ÜCRETSİZ AÇ", "url": tool_url}])
    share_text = quote("Her gün ücretsiz yapay zeka araçları ve hazır komutlar paylaşan efsane kanal 👇")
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
            return
        except Exception as e:
            print("Telegram gönderim denemesi", attempt, "başarısız:", e)
            if attempt == 4:
                raise
            time.sleep(3)

def wait_for_media_ready(creation_id: str, max_attempts: int = 18):
    status_url = f"https://graph.facebook.com/v21.0/{creation_id}"
    for i in range(max_attempts):
        r = HTTP.get(status_url, params={"fields": "status_code,status", "access_token": IG_ACCESS_TOKEN}, timeout=30)
        if r.ok:
            data = r.json()
            status = data.get("status_code")
            if status == "FINISHED":
                return True
            if status == "ERROR":
                return False
        time.sleep(10)
    return False

def post_first_comment_on_instagram(media_id: str):
    if os.path.exists("ig_first_comment.txt"):
        with open("ig_first_comment.txt", "r", encoding="utf-8") as f:
            comment_text = f.read().strip()
    else:
        comment_text = (
            "📌 Sitenin doğrudan tıklanabilir linkini profildeki Telegram kanalımıza (t.me/aikisayol) sabitledik! "
            "İstersen yoruma 'LİNK' yaz, sana da DM'den gönderelim 👇"
        )
    comment_url = f"https://graph.facebook.com/v21.0/{media_id}/comments"
    HTTP.post(comment_url, data={"message": comment_text, "access_token": IG_ACCESS_TOKEN}, timeout=30)

def publish_reels_to_instagram():
    with open("ig_caption.txt", "r", encoding="utf-8") as f:
        caption = f.read().strip()

    create_url = f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media"
    ts = int(time.time())
    video_url = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main/reels_post.mp4?v={ts}"
    r1 = HTTP.post(create_url, data={
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption,
        "share_to_feed": "true",
        "access_token": IG_ACCESS_TOKEN
    }, timeout=30)
    if not r1.ok:
        raise RuntimeError("Instagram Reels konteyner hatası: " + r1.text)
    creation_id = r1.json()["id"]

    if not wait_for_media_ready(creation_id):
        raise RuntimeError("Reels zaman aşımına uğradı veya işlenemedi.")

    publish_url = f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media_publish"
    r2 = HTTP.post(publish_url, data={"creation_id": creation_id, "access_token": IG_ACCESS_TOKEN}, timeout=30)
    if not r2.ok:
        raise RuntimeError("Instagram Reels yayınlama hatası: " + r2.text)

    published_media_id = r2.json().get("id")
    if published_media_id:
        time.sleep(4)
        post_first_comment_on_instagram(published_media_id)

def publish_story_to_instagram():
    create_url = f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media"
    ts = int(time.time())
    image_url = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main/story_post.jpg?v={ts}"
    r1 = HTTP.post(create_url, data={
        "media_type": "STORIES",
        "image_url": image_url,
        "access_token": IG_ACCESS_TOKEN
    }, timeout=30)
    if not r1.ok:
        raise RuntimeError("Instagram Story konteyner hatası: " + r1.text)
    creation_id = r1.json()["id"]

    if not wait_for_media_ready(creation_id, max_attempts=10):
        raise RuntimeError("Story zaman aşımına uğradı veya işlenemedi.")

    publish_url = f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media_publish"
    r2 = HTTP.post(publish_url, data={"creation_id": creation_id, "access_token": IG_ACCESS_TOKEN}, timeout=30)
    if not r2.ok:
        raise RuntimeError("Instagram Story yayınlama hatası: " + r2.text)

if __name__ == "__main__":
    print("Bot başlatıldı (Bot API + Çok Kaynaklı Kartopu S4S V7.1) -> Slot:", slot, "Mod:", mode)
    if mode == "prepare":
        item, _ = peek_queue(slot)
        topic_title = item.get("topic", slot + "_yayini")
        extracted_url = extract_tool_url(item)

        create_high_retention_loop_reels(item, "reels_post.mp4", slot_name=slot)
        create_autonomous_story_image(item, "story_post.jpg", slot_name=slot)

        hook_line = item.get("hook", item.get("s1", topic_title))
        base_cap = item.get("reels_cap", item.get("solution", ""))
        full_caption = (
            "⚡ " + hook_line + "\n\n"
            "💬 Sitenin doğrudan tıklanabilir linkini ve hazır komutunu DM'den atmam için yoruma 'LİNK' yaz! 👇\n\n"
            "✅ Araç: " + topic_title + " — " + base_cap + "\n"
            "📥 Tüm ücretsiz yapay zeka arşivi profildeki Telegram kanalımızda (t.me/aikisayol)!\n"
            "🔖 Kaybolmaması için sağ alttan kaydetmeyi unutma.\n\n"
            "#yapayzeka #ai #teknoloji #verimlilik #ücretsiz #girişimcilik #reels"
        )
        with open("ig_caption.txt", "w", encoding="utf-8") as f:
            f.write(full_caption)

        first_comment = (
            "📌 " + topic_title + " sitesinin doğrudan tıklanabilir linkini ve hazır komut şablonunu "
            "profildeki Telegram kanalımıza (t.me/aikisayol) sabitledik! "
            "İstersen yoruma 'LİNK' yaz, sana da DM'den gönderelim 👇"
        )
        with open("ig_first_comment.txt", "w", encoding="utf-8") as f:
            f.write(first_comment)

        send_telegram_message(item["tg_text"], tool_url=extracted_url, pin_this=False)

        if slot == "ogle":
            poll_q = item.get("poll_q", "Bu yapay zeka kısayolunu ilk nerede deneyeceksin?")
            poll_opts = item.get("poll_opts", ["İş / Para Kazanma", "Sosyal Medya / İçerik", "Okul / Araştırma", "Sadece Merak Ettim"])
            send_telegram_poll(poll_q, poll_opts)
            run_daily_s4s_hunter(target_count=3)

        commit_queue_pop(slot)
        save_to_history(topic_title)
        print(slot.upper() + " yayını hazırlandı: " + topic_title)

    elif mode == "s4s_only":
        run_daily_s4s_hunter(target_count=3)

    elif mode == "publish_ig":
        if os.path.exists("reels_post.mp4"):
            publish_reels_to_instagram()
        if os.path.exists("story_post.jpg"):
            time.sleep(5)
            publish_story_to_instagram()
