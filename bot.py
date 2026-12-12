import os
import re
import sys
import json
import math
import time
import wave
import random
import struct
import textwrap
from datetime import datetime, timezone
from io import BytesIO
from urllib.parse import quote, unquote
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
    """S4S taraması için 429 beklemelerine takılmayan ultra hızlı HTTP oturumu."""
    session = requests.Session()
    retry_strategy = Retry(total=1, backoff_factor=0.2, status_forcelist=[502, 503, 504])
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

RESERVED_TG_PATHS = {
    "s", "share", "joinchat", "addstickers", "proxy", "socks",
    "setlanguage", "iv", "c", "bg", "login", "telegram", "durov", "aikisayol"
}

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
    base = "https://api.telegram.org"
    url = base + "/bot" + BOT_TOKEN + "/sendMessage"
    payload = {
        "chat_id": ADMIN_CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        res = HTTP.post(url, json=payload, timeout=20)
        if not res.ok:
            print("Yönetici bildirimi hatası:", res.status_code, res.text)
    except Exception as e:
        print("Yönetici bildirimi gönderilemedi:", e)

def load_history_list(filepath: str = HISTORY_FILE) -> list:
    if not os.path.exists(filepath):
        return []
    with open(filepath, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]

def extract_human_contact(text: str, channel_handle: str) -> str:
    """Metin içinden hem @kullaniciadi hem t.me/kullaniciadi biçimindeki gerçek yönetici hesabını çıkarır."""
    if not text:
        return ""
    ch_low = channel_handle.lstrip("@").lower()
    blocked = RESERVED_TG_PATHS | {ch_low}

    # 1. İletişim/reklam/admin kelimelerinin hemen yanındaki @etiket veya t.me/link
    priority_patterns = [
        r"(?:iletişim|iletisim|reklam|admin|yönetici|yonetici|işbirliği|isbirligi|dm|ulaşım|ulasim|kurucu|owner)[^@a-zA-Z0-9_]{0,30}(?:@|t\.me/)([a-zA-Z0-9_]{5,32})",
    ]
    for pat in priority_patterns:
        for cand in re.findall(pat, text, flags=re.IGNORECASE):
            cl = cand.lower()
            if cl not in blocked and not cl.endswith("bot"):
                return "@" + cand

    # 2. Genel @etiket taraması
    for cand in re.findall(r"@([a-zA-Z0-9_]{5,32})", text):
        cl = cand.lower()
        if cl not in blocked and not cl.endswith("bot"):
            return "@" + cand

    return ""

def inspect_channel_web_preview(handle: str, max_inactive_days: int = 30) -> dict:
    """t.me/s/<kanal> üzerinden son 30 gün aktivitesini, açık admin hesabını ve S4S yapılan diğer kanalları okur."""
    clean_h = handle.lstrip("@")
    url = f"https://t.me/s/{clean_h}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
        "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8"
    }
    result = {
        "is_active": False,
        "days_ago": 999,
        "web_contact": "",
        "peer_handles": []
    }

    try:
        r = FAST_HTTP.get(url, headers=headers, timeout=6)
        if not r.ok or "tgme_widget_message" not in r.text:
            return result

        timestamps = re.findall(r'<time[^>]+datetime="([^"]+)"', r.text)
        latest_dt = None
        for ts in timestamps:
            try:
                dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                if latest_dt is None or dt > latest_dt:
                    latest_dt = dt
            except Exception:
                continue

        if latest_dt is None:
            return result

        days_ago = max(0, (datetime.now(timezone.utc) - latest_dt).days)
        result["days_ago"] = days_ago
        result["is_active"] = (days_ago <= max_inactive_days)

        plain_text = re.sub(r"<[^>]+>", " ", r.text)
        result["web_contact"] = extract_human_contact(plain_text, clean_h)

        # Paylaşımlarda geçen diğer kanalları kartopu taraması için topla
        peers = re.findall(r"(?:t\.me/|@)([a-zA-Z0-9_]{5,32})", r.text)
        unique_peers = []
        for p in peers:
            pl = p.lower()
            if pl != clean_h.lower() and pl not in RESERVED_TG_PATHS and not pl.endswith("bot"):
                unique_peers.append(p)
        result["peer_handles"] = list(dict.fromkeys(unique_peers))[:15]

    except Exception:
        pass

    return result

