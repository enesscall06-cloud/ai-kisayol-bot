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
        "bg": (9, 11, 16),
        "panel": (16, 20, 30, 240),
        "accent": (255, 107, 0),
        "accent_soft": (255, 107, 0, 48),
        "glow": (255, 107, 0, 80),
        "badges": [
            "GÜNÜN ÜCRETSİZ AI ARACI",
            "İŞİNİ 10X HIZLANDIR",
            "LİNK PROFİLDEKİ TELEGRAM'DA"
        ],
        "window_prefix": "ai-kisayol.app / kesfet • "
    },
    "ogle": {
        "bg": (8, 12, 22),
        "panel": (15, 22, 38, 240),
        "accent": (245, 176, 65),
        "accent_soft": (245, 176, 65, 48),
        "glow": (245, 176, 65, 75),
        "badges": [
            "KOPYALA & YAPIŞTIR KOMUT",
            "BU ŞABLONU DENEMELİSİN",
            "TAM METİN TELEGRAM'DA"
        ],
        "window_prefix": "prompt-studio.ai / sablon • "
    },
    "aksam": {
        "bg": (11, 9, 15),
        "panel": (20, 17, 28, 240),
        "accent": (255, 69, 58),
        "accent_soft": (255, 69, 58, 48),
        "glow": (255, 69, 58, 80),
        "badges": [
            "ÜCRETSİZ YAPAY ZEKA",
            "SINIRSIZ KULLANIM REHBERİ",
            "DOĞRUDAN LİNK TELEGRAM'DA"
        ],
        "window_prefix": "viral-ai.tools / kesfet • "
    }
}

def tr_upper(text: str) -> str:
    """Türkçe karakterleri (i -> İ, ı -> I) bozmadan büyük harfe çevirir."""
    return text.replace("i", "İ").replace("ı", "I").upper()

def strip_unsupported_chars(text: str) -> str:
    """PIL fontlarında kutucuk (▯) çıkaran emojileri temizler."""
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

def create_studio_canvas(width: int, height: int, theme: dict) -> Image.Image:
    base = Image.new("RGBA", (width, height), (*theme["bg"], 255))

    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([width - 520, -200, width + 320, 620], fill=theme["glow"])
    gdraw.ellipse([-280, height - 520, 440, height + 220], fill=theme["glow"])
    glow = glow.filter(ImageFilter.GaussianBlur(140))
    base = Image.alpha_composite(base, glow)

    dots = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(dots)
    for x in range(48, width, 54):
        for y in range(48, height, 54):
            ddraw.ellipse([x - 1, y - 1, x + 1, y + 1], fill=(255, 255, 255, 22))
    base = Image.alpha_composite(base, dots)
    return base

def draw_vector_bolt(draw: ImageDraw.Draw, x: int, y: int, size: int, color: tuple):
    """Font bağımsız, kutucuk (▯) hatası yapmayan vektörel şimşek ikonu çizer."""
    pts = [
        (x + int(size * 0.55), y),
        (x + int(size * 0.15), y + int(size * 0.55)),
        (x + int(size * 0.48), y + int(size * 0.55)),
        (x + int(size * 0.35), y + size),
        (x + int(size * 0.85), y + int(size * 0.42)),
        (x + int(size * 0.50), y + int(size * 0.42)),
    ]
    draw.polygon(pts, fill=color)

def draw_pro_preview_card(draw: ImageDraw.Draw, step_num: int, accent: tuple, width: int, y_top: int, tool_name: str):
    """Alt boşluğu dolduran modern stüdyo arayüz / durum kartı."""
    box_x1, box_x2 = 96, width - 96
    box_y2 = y_top + 145
    draw.rounded_rectangle(
        [box_x1, y_top, box_x2, box_y2],
        radius=22,
        fill=(12, 14, 21),
        outline=(255, 255, 255, 42),
        width=2
    )

    font_title = load_font(25, bold=True)
    font_sub = load_font(21, bold=False)
    font_tag = load_font(19, bold=True)

    # Sağ üst durum etiketi
    tag_text = "ADIM " + str(step_num) + " / 3"
    draw.rounded_rectangle([box_x2 - 148, y_top + 20, box_x2 - 22, y_top + 54], radius=10, fill=(*accent, 45))
    draw.text((box_x2 - 130, y_top + 26), tag_text, fill=accent, font=font_tag)

    draw_vector_bolt(draw, box_x1 + 24, y_top + 22, 28, accent)

    if step_num == 1:
        draw.text((box_x1 + 60, y_top + 23), strip_unsupported_chars(tool_name) + " • Ücretsiz Erişim", fill=(242, 244, 250), font=font_title)
        draw.text((box_x1 + 26, y_top + 74), "Kurulum gerekmez • Tarayıcıdan saniyeler içinde başlar", fill=(155, 162, 178), font=font_sub)
    elif step_num == 2:
        draw.text((box_x1 + 60, y_top + 23), "Sistem Hazır • Otomatik İşlem Aktif", fill=accent, font=font_title)
        bar_x1, bar_x2 = box_x1 + 26, box_x2 - 26
        draw.rounded_rectangle([bar_x1, y_top + 82, bar_x2, y_top + 104], radius=11, fill=(38, 42, 56))
        draw.rounded_rectangle([bar_x1, y_top + 82, bar_x2, y_top + 104], radius=11, fill=accent)
    else:
        draw.text((box_x1 + 60, y_top + 23), "Doğrudan Bağlantı: t.me/aikisayol", fill=accent, font=font_title)
        draw.text((box_x1 + 26, y_top + 74), "Profildeki Telegram kanalından tek tıkla ulaşabilirsin", fill=(195, 202, 218), font=font_sub)

