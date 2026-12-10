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
    if remaining == 1:
        send_admin_alert("⏳ <b>Son 1 Gün Kaldı!</b> " + slot_name.upper() + " kuyruğunda 1 içerik kaldı.")
    elif remaining == 0:
        send_admin_alert("🏁 <b>Kuyruk Sıfırlandı!</b> " + slot_name.upper() + " kuyruğu bitti.")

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

def create_autonomous_story_image(item: dict, output_path: str, slot_name: str):
    """Instagram Story (1080x1920) için otomatik paylaşılacak trafik ve etkileşim görseli üretir."""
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

    # Üst rozet
    draw.rounded_rectangle([110, 270, 525, 332], radius=14, fill=accent)
    draw.text((136, 286), "YENİ AI KISAYOLU YAYINDA", fill=theme["accent_text"], font=font_badge)

    # Ana Manşet
    wrapped_hook = textwrap.fill(tr_upper(hook), width=19)
    draw.multiline_text((110, 385), wrapped_hook, fill=(255, 255, 255), font=font_hero, spacing=18)

    hb = draw.multiline_textbbox((110, 385), wrapped_hook, font=font_hero, spacing=18)
    sub_y = hb[3] + 38

    # Açıklama
    wrapped_sol = textwrap.fill(solution, width=32)
    draw.multiline_text((110, sub_y), wrapped_sol, fill=(195, 206, 225), font=font_sub, spacing=14)

    # Orta-Alt Araç & Telegram Yönlendirme Kutusu
    box_y1, box_y2 = 1115, 1415
    draw.rounded_rectangle([110, box_y1, width - 110, box_y2], radius=28, fill=(10, 14, 22), outline=secondary, width=2)
    draw.text((146, box_y1 + 28), "ARAÇ ADI: " + tr_upper(topic), fill=secondary, font=font_tool)
    draw.text((146, box_y1 + 88), "1. Son Reels videosunu izle & kaydet", fill=(230, 236, 248), font=font_badge)
    draw.text((146, box_y1 + 136), "2. Doğrudan link & komut profildeki", fill=(230, 236, 248), font=font_badge)
    draw.text((146, box_y1 + 180), "   Telegram kanalında (t.me/aikisayol)", fill=accent, font=font_cta)

    # Alt CTA
    draw.rounded_rectangle([110, 1465, width - 110, 1550], radius=20, fill=accent)
    draw.text((168, 1492), "PROFİLE GİR  >>>  TELEGRAM LİNKİNE TIKLA", fill=theme["accent_text"], font=font_cta)

    canvas.convert("RGB").save(output_path, "JPEG", quality=95)

def fetch_automatic_background_track(duration_sec: float, scene_transitions: list) -> AudioFileClip:
    candidates = AUTO_MUSIC_URLS[:]
    random.shuffle(candidates)
    headers = {"User-Agent": "AIKisayolBot/3.1 (https://t.me/aikisayol)"}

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
                if 0.0 <= (t - tr) <= 0.20:
                    prog = (t - tr) / 0.20
                    freq = 300.0 + 840.0 * prog
                    whoosh += math.sin(2 * math.pi * freq * t) * math.sin(math.pi * prog) * 0.42
            val = int(max(-32767, min(32767, (ping + bass + whoosh) * 32767 * 0.26)))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(frames)
    return AudioFileClip("bg_music.wav").set_duration(duration_sec)

def create_autonomous_viral_reels(item: dict, output_video: str, slot_name: str):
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
            "dur": 3.1
        },
        {
            "headline": "ÜCRETSİZ ERİŞİM LİNKİ HAZIR",
            "subtext": "Yoruma 'AI' yaz veya profildeki Telegram kanalından (t.me/aikisayol) tek tıkla aç.",
            "dur": 2.4
        }
    ]

    clips = []
    transition_times = []
    elapsed = 0.0

    for idx, sc in enumerate(scenes_data):
        if idx > 0:
            transition_times.append(elapsed)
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
        elapsed += dur

    video_concat = concatenate_videoclips(clips, method="compose")
    bg_audio = fetch_automatic_background_track(video_concat.duration, transition_times)

    final_video = video_concat.set_audio(bg_audio)
    final_video.write_videofile(output_video, fps=24, codec="libx264", audio_codec="aac", verbose=False, logger=None)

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

    print("Instagram Tam Otonom Reels başarıyla yayınlandı!")

def publish_story_to_instagram():
    """Oluşturulan story_post.jpg görselini Instagram Hikayesine otomatik yayınlar."""
    graph_base = "https://graph.facebook.com"
    raw_base = "https://raw.githubusercontent.com"
    create_url = graph_base + "/v21.0/" + IG_USER_ID + "/media"
    ts = int(time.time())

    image_url = raw_base + "/" + GITHUB_REPO + "/main/story_post.jpg?v=" + str(ts)
    print("Story Görsel URL:", image_url)
    payload = {
        "media_type": "STORIES",
        "image_url": image_url,
        "access_token": IG_ACCESS_TOKEN
    }

    r1 = HTTP.post(create_url, data=payload, timeout=30)
    if not r1.ok:
        print("INSTAGRAM STORY KONTEYNER HATASI:", r1.status_code, r1.text)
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
        print("INSTAGRAM STORY YAYINLAMA HATASI:", r2.status_code, r2.text)
        raise RuntimeError("Instagram Story yayınlama hatası: " + r2.text)

    print("Instagram Tam Otonom Story başarıyla yayınlandı!")

if __name__ == "__main__":
    print("Bot başlatıldı (100% Tam Otonom Reels + Story Modu) -> Slot:", slot, "Mod:", mode)
    if mode == "prepare":
        item, _ = peek_queue(slot)
        topic_title = item.get("topic", slot + "_yayini")

        create_autonomous_viral_reels(item, "reels_post.mp4", slot_name=slot)
        create_autonomous_story_image(item, "story_post.jpg", slot_name=slot)

        hook_line = item.get("hook", item.get("s1", topic_title))
        base_cap = item.get("reels_cap", item.get("solution", ""))
        full_caption = (
            "⚡ " + hook_line + "\n\n"
            "✅ Site: " + topic_title + " — " + base_cap + "\n\n"
            "📥 Doğrudan tıklanabilir linki ve '50+ Ücretsiz AI Kısayol Rehberi'ni profildeki Telegram kanalına sabitledim (t.me/aikisayol)!\n"
            "🔖 Kaybolmaması için sağ alttan kaydet, işine yarayacak arkadaşına gönder.\n"
            "💬 Bu aracı daha önce duymuş muydun? Yoruma 'AI' yaz 👇\n\n"
            "#yapayzeka #ai #teknoloji #verimlilik #ücretsiz #girişimcilik #reels"
        )
        with open("ig_caption.txt", "w", encoding="utf-8") as f:
            f.write(full_caption)

        send_telegram_message(item["tg_text"])
        commit_queue_pop(slot)
        save_to_history(topic_title)
        print(slot.upper() + " Tam Otonom Reels & Story hazırlandı: " + topic_title)

    elif mode == "publish_ig":
        if os.path.exists("reels_post.mp4"):
            publish_reels_to_instagram()
        else:
            print("Yayınlanacak reels_post.mp4 dosyası bulunamadı.")

        if os.path.exists("story_post.jpg"):
            time.sleep(5)
            publish_story_to_instagram()
        else:
            print("Yayınlanacak story_post.jpg dosyası bulunamadı.")