def search_real_telegram_channels_via_web(seen_channels: set) -> list:
    """DuckDuckGo üzerinden gerçekte indekslenmiş, iletişim bilgisi içeren Türk Telegram kanallarını çeker."""
    queries = [
        'site:t.me "yapay zeka" "iletişim"',
        'site:t.me "yazılım" "reklam"',
        'site:t.me "teknoloji" "admin"',
        'site:t.me "girişimcilik" "iletişim"'
    ]
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"
    }
    found_handles = []
    for q in queries:
        try:
            r = FAST_HTTP.post("https://html.duckduckgo.com/html/", data={"q": q}, headers=headers, timeout=6)
            if not r.ok:
                continue
            decoded_html = unquote(r.text)
            matches = re.findall(r"t\.me/(?:s/)?([a-zA-Z0-9_]{5,32})", decoded_html)
            for m in matches:
                ml = m.lower()
                if ml not in seen_channels and ml not in RESERVED_TG_PATHS and not ml.endswith("bot"):
                    found_handles.append(m)
        except Exception:
            continue
    return list(dict.fromkeys(found_handles))

def fetch_ai_s4s_candidates_fast(seen_channels: set) -> list:
    """Tek hızlı istek ile Gemini AI'dan yedek Türk kanal adayları alır."""
    if not GEMINI_API_KEY:
        return []

    seen_sample = ", ".join(list(seen_channels)[-60:])
    prompt = f"""
Türkiye'de yayın yapan aktif ve halka açık Telegram kanallarının kullanıcı adlarını (handle) listele.
Kategoriler: Yapay Zeka, Yazılım, Teknoloji, Girişimcilik, E-Ticaret, Dijital Pazarlama, Ücretsiz Kaynaklar.
BUNLARI YAZMA: {seen_sample}
Sadece '@' olmadan 30 adet kanal kullanıcı adı içeren JSON dizisi döndür: ["kanal1", "kanal2"]
"""
    for model_name in ["gemini-2.5-flash-latest", "gemini-2.0-flash", "gemini-3-flash-preview"]:
        api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
        try:
            res = FAST_HTTP.post(
                api_url,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9}
                },
                timeout=12
            )
            if not res.ok:
                continue
            raw_text = res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            raw_text = re.sub(r"^```json\s*|\s*```$", "", raw_text, flags=re.MULTILINE).strip()
            arr = json.loads(raw_text)
            if isinstance(arr, list):
                cleaned = []
                for x in arr:
                    c = re.sub(r"[^a-zA-Z0-9_]", "", str(x).lstrip("@"))
                    if len(c) >= 5 and c.lower() not in seen_channels and not c.lower().endswith("bot"):
                        cleaned.append(c)
                return cleaned
        except Exception:
            continue
    return []

