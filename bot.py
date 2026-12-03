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
from PIL import Image, ImageDraw, ImageFont, ImageFilter

if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS

from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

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

# Botun otomatik indirip kullanacağı telifsiz (CC0 / Public Domain) enerjik elektronik & beat müzik havuzu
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
        requests.post(url, json={
            "chat_id": ADMIN_CHAT_ID,
            "text": message,
            "parse_mode": "HTML"
        }, timeout=20)
    except Exception as e:
        print(f"Yönetici uyarısı gönderilemedi: {e}")

def pop_from_queue(slot_name: str) -> dict:
    if not os.path.exists(QUEUE_FILE):
        send_admin_alert("⚠️ <b>AI Kısayol Bot Uyarısı:</b> <code>kuyruk.json</code> dosyası bulunamadı!")
        raise RuntimeError(f"HATA: '{QUEUE_FILE}' dosyası bulunamadı!")

    with open(QUEUE_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    items = data.get(slot_name, [])
    if not items:
        send_admin_alert(f"🚨 <b>Kuyruk Boşaldı!</b>\n\n<b>{slot_name.upper()}</b> yayını için içerik kalmadı. Yeni 7 günlük <code>kuyruk.json</code> paketini yükle.")
        raise RuntimeError(f"UYARI: '{slot_name}' kuyruğu boşaldı!")

    item = items.pop(0)
    data[slot_name] = items

    with open(QUEUE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    remaining = len(items)
    print(f"Kuyruktan içerik alındı -> Slot: {slot_name}, Konu: {item.get('topic')}, Kalan: {remaining}")

    if remaining == 1:
        send_admin_alert(
            f"⏳ <b>Son 1 Gün Kaldı!</b>\n\n"
            f"<b>{slot_name.upper()}</b> kuyruğunda yalnızca <b>1 adet</b> içerik kaldı. Yarın akşama kadar yeni 7 günlük paketi iste."
        )
    elif remaining == 0:
        send_admin_alert(
            f"🏁 <b>Kuyruk Sıfırlandı!</b>\n\n"
            f"<b>{slot_name.upper()}</b> kuyruğundaki son içerik yayınlandı. Yeni <code>kuyruk.json</code> paketini yükle."
        )

    return item

def save_to_history(topic_summary: str):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(topic_summary.strip() + "\n")

def create_studio_canvas(width: int, height: int, theme: dict) -> Image.Image:
    base = Image.new("RGBA", (width, height), (*theme["bg"], 255))

    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([width - 540, -220, width + 320, 640], fill=theme["glow"])
    gdraw.ellipse([-280, height - 520, 440, height + 220], fill=theme["glow"])
    glow = glow.filter(ImageFilter.GaussianBlur(140))
    base = Image.alpha_composite(base, glow)

    dots = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(dots)
    for x in range(48, width, 54):
        for y in range(48, height, 54):
            ddraw.ellipse([x - 1, y - 1, x + 1, y + 1], fill=(255, 255, 255, 24))
    base = Image.alpha_composite(base, dots)
    return base

def draw_ui_simulation_widget(draw: ImageDraw.Draw, step_num: int, accent: tuple, width: int, y_top: int, tool_name: str):
    box_x1, box_x2 = 100, width - 100
    box_y2 = y_top + 115
    draw.rounded_rectangle([box_x1, y_top, box_x2, box_y2], radius=20, fill=(12, 14, 20), outline=(255, 255, 255, 40), width=2)

    font_ui = load_font(24, bold=True)
    font_sub_ui = load_font(20, bold=False)

    if step_num == 1:
        draw.text((box_x1 + 26, y_top + 20), f"⚡  Araç:  {tool_name} (Ücretsiz Plan)", fill=(235, 238, 245), font=font_ui)
        draw.text((box_x1 + 26, y_top + 62), "Durum: Kurulum gerektirmez • Tarayıcıdan anında açılır", fill=(150, 156, 170), font=font_sub_ui)
    elif step_num == 2:
        draw.text((box_x1 + 26, y_top + 18), f"🚀  {tool_name} Çalışıyor...  %100 Tamamlandı", fill=accent, font=font_ui)
        bar_bg_x1, bar_bg_x2 = box_x1 + 26, box_x2 - 26
        draw.rounded_rectangle([bar_bg_x1, y_top + 64, bar_bg_x2, y_top + 84], radius=10, fill=(40, 44, 58))
        draw.rounded_rectangle([bar_bg_x1, y_top + 64, bar_bg_x2, y_top + 84], radius=10, fill=accent)
    else:
        draw.text((box_x1 + 26, y_top + 20), "📲  DOĞRUDAN LİNK:  t.me/aikisayol", fill=accent, font=font_ui)
        draw.text((box_x1 + 26, y_top + 62), "Profildeki Telegram kanalından tek tıkla ulaşabilirsin", fill=(195, 202, 218), font=font_sub_ui)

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

    panel = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(panel)
    pdraw.rounded_rectangle([62, 225, width - 62, 1540], radius=40, fill=theme["panel"], outline=(255, 255, 255, 45), width=2)
    pdraw.rounded_rectangle([62, 225, width - 62, 295], radius=40, fill=(255, 255, 255, 16))
    canvas = Image.alpha_composite(canvas, panel)

    draw = ImageDraw.Draw(canvas)

    seg_gap = 16
    seg_w = (width - 160 - (seg_gap * (total_steps - 1))) // total_steps
    for s in range(total_steps):
        sx = 80 + s * (seg_w + seg_gap)
        fill_col = accent if s < step_num else (55, 58, 72)
        draw.rounded_rectangle([sx, 172, sx + seg_w, 186], radius=7, fill=fill_col)

    dot_colors = [(255, 95, 86), (255, 189, 46), (39, 201, 63)]
    for d_i, d_col in enumerate(dot_colors):
        cx = 104 + d_i * 26
        draw.ellipse([cx - 7, 253, cx + 7, 267], fill=d_col)

    font_url = load_font(22, bold=True)
    slug = tool_name.lower().replace(" ", "-")
    draw.text((205, 247), f"{theme['window_prefix']}{slug}", fill=(175, 182, 198), font=font_url)

    font_badge = load_font(28, bold=True)
    badge_w = max(380, len(badge) * 19 + 56)
    draw.rounded_rectangle([100, 326, 100 + badge_w, 388], radius=14, fill=accent)
    draw.text((126, 341), badge, fill=(12, 12, 16), font=font_badge)

    font_tool = load_font(30, bold=True)
    draw.text((104, 416), f"⚡ {tool_name.upper()}", fill=accent, font=font_tool)

    font_active = load_font(66, bold=True)
    font_inactive = load_font(54, bold=True)

    cur_y = 490
    for c_idx, chunk in enumerate(chunks):
        is_active = (c_idx == active_chunk_idx)
        wrapped = textwrap.fill(chunk.upper(), width=18 if is_active else 22)
        fnt = font_active if is_active else font_inactive
        bbox = draw.multiline_textbbox((0, 0), wrapped, font=fnt, spacing=16)
        block_h = (bbox[3] - bbox[1]) + 26

        if is_active:
            draw.rounded_rectangle([94, cur_y - 10, width - 94, cur_y + block_h - 4], radius=22, fill=(*accent, 42), outline=accent, width=3)
            draw.multiline_text((118, cur_y + 4), wrapped, fill=(255, 255, 255), font=fnt, spacing=16)
        else:
            draw.multiline_text((118, cur_y + 4), wrapped, fill=(135, 142, 160), font=fnt, spacing=14)

        cur_y += block_h + 16

    draw_ui_simulation_widget(draw, step_num, accent, width, y_top=1215, tool_name=tool_name)

    font_cta = load_font(30, bold=True)
    font_brand = load_font(25, bold=True)
    draw.line([(100, 1365), (width - 100, 1365)], fill=(255, 255, 255, 35), width=2)
    draw.text((100, 1398), "🔗 DOĞRUDAN LİNK PROFİLDEKİ TELEGRAM'DA!", fill=accent, font=font_cta)
    draw.text((100, 1452), "@aikisayol.ai  •  Kaybolmaması için KAYDET 🔖", fill=(185, 192, 208), font=font_brand)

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
    """Harici müdahale olmadan internetten otomatik farklı elektronik/beat müzik indirir; erişim olmazsa dahili ritmi üretir."""
    candidates = AUTO_MUSIC_URLS[:]
    random.shuffle(candidates)
    headers = {"User-Agent": "AIKisayolBot/1.0 (https://t.me/aikisayol)"}

    for url in candidates:
        try:
            print(f"Otomatik fon müziği indiriliyor: {url.split('/')[-1]}")
            r = requests.get(url, headers=headers, timeout=20)
            if r.ok and len(r.content) > 50000:
                with open("auto_track.mp3", "wb") as f:
                    f.write(r.content)
                clip = AudioFileClip("auto_track.mp3")
                # Şarkının en enerjik kısmı olan 15. saniyeden itibaren kesit al
                start_offset = 15.0 if clip.duration > (duration_sec + 16.0) else 0.0
                if clip.duration >= duration_sec + start_offset:
                    sub = clip.subclip(start_offset, start_offset + duration_sec)
                else:
                    sub = clip.audio_loop(duration=duration_sec)
                print("Gerçek fon müziği otomatik olarak seçildi ve videoya eklendi!")
                return sub.volumex(0.65)
        except Exception as e:
            print(f"Müzik indirme denemesi atlandı ({e})")

    # Yedek: Dış bağlantı kurulamazsa dahili derin bass + geçiş efekti üret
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

def create_autonomous_music_reels_video(scenes: list, output_video: str, tool_name: str, slot_name: str):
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
            f"{topic}: {item['hook']}",
            item["solution"],
            f"{topic} aracının doğrudan linki profildeki Telegram kanalımızda!"
        ]
        cap = item.get("reels_cap", f"{topic} ile işlerini 10 kat hızlandır!")
    elif "s1" in item and "s2" in item:
        scenes = [
            item["s1"],
            item["s2"],
            f"{topic} aracının doğrudan linki profildeki Telegram kanalımızda!"
        ]
        cap = item.get("reels_cap") or item.get("ig_cap") or f"{topic} ile işlerini hızlandır!"
    else:
        s1 = item.get("ig_title", f"{topic} ile tanış!")
        s2 = item.get("ig_summary", "İşini 10 kat hızlandıran ücretsiz yapay zeka aracı.")
        s3 = f"{topic} aracının doğrudan linki profildeki Telegram kanalımızda!"
        scenes = [s1, s2, s3]
        cap = f"⚡ {topic} — {s1}\n\n{s2}"

    return scenes, cap, topic

def send_telegram_message(text: str):
    base = "https://" + "api.telegram.org"
    url = f"{base}/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHANNEL_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }
    res = requests.post(url, json=payload, timeout=30)
    if not res.ok:
        payload.pop("parse_mode")
        res = requests.post(url, json=payload, timeout=30)
    res.raise_for_status()

def wait_for_media_ready(creation_id: str, max_attempts: int = 18):
    graph_base = "https://" + "graph.facebook.com"
    status_url = f"{graph_base}/v21.0/{creation_id}"
    for i in range(max_attempts):
        r = requests.get(status_url, params={
            "fields": "status_code,status",
            "access_token": IG_ACCESS_TOKEN
        }, timeout=30)
        if r.ok:
            data = r.json()
            status = data.get("status_code")
            print(f"Medya işleme durumu ({i + 1}/{max_attempts}): {status}")
            if status == "FINISHED":
                return True
            if status == "ERROR":
                print(f"Instagram medya işleme hatası: {data}")
                return False
        time.sleep(10)
    return False

def publish_reels_to_instagram():
    if not IG_USER_ID or not IG_ACCESS_TOKEN:
        print("HATA: IG_USER_ID veya IG_ACCESS_TOKEN eksik!")
        return

    with open("ig_caption.txt", "r", encoding="utf-8") as f:
        caption = f.read().strip()

    graph_base = "https://" + "graph.facebook.com"
    raw_base = "https://" + "raw.githubusercontent.com"
    create_url = f"{graph_base}/v21.0/{IG_USER_ID}/media"
    ts = int(time.time())

    video_url = f"{raw_base}/{GITHUB_REPO}/main/reels_post.mp4?v={ts}"
    print(f"Reels Video URL: {video_url}")
    payload = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption,
        "share_to_feed": "true",
        "access_token": IG_ACCESS_TOKEN
    }

    r1 = requests.post(create_url, data=payload, timeout=30)
    if not r1.ok:
        print(f"INSTAGRAM REELS KONTEYNER HATASI ({r1.status_code}): {r1.text}")
        return
    creation_id = r1.json()["id"]

    if not wait_for_media_ready(creation_id):
        print("Reels zaman aşımına uğradı veya işlenemedi.")
        return

    publish_url = f"{graph_base}/v21.0/{IG_USER_ID}/media_publish"
    r2 = requests.post(publish_url, data={
        "creation_id": creation_id,
        "access_token": IG_ACCESS_TOKEN
    }, timeout=30)
    if not r2.ok:
        print(f"INSTAGRAM REELS YAYINLAMA HATASI ({r2.status_code}): {r2.text}")
        return

    print("Instagram 100% Otonom Müzikli Pro Reels başarıyla yayınlandı!")