def render_karaoke_reels_frame(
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
    canvas = create_studio_canvas(width, height, theme)
    accent = theme["accent"]

    # Ana Cam Panel
    panel = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(panel)
    pdraw.rounded_rectangle([58, 210, width - 58, 1610], radius=42, fill=theme["panel"], outline=(255, 255, 255, 48), width=2)
    pdraw.rounded_rectangle([58, 210, width - 58, 286], radius=42, fill=(255, 255, 255, 16))
    canvas = Image.alpha_composite(canvas, panel)

    draw = ImageDraw.Draw(canvas)

    # Üst İlerleme Çubukları
    seg_gap = 18
    seg_w = (width - 156 - (seg_gap * (total_steps - 1))) // total_steps
    for s in range(total_steps):
        sx = 78 + s * (seg_w + seg_gap)
        fill_col = accent if s < step_num else (52, 56, 70)
        draw.rounded_rectangle([sx, 162, sx + seg_w, 176], radius=7, fill=fill_col)

    # Pencere Kontrol Noktaları
    dot_colors = [(255, 95, 86), (255, 189, 46), (39, 201, 63)]
    for d_i, d_col in enumerate(dot_colors):
        cx = 102 + d_i * 26
        draw.ellipse([cx - 7, 241, cx + 7, 255], fill=d_col)

    clean_tool = strip_unsupported_chars(tool_name)
    font_url = load_font(22, bold=True)
    slug = clean_tool.lower().replace(" ", "-")
    draw.text((202, 235), theme["window_prefix"] + slug, fill=(175, 182, 198), font=font_url)

    # Rozet (Metin genişliğine göre dinamik hesaplanır, asla taşmaz)
    clean_badge = tr_upper(strip_unsupported_chars(badge))
    font_badge = load_font(27, bold=True)
    badge_bbox = draw.textbbox((0, 0), clean_badge, font=font_badge)
    badge_w = (badge_bbox[2] - badge_bbox[0]) + 56
    draw.rounded_rectangle([96, 316, 96 + badge_w, 380], radius=14, fill=accent)
    draw.text((124, 332), clean_badge, fill=(12, 12, 16), font=font_badge)

    # Araç Başlığı + Vektörel İkon
    draw_vector_bolt(draw, 98, 412, 32, accent)
    font_tool = load_font(31, bold=True)
    draw.text((138, 412), tr_upper(clean_tool), fill=accent, font=font_tool)

    # Dinamik Karaoke Metin Blokları (Kutu yüksekliği satır sayısına göre otomatik hesaplanır -> TAŞMA SIFIR)
    font_active = load_font(62, bold=True)
    font_inactive = load_font(52, bold=True)

    cur_y = 490
    for c_idx, chunk in enumerate(chunks):
        is_active = (c_idx == active_chunk_idx)
        clean_chunk = tr_upper(strip_unsupported_chars(chunk))
        wrapped = textwrap.fill(clean_chunk, width=18 if is_active else 21)
        fnt = font_active if is_active else font_inactive

        # Çok satırlı metnin gerçek piksel yüksekliğini ölç
        bbox = draw.multiline_textbbox((0, 0), wrapped, font=fnt, spacing=18)
        text_h = bbox[3] - bbox[1]
        pad_v = 24 if is_active else 10
        block_h = text_h + (pad_v * 2)

        if is_active:
            draw.rounded_rectangle(
                [92, cur_y, width - 92, cur_y + block_h],
                radius=24,
                fill=accent,
                outline=(255, 255, 255, 90),
                width=2
            )
            # Metni kutunun tam dikey ortasına yerleştir
            draw.multiline_text((120, cur_y + pad_v - 4), wrapped, fill=(255, 255, 255), font=fnt, spacing=18)
        else:
            draw.multiline_text((120, cur_y + pad_v), wrapped, fill=(142, 150, 170), font=fnt, spacing=16)

        cur_y += block_h + 18

    # Orta-Alt Önizleme Kartı
    draw_pro_preview_card(draw, step_num, accent, width, y_top=1245, tool_name=clean_tool)

    # Alt Kapanış ve Telegram Yönlendirmesi (Kutucuk hatası yok)
    font_cta = load_font(29, bold=True)
    font_brand = load_font(24, bold=True)
    draw.line([(96, 1425), (width - 96, 1425)], fill=(255, 255, 255, 38), width=2)
    draw_vector_bolt(draw, 96, 1456, 30, accent)
    draw.text((134, 1456), "DOĞRUDAN LİNK PROFİLDEKİ TELEGRAM'DA!", fill=accent, font=font_cta)
    draw.text((96, 1514), "@aikisayol.ai  •  Kaybolmaması için Kaydet & Paylaş", fill=(188, 195, 212), font=font_brand)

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
            render_karaoke_reels_frame(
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

    print("Instagram Reels başarıyla yayınlandı!")

if __name__ == "__main__":
    print("Bot başlatıldı (100% Otomatik Pro Reels Modu) -> Slot:", slot, "Mod:", mode)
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
        print(slot.upper() + " Pro Reels hazırlandı: " + topic_title)

    elif mode == "publish_ig":
        if os.path.exists("reels_post.mp4"):
            publish_reels_to_instagram()
        else:
            print("Yayınlanacak reels_post.mp4 dosyası bulunamadı.")