def run_daily_s4s_hunter(target_count: int = 3):
    """
    Maksimum 45 saniyede gerçek web indeksi + kartopu S4S taraması yaparak
    son 30 günde aktif VE yönetici iletişim bilgisi açık 3 kanalı DM kutuna gönderir.
    """
    if not ADMIN_CHAT_ID:
        print("UYARI: ADMIN_CHAT_ID secret değeri boş! DM atılamıyor.")
        return

    start_ts = time.time()
    max_duration_sec = 45

    print("Hızlı S4S Hedef Avcısı başlatıldı (Maksimum süre: 45 sn)...")
    seen_channels = set(c.lower() for c in load_history_list(S4S_HISTORY_FILE))
    own_handle = CHANNEL_ID.lstrip("@").lower()
    seen_channels.update(RESERVED_TG_PATHS | {own_handle})

    # 1. Aşama: Gerçek web indeksinden iletişim bilgisi olan kanalları çek (~3-5 sn)
    candidate_queue = search_real_telegram_channels_via_web(seen_channels)
    print(f"Web aramasından {len(candidate_queue)} gerçek kanal adayı bulundu.")

    # 2. Aşama: Yeterli aday yoksa tek hızlı Gemini çağrısıyla destekle (~3-5 sn)
    if len(candidate_queue) < 20:
        ai_list = fetch_ai_s4s_candidates_fast(seen_channels)
        candidate_queue.extend(ai_list)

    candidate_queue = list(dict.fromkeys(candidate_queue))
    random.shuffle(candidate_queue)

    pitch_text = (
        "Selam dostum, @aikisayol kanalının yöneticisiyim. Kitlelerimiz birebir örtüşüyor. "
        "Karşılıklı olarak 24 saatlik kanal tanıtımı (S4S) yapalım mı? İkimiz de sıfır maliyetle organik abone kazanmış oluruz."
    )
    encoded_pitch = quote(pitch_text)

    discovered = []
    checked_total = 0

    while candidate_queue and len(discovered) < target_count and checked_total < 65:
        if (time.time() - start_ts) > max_duration_sec:
            print("Zaman sınırı (45 sn) doldu, bulunan sonuçlar gönderiliyor...")
            break

        h = candidate_queue.pop(0)
        hl = h.lower()
        if hl in seen_channels or hl in RESERVED_TG_PATHS or hl.endswith("bot"):
            continue

        checked_total += 1
        seen_channels.add(hl)

        try:
            chat_res = FAST_HTTP.get(
                f"https://api.telegram.org/bot{BOT_TOKEN}/getChat",
                params={"chat_id": f"@{h}"},
                timeout=5
            )
            if not chat_res.ok:
                continue

            chat_info = chat_res.json().get("result", {})
            if chat_info.get("type") != "channel":
                continue

            count_res = FAST_HTTP.get(
                f"https://api.telegram.org/bot{BOT_TOKEN}/getChatMemberCount",
                params={"chat_id": f"@{h}"},
                timeout=5
            )
            members = count_res.json().get("result", 0) if count_res.ok else 0

            if not (60 <= members <= 35000):
                continue

            web_info = inspect_channel_web_preview(h, max_inactive_days=30)

            # Aktif kanalın paylaştığı diğer kanalları kartopu olarak kuyruğun başına ekle
            for peer in web_info.get("peer_handles", []):
                if peer.lower() not in seen_channels:
                    candidate_queue.insert(0, peer)

            if not web_info["is_active"]:
                continue

            desc = chat_info.get("description", "")
            admin_contact = extract_human_contact(desc, h) or web_info.get("web_contact", "")

            if not admin_contact:
                continue

            title = strip_unsupported_chars(chat_info.get("title", h))
            discovered.append({
                "handle": "@" + h,
                "title": title,
                "members": members,
                "admin": admin_contact,
                "days_ago": web_info["days_ago"]
            })
            print(f"BULUNDU ({len(discovered)}/{target_count}): @{h} -> Admin: {admin_contact}")

            with open(S4S_HISTORY_FILE, "a", encoding="utf-8") as sf:
                sf.write(hl + "\n")

        except Exception:
            continue

    elapsed_sec = round(time.time() - start_ts, 1)

    if not discovered:
        send_admin_alert(
            f"ℹ️ <b>S4S Avcısı Raporu ({elapsed_sec} sn):</b> Bu turda kriterlere uyan yeni kanal bulunamadı. "
            "Tekrar çalıştırdığında yeni havuz taranacaktır."
        )
        return

    lines = [
        f"🤝 <b>GÜNLÜK S4S HEDEFLERİ HAZIR ({elapsed_sec} sn)</b>",
        "<i>Son 30 günde aktif ve yönetici hesabı açık kanallar aşağıda. Butona bastığında mesaj kutusu hazır metinle açılır:</i>\n"
    ]
    buttons = []

    for idx, ch in enumerate(discovered, 1):
        activity_str = "Bugün aktif" if ch["days_ago"] == 0 else f"{ch['days_ago']} gün önce aktif"
        lines.append(
            f"{idx}️⃣ <b>{ch['title']}</b> ({ch['handle']})\n"
            f"   👥 <b>{ch['members']} Abone</b> | 🟢 {activity_str} | 👤 Admin: <b>{ch['admin']}</b>"
        )
        admin_clean = ch["admin"].lstrip("@")
        target_link = f"https://t.me/{admin_clean}?text={encoded_pitch}"
        btn_label = f"💬 {idx}. {ch['admin']} ile Sohbet Aç ({ch['members']} Abone)"
        buttons.append([{"text": btn_label, "url": target_link}])

    lines.append(f"\n📋 <b>Yedek Kopyala-Yapıştır Metni:</b>\n<code>{pitch_text}</code>")

    send_admin_alert("\n".join(lines), reply_markup={"inline_keyboard": buttons})
    print(f"S4S Avcısı {elapsed_sec} saniyede tamamlandı: {len(discovered)} hedef gönderildi.")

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
2. "hook" alanı maksimum 10 kelime olsun ve site adını gizleyerek merak uyandırsın (Örn: "Tasarımcılara binlerce lira ödemeyi bıraktıran ücretsiz site!").
3. "tg_text" alanı Telegram HTML etiketleri (<b>, <code>, <i>) içersin ve sonunda link bulunsun.
4. Yanıt olarak SADECE geçerli bir JSON nesnesi döndür, markdown veya açıklama ekleme.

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
        "gemini-3-flash-preview",
        "gemini-2.5-flash-latest",
        "gemini-2.0-flash",
        "gemini-1.5-flash-latest"
    ]

    last_error = ""
    success_model = None
    raw_text = ""

    for model_name in model_candidates:
        api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
        try:
            res = HTTP.post(
                api_url,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.7}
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
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AIKisayolBot/5.8"}

    for attempt in range(2):
        try:
            r = HTTP.get(shot_url, headers=headers, timeout=18)
            if r.ok and len(r.content) > 22000:
                img = Image.open(BytesIO(r.content)).convert("RGB")
                img = img.resize((box_w, box_h), Image.Resampling.LANCZOS)
                return img
            time.sleep(3)
        except Exception as e:
            print("Canlı site ekran görüntüsü alınamadı (yedek arayüz kullanılacak):", e)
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
    headers = {"User-Agent": "AIKisayolBot/5.8 (https://t.me/aikisayol)"}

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

    print("Hedef Web Sitesi URL:", tool_url if tool_url else "Prompt İçeriği (URL Yok)")
    site_screenshot = fetch_real_website_screenshot(tool_url, 904, 260) if tool_url else None
    if site_screenshot:
        print("Canlı web sitesi ekran görüntüsü başarıyla videoya eklendi!")

    scenes_data = [
        {
            "headline": hook,
            "subtext": "Çoğu kişi bunu hâlâ manuel yaparak saatlerini kaybediyor:",
            "chunk_dur": 0.72
        },
        {
            "headline": "SİTENİN ADI: " + topic,
            "subtext": solution,
            "chunk_dur": 0.80
        },
        {
            "headline": "YORUMA LİNK YAZ HEMEN ATAYIM",
            "subtext": "Doğrudan tıklanabilir link profildeki Telegram kanalında da sabitlendi.",
            "chunk_dur": 0.70
        }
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
    base = "https://api.telegram.org"
    url = base + "/bot" + BOT_TOKEN + "/sendPoll"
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
    base = "https://api.telegram.org"
    url = base + "/bot" + BOT_TOKEN + "/sendMessage"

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
                pin_url = base + "/bot" + BOT_TOKEN + "/pinChatMessage"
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

def post_first_comment_on_instagram(media_id: str):
    if os.path.exists("ig_first_comment.txt"):
        with open("ig_first_comment.txt", "r", encoding="utf-8") as f:
            comment_text = f.read().strip()
    else:
        comment_text = (
            "📌 Sitenin doğrudan tıklanabilir linkini ve '50+ Ücretsiz AI Kısayol Rehberi'ni profildeki Telegram kanalımıza (t.me/aikisayol) sabitledik! "
            "İstersen yoruma 'LİNK' yaz, sana da DM'den gönderelim 👇"
        )

    graph_base = "https://graph.facebook.com"
    comment_url = graph_base + "/v21.0/" + str(media_id) + "/comments"
    res = HTTP.post(comment_url, data={
        "message": comment_text,
        "access_token": IG_ACCESS_TOKEN
    }, timeout=30)

    if res.ok:
        print("Instagram otomatik ilk yorum başarıyla atıldı! Comment ID:", res.json().get("id"))
    else:
        print("UYARI: İlk yorum atılamadı:", res.status_code, res.text)

def publish_reels_to_instagram():
    with open("ig_caption.txt", "r", encoding="utf-8") as f:
        caption = f.read().strip()

    graph_base = "https://graph.facebook.com"
    raw_base = "https://raw.githubusercontent.com"
    create_url = graph_base + "/v21.0/" + IG_USER_ID + "/media"
    ts = int(time.time())

    video_url = raw_base + "/" + GITHUB_REPO + "/main/reels_post.mp4?v=" + str(ts)
    payload = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption,
        "share_to_feed": "true",
        "access_token": IG_ACCESS_TOKEN
    }

    r1 = HTTP.post(create_url, data=payload, timeout=30)
    if not r1.ok:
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
        raise RuntimeError("Instagram Reels yayınlama hatası: " + r2.text)

    published_media_id = r2.json().get("id")
    print("Instagram Loop Reels yayınlandı! Media ID:", published_media_id)

    if published_media_id:
        time.sleep(4)
        post_first_comment_on_instagram(published_media_id)