if __name__ == "__main__":
    print(f"Bot başlatıldı (100% Otonom Müzikli Reels Modu) -> Slot: {slot}, Mod: {mode}")
    if mode == "prepare":
        item = pop_from_queue(slot)
        topic_title = item.get("topic", f"{slot}_yayini")

        send_telegram_message(item["tg_text"])
        save_to_history(topic_title)

        scenes, base_cap, tool_label = extract_direct_reels_data(item)
        create_autonomous_music_reels_video(scenes, "reels_post.mp4", tool_name=tool_label, slot_name=slot)

        full_caption = (
            f"⚡ {tool_label} — {base_cap}\n\n"
            f"🔗 Aracın doğrudan tıklanabilir linki ve hazır komut şablonu profildeki Telegram kanalımızda (t.me/aikisayol)! 📲\n"
            f"🔖 Daha sonra kullanmak için sağ alttan kaydetmeyi unutma.\n"
            f"💬 Sen de en sevdiğin yapay zeka aracını yoruma yaz! 👇\n\n"
            f"#yapayzeka #ai #teknoloji #reels #verimlilik #ücretsiz"
        )
        with open("ig_caption.txt", "w", encoding="utf-8") as f:
            f.write(full_caption)
        print(f"{slot.upper()} Otonom Müzikli Reels hazırlandı: {topic_title}")

    elif mode == "publish_ig":
        if os.path.exists("reels_post.mp4"):
            publish_reels_to_instagram()
        else:
            print("Yayınlanacak reels_post.mp4 dosyası bulunamadı.")