def publish_story_to_instagram():
    graph_base = "https://graph.facebook.com"
    raw_base = "https://raw.githubusercontent.com"
    create_url = graph_base + "/v21.0/" + IG_USER_ID + "/media"
    ts = int(time.time())

    image_url = raw_base + "/" + GITHUB_REPO + "/main/story_post.jpg?v=" + str(ts)
    payload = {
        "media_type": "STORIES",
        "image_url": image_url,
        "access_token": IG_ACCESS_TOKEN
    }

    r1 = HTTP.post(create_url, data=payload, timeout=30)
    if not r1.ok:
        raise RuntimeError("Instagram Story konteyner hatası: " + r1.text)
    creation_id = r1.json()["id"]

    if not wait_for_media_ready(creation_id, max_attempts=10):
        raise RuntimeError("Story zaman aşımına uğradı veya işlenemedi.")

    publish_url = graph_base + "/v21.0/" + IG_USER_ID + "/media_publish"
    r2 = HTTP.post(publish_url, data={
        "creation_id": creation_id,
        "access_token": IG_ACCESS_TOKEN
    }, timeout=30)
    if not r2.ok:
        raise RuntimeError("Instagram Story yayınlama hatası: " + r2.text)

    print("Instagram Otomatik Story yayınlandı!")

if __name__ == "__main__":
    print("Bot başlatıldı (Hızlı S4S V5.8) -> Slot:", slot, "Mod:", mode)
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
