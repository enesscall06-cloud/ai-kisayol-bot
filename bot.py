import os
import sys
import json
import math
import time
import wave
import struct
import asyncio
import textwrap
import requests
import edge_tts
from PIL import Image, ImageDraw, ImageFont, ImageFilter

if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS

from moviepy.editor import ImageClip, AudioFileClip, CompositeAudioClip, concatenate_videoclips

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

slot = sys.argv[1] if len(sys.argv) > 1 else "sabah"
mode = sys.argv[2] if len(sys.argv) > 2 else "prepare"

QUEUE_FILE = "kuyruk.json"
HISTORY_FILE = "gecmis.txt"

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
        print(f"ADMIN_CHAT_ID tanımlı değil, uyarı sadece loga yazıldı: {message}")
        return
    base = "https://" + "api.telegram.org"
    url = f"{base}/bot{BOT_TOKEN}/sendMessage"
    try:
        requests.post(url, json={
            "chat_id": ADMIN_CHAT_ID,
            "text": message,
            "parse_mode": "HTML"
        }, timeout=20)
        print("Yöneticiye Telegram uyarı mesajı gönderildi.")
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
        send_admin_alert(f"🚨 <b>Kuyruk Boşaldı!</b>\n\n<b>{slot_name.upper()}</b> yayını için içerik kalmadı. Yeni 7 günlük <code>kuyruk.json</code> paketini yüklemelisin.")
        raise RuntimeError(f"UYARI: '{slot_name}' kuyruğu boşaldı! Yeni içerik paketi eklenmeli.")

    item = items.pop(0)
    data[slot_name] = items

    with open(QUEUE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    remaining = len(items)
    print(f"Kuyruktan içerik alındı -> Slot: {slot_name}, Konu: {item.get('topic')}, Kalan adet: {remaining}")

    if remaining == 1:
        send_admin_alert(
            f"⏳ <b>Son 1 Gün Kaldı!</b>\n\n"
            f"<b>{slot_name.upper()}</b> kuyruğunda yalnızca <b>1 adet</b> hazır içerik kaldı.\n"
            f"Yayınların kesilmemesi için yarın akşama kadar yeni 7 günlük <code>kuyruk.json</code> paketini hazırlayıp yapıştır."
        )
    elif remaining == 0:
        send_admin_alert(
            f"🏁 <b>Kuyruktaki Son İçerik Yayınlandı!</b>\n\n"
            f"<b>{slot_name.upper()}</b> kuyruğu şu an sıfırlandı. Bir sonraki {slot_name} saatinden önce yeni <code>kuyruk.json</code> paketini yükle."
        )

    return item

def save_to_history(topic_summary: str):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(topic_summary.strip() + "\n")

def create_studio_canvas(width: int, height: int) -> Image.Image:
    # Derin karbon arka plan + üst sağdan vuran turuncu stüdyo ışığı + nokta matrisi
    base = Image.new("RGBA", (width, height), (11, 12, 16, 255))

    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([width - 520, -240, width + 320, 600], fill=(255, 107, 0, 65))
    gdraw.ellipse([-260, height - 480, 420, height + 200], fill=(255, 107, 0, 32))
    glow = glow.filter(ImageFilter.GaussianBlur(130))
    base = Image.alpha_composite(base, glow)

    dots = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(dots)
    for x in range(48, width, 56):
        for y in range(48, height, 56):
            ddraw.ellipse([x - 1, y - 1, x + 1, y + 1], fill=(255, 255, 255, 22))
    base = Image.alpha_composite(base, dots)
    return base

def draw_highlighted_title(draw: ImageDraw.Draw, x: int, y: int, text: str, font: ImageFont.FreeTypeFont, max_chars: int = 18, line_spacing: int = 18):
    # İlk ve son vurucu kelimeleri beyaz, orta/kritik kelimeleri turuncu renklendirerek dikkat çeker
    lines = textwrap.wrap(text.upper(), width=max_chars)
    cur_y = y
    for line_idx, line in enumerate(lines):
        words = line.split(" ")
        cur_x = x
        for w_idx, word in enumerate(words):
            is_accent = (line_idx == 1) or (len(lines) == 1 and w_idx == len(words) - 1) or any(k in word for k in ["AI", "ÜCRETSİZ", "SANİYE", "DAKİKA", "PROMPT", "KOMUT", "10", "30", "100", "80/20"])
            color = (255, 115, 15) if is_accent else (255, 255, 255)
            draw.text((cur_x, cur_y), word + " ", fill=color, font=font)
            bbox = draw.textbbox((0, 0), word + " ", font=font)
            cur_x += (bbox[2] - bbox[0])
        bbox_line = draw.textbbox((0, 0), "Ag", font=font)
        cur_y += (bbox_line[3] - bbox_line[1]) + line_spacing
    return cur_y

def create_instagram_card(title: str, summary: str, output_path: str = "ig_post.jpg", badge_text: str = "AI KISAYOL", page_indicator: str = "", tool_tag: str = ""):
    width, height = 1080, 1350
    canvas = create_studio_canvas(width, height)

    # Cam efektli (Glassmorphism) ana içerik paneli
    panel = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(panel)
    pdraw.rounded_rectangle([54, 64, width - 54, height - 64], radius=38, fill=(22, 24, 32, 215), outline=(255, 255, 255, 38), width=2)
    # Üst vurgu şeridi
    pdraw.rounded_rectangle([54, 64, width - 54, 76], radius=6, fill=(255, 107, 0, 255))
    canvas = Image.alpha_composite(canvas, panel)

    draw = ImageDraw.Draw(canvas)

    font_brand = load_font(26, bold=True)
    font_badge = load_font(26, bold=True)
    font_title = load_font(68, bold=True)
    font_body = load_font(40, bold=False)
    font_cta = load_font(30, bold=True)
    font_small = load_font(24, bold=True)

    # Üst Bar: Sol tarafta kategori rozeti, sağ tarafta @aikisayol.ai & sayfa numarası
    badge_w = max(290, len(badge_text) * 20 + 60)
    draw.rounded_rectangle([96, 118, 96 + badge_w, 174], radius=14, fill=(255, 107, 0))
    draw.text((122, 131), badge_text, fill=(12, 12, 16), font=font_badge)

    right_label = page_indicator if page_indicator else "@aikisayol.ai"
    r_bbox = draw.textbbox((0, 0), right_label, font=font_brand)
    r_w = r_bbox[2] - r_bbox[0]
    draw.rounded_rectangle([width - 116 - r_w - 36, 118, width - 96, 174], radius=14, fill=(36, 39, 50), outline=(255, 107, 0), width=2)
    draw.text((width - 116 - r_w - 18, 131), right_label, fill=(255, 255, 255), font=font_brand)

    # Opsiyonel Araç Etiketi (Örn: ÜCRETSİZ ARAÇ • NOTEBOOKLM)
    title_start_y = 235
    if tool_tag:
        draw.text((98, 212), f"⚡ {tool_tag.upper()}", fill=(255, 145, 65), font=font_small)
        title_start_y = 262

    # Vurgulu Çift Renkli Büyük Başlık
    after_title_y = draw_highlighted_title(draw, 96, title_start_y, title, font_title, max_chars=17, line_spacing=18)

    # Ayırıcı ince çizgi
    div_y = max(after_title_y + 24, 590)
    draw.line([(96, div_y), (width - 96, div_y)], fill=(255, 255, 255, 35), width=2)

    # Açıklama / Komut Alanı
    body_y = div_y + 36
    if summary.startswith('"') and summary.endswith('"'):
        # Prompt kutusu görünümü
        wrapped_prompt = textwrap.fill(summary, width=32)
        p_bbox = draw.multiline_textbbox((0, 0), wrapped_prompt, font=font_body, spacing=16)
        box_h = (p_bbox[3] - p_bbox[1]) + 56
        draw.rounded_rectangle([96, body_y, width - 96, body_y + box_h], radius=22, fill=(14, 15, 20), outline=(255, 107, 0), width=2)
        draw.multiline_text((124, body_y + 26), wrapped_prompt, fill=(240, 242, 248), font=font_body, spacing=16)
    else:
        wrapped_sum = textwrap.fill(summary, width=33)
        draw.multiline_text((96, body_y), wrapped_sum, fill=(218, 222, 232), font=font_body, spacing=18)

    # Alt CTA Aksiyon Kutusu
    cta_top = height - 218
    draw.rounded_rectangle([96, cta_top, width - 96, cta_top + 104], radius=22, fill=(255, 107, 0, 28), outline=(255, 107, 0), width=3)

    if page_indicator and not page_indicator.startswith("4"):
        cta_main = "DEVAMI İÇİN SOLA KAYDIR  ➔"
        cta_sub = "Kaydet • Arkadaşına Gönder • @aikisayol.ai"
    else:
        cta_main = "YORUMA 'AI' YAZ ➔ LİNK DM'DEN GELSİN"
        cta_sub = "Kaybolmaması için sağ alttan KAYDET 🔖"

    draw.text((128, cta_top + 18), cta_main, fill=(255, 125, 25), font=font_cta)
    draw.text((128, cta_top + 60), cta_sub, fill=(195, 200, 212), font=font_small)

    canvas.convert("RGB").save(output_path, "JPEG", quality=95)

def create_carousel_slides(s1_title: str, s2_problem: str, s3_prompt: str, topic_name: str = "PROMPT REHBERİ"):
    create_instagram_card(
        title=s1_title,
        summary="İşini 10 kat hızlandıracak kopyala-yapıştır yapay zeka komutu bu seride. Kaydetmeyi unutma!",
        output_path="carousel_1.jpg",
        badge_text="PROMPT REHBERİ",
        page_indicator="1/4",
        tool_tag=topic_name
    )
    create_instagram_card(
        title="BU KOMUT NE İŞE YARAR?",
        summary=s2_problem,
        output_path="carousel_2.jpg",
        badge_text="ADIM 1 • ÇÖZÜM",
        page_indicator="2/4",
        tool_tag="NEDEN KULLANMALISIN?"
    )
    create_instagram_card(
        title="KOPYALA & YAPIŞTIR",
        summary=f'"{s3_prompt}"',
        output_path="carousel_3.jpg",
        badge_text="ADIM 2 • HAZIR KOMUT",
        page_indicator="3/4",
        tool_tag="CHATGPT • CLAUDE • GEMINI"
    )
    create_instagram_card(
        title="TAM ŞABLONU HEMEN AL",
        summary="Bu komutun tam metnini DM'den anında göndermem için yoruma AI yaz! Tüm ücretsiz araç arşivi profildeki Telegram kanalımızda.",
        output_path="carousel_4.jpg",
        badge_text="AI KISAYOL",
        page_indicator="4/4",
        tool_tag="@AIKISAYOL.AI"
    )

def generate_ambient_beat(duration_sec: float, wav_path: str = "bg_music.wav"):
    sample_rate = 22050
    total_samples = int(duration_sec * sample_rate)
    with wave.open(wav_path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(total_samples):
            t = i / sample_rate
            beat_env = math.exp(-4.5 * (t % 0.5))
            bass = math.sin(2 * math.pi * 65.41 * t) * 0.45 * beat_env
            pad = math.sin(2 * math.pi * 130.81 * t) * 0.25 + math.sin(2 * math.pi * 196.00 * t) * 0.15
            val = int(max(-32767, min(32767, (bass + pad) * 32767 * 0.14)))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(frames)

async def generate_tts_audio(text: str, output_mp3: str):
    communicate = edge_tts.Communicate(text, "tr-TR-AhmetNeural", rate="+14%")
    await communicate.save(output_mp3)

def render_reels_frame(badge: str, main_text: str, step_num: int, total_steps: int, img_path: str, tool_name: str = ""):
    width, height = 1080, 1920
    canvas = create_studio_canvas(width, height)

    # Reels Merkez Kartı (Instagram arayüzü butonlarıyla çakışmayan güvenli bölge)
    panel = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(panel)
    pdraw.rounded_rectangle([64, 240, width - 64, 1520], radius=42, fill=(20, 22, 30, 225), outline=(255, 255, 255, 42), width=2)
    canvas = Image.alpha_composite(canvas, panel)

    draw = ImageDraw.Draw(canvas)

    font_badge = load_font(30, bold=True)
    font_main = load_font(68, bold=True)
    font_sub = load_font(32, bold=True)
    font_brand = load_font(28, bold=True)

    # Üst İlerleme Çubuğu (3 Parçalı Story/Reels Bar)
    seg_gap = 16
    seg_w = (width - 160 - (seg_gap * (total_steps - 1))) // total_steps
    for s in range(total_steps):
        sx = 80 + s * (seg_w + seg_gap)
        fill_col = (255, 107, 0) if s < step_num else (55, 58, 72)
        draw.rounded_rectangle([sx, 175, sx + seg_w, 189], radius=7, fill=fill_col)

    # Sahne Rozeti
    badge_w = max(360, len(badge) * 21 + 60)
    draw.rounded_rectangle([104, 295, 104 + badge_w, 362], radius=16, fill=(255, 107, 0))
    draw.text((130, 311), badge, fill=(12, 12, 16), font=font_badge)

    if tool_name:
        draw.text((108, 405), f"⚡ {tool_name.upper()}", fill=(255, 150, 70), font=font_brand)

    # Ana Sahne Metni (Vurgulu)
    draw_highlighted_title(draw, 104, 480, main_text, font_main, max_chars=17, line_spacing=22)

    # Kart İçi Alt Bilgi
    draw.line([(104, 1340), (width - 104, 1340)], fill=(255, 255, 255, 35), width=2)
    draw.text((104, 1375), "💬 YORUMA 'AI' YAZ ➔ LİNK DM'DE", fill=(255, 125, 25), font=font_sub)
    draw.text((104, 1430), "@aikisayol.ai  •  Günlük Ücretsiz AI Araçları", fill=(185, 190, 205), font=font_brand)

    canvas.convert("RGB").save(img_path, "JPEG", quality=95)

def create_reels_video(scenes: list, output_video: str = "reels_post.mp4", tool_name: str = ""):
    clips = []
    badges = ["BUNU BİLİYOR MUYDUN? 👀", "İŞTE ÜCRETSİZ ÇÖZÜM ⚡", "LİNK İÇİN YORUMA 'AI' YAZ 👇"]

    for idx, text in enumerate(scenes):
        audio_file = f"scene_{idx}.mp3"
        frame_file = f"scene_{idx}.jpg"
        asyncio.run(generate_tts_audio(text, audio_file))
        render_reels_frame(badges[idx], text, idx + 1, len(scenes), frame_file, tool_name=tool_name)

        audio_clip = AudioFileClip(audio_file)
        dur = audio_clip.duration + 0.35
        img_clip = (
            ImageClip(frame_file)
            .set_duration(dur)
            .resize(lambda t: 1.0 + 0.05 * (t / dur))
            .set_position("center")
            .set_audio(audio_clip)
        )
        clips.append(img_clip)

    video_concat = concatenate_videoclips(clips, method="compose")
    generate_ambient_beat(video_concat.duration, "bg_music.wav")
    bg_audio = AudioFileClip("bg_music.wav").set_duration(video_concat.duration)
    final_audio = CompositeAudioClip([video_concat.audio, bg_audio])
    final_video = video_concat.set_audio(final_audio)

    final_video.write_videofile(output_video, fps=24, codec="libx264", audio_codec="aac", verbose=False, logger=None)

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
        print(f"HTML format uyarısı, düz metin gönderiliyor: {res.text}")
        payload.pop("parse_mode")
        res = requests.post(url, json=payload, timeout=30)
    res.raise_for_status()

def post_first_comment(media_id: str, comment_text: str):
    time.sleep(3)
    graph_base = "https://" + "graph.facebook.com"
    comment_url = f"{graph_base}/v21.0/{media_id}/comments"
    r = requests.post(comment_url, data={
        "message": comment_text,
        "access_token": IG_ACCESS_TOKEN
    }, timeout=30)
    if r.ok:
        print("İlk yönlendirme yorumu başarıyla eklendi!")
    else:
        print(f"İlk yorum eklenemedi: {r.text}")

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

def publish_carousel_to_instagram():
    if not IG_USER_ID or not IG_ACCESS_TOKEN:
        print("HATA: IG_USER_ID veya IG_ACCESS_TOKEN eksik!")
        return

    with open("ig_caption.txt", "r", encoding="utf-8") as f:
        caption = f.read().strip()

    graph_base = "https://" + "graph.facebook.com"
    raw_base = "https://" + "raw.githubusercontent.com"
    create_url = f"{graph_base}/v21.0/{IG_USER_ID}/media"
    ts = int(time.time())
    children_ids = []

    for idx in range(1, 5):
        img_url = f"{raw_base}/{GITHUB_REPO}/main/carousel_{idx}.jpg?v={ts}"
        r_item = requests.post(create_url, data={
            "image_url": img_url,
            "is_carousel_item": "true",
            "access_token": IG_ACCESS_TOKEN
        }, timeout=30)
        if not r_item.ok:
            print(f"KARUSEL ÖĞE {idx} HATASI: {r_item.text}")
            return
        children_ids.append(r_item.json()["id"])
        time.sleep(2)

    r_parent = requests.post(create_url, data={
        "media_type": "CAROUSEL",
        "children": ",".join(children_ids),
        "caption": caption,
        "access_token": IG_ACCESS_TOKEN
    }, timeout=30)
    if not r_parent.ok:
        print(f"KARUSEL KONTEYNER HATASI: {r_parent.text}")
        return
    parent_id = r_parent.json()["id"]

    if not wait_for_media_ready(parent_id, max_attempts=10):
        print("Karusel hazır olmadı.")
        return

    publish_url = f"{graph_base}/v21.0/{IG_USER_ID}/media_publish"
    r_pub = requests.post(publish_url, data={
        "creation_id": parent_id,
        "access_token": IG_ACCESS_TOKEN
    }, timeout=30)
    if not r_pub.ok:
        print(f"KARUSEL YAYINLAMA HATASI: {r_pub.text}")
        return

    published_media_id = r_pub.json().get("id")
    print("Instagram 4'lü Karusel gönderisi başarıyla yayınlandı!")
    if published_media_id:
        post_first_comment(published_media_id, "💬 Komutun tam şablonunu DM'den anında göndermem için yoruma AI yaz! 👇")

def publish_media_to_instagram(media_type: str):
    if not IG_USER_ID or not IG_ACCESS_TOKEN:
        print("HATA: IG_USER_ID veya IG_ACCESS_TOKEN eksik!")
        return

    with open("ig_caption.txt", "r", encoding="utf-8") as f:
        caption = f.read().strip()

    graph_base = "https://" + "graph.facebook.com"
    raw_base = "https://" + "raw.githubusercontent.com"
    create_url = f"{graph_base}/v21.0/{IG_USER_ID}/media"
    ts = int(time.time())

    if media_type == "REELS":
        video_url = f"{raw_base}/{GITHUB_REPO}/main/reels_post.mp4?v={ts}"
        print(f"Reels Video URL: {video_url}")
        payload = {
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "share_to_feed": "true",
            "access_token": IG_ACCESS_TOKEN
        }
    else:
        image_url = f"{raw_base}/{GITHUB_REPO}/main/ig_post.jpg?v={ts}"
        print(f"Post Görsel URL: {image_url}")
        payload = {
            "image_url": image_url,
            "caption": caption,
            "access_token": IG_ACCESS_TOKEN
        }

    r1 = requests.post(create_url, data=payload, timeout=30)
    if not r1.ok:
        print(f"INSTAGRAM KONTEYNER HATASI ({r1.status_code}): {r1.text}")
        return
    creation_id = r1.json()["id"]

    if not wait_for_media_ready(creation_id):
        print("Medya zaman aşımına uğradı veya işlenemedi.")
        return

    publish_url = f"{graph_base}/v21.0/{IG_USER_ID}/media_publish"
    r2 = requests.post(publish_url, data={
        "creation_id": creation_id,
        "access_token": IG_ACCESS_TOKEN
    }, timeout=30)
    if not r2.ok:
        print(f"INSTAGRAM YAYINLAMA HATASI ({r2.status_code}): {r2.text}")
        return

    published_media_id = r2.json().get("id")
    print(f"Instagram {media_type} paylaşımı başarıyla yayınlandı!")
    if published_media_id:
        post_first_comment(published_media_id, "💬 Ücretsiz sitenin doğrudan linkini DM'den anında göndermem için yoruma AI yaz! 👇")

if __name__ == "__main__":
    print(f"Bot başlatıldı (Pro Görsel Motoru) -> Slot: {slot}, Mod: {mode}")
    if mode == "prepare":
        item = pop_from_queue(slot)
        topic_title = item.get("topic", f"{slot}_yayini")

        if slot == "aksam":
            send_telegram_message(item["tg_text"])
            save_to_history(topic_title)
            create_reels_video([item["s1"], item["s2"], item["s3"]], "reels_post.mp4", tool_name=topic_title)

            full_caption = (
                f"{item['reels_cap']}\n\n"
                f"💬 Ücretsiz aracın doğrudan linkini DM'den anında göndermem için yoruma AI yaz! 👇\n"
                f"🔖 Kaybolmaması için sağ alttan kaydetmeyi unutma.\n"
                f"🔗 Tüm araç arşivi profildeki Telegram kanalımızda.\n\n"
                f"#yapayzeka #ai #teknoloji #reels #verimlilik"
            )
            with open("ig_caption.txt", "w", encoding="utf-8") as f:
                f.write(full_caption)
            print(f"Akşam Pro Reels ve Telegram yayını hazırlandı: {topic_title}")

        elif slot == "ogle":
            send_telegram_message(item["tg_text"])
            save_to_history(topic_title)
            create_carousel_slides(item["s1"], item["s2"], item["s3"], topic_name=topic_title)

            full_caption = (
                f"{item['ig_cap']}\n\n"
                f"💬 Tam kopyala-yapıştır komutu DM'den göndermem için yoruma AI yaz! 👇\n"
                f"🔖 Lazım olduğunda kullanmak için sağ alttan kaydet.\n"
                f"🔗 Tüm araç arşivi profildeki Telegram kanalımızda.\n\n"
                f"#yapayzeka #ai #chatgpt #prompt #verimlilik"
            )
            with open("ig_caption.txt", "w", encoding="utf-8") as f:
                f.write(full_caption)
            print(f"Öğle Pro 4'lü Karusel ve Telegram yayını hazırlandı: {topic_title}")

        else:
            send_telegram_message(item["tg_text"])
            save_to_history(topic_title)
            create_instagram_card(
                item["ig_title"],
                item["ig_summary"],
                "ig_post.jpg",
                badge_text="ÜCRETSİZ AI ARACI",
                tool_tag=topic_title
            )

            full_caption = (
                f"⚡ {item['topic']} — {item['ig_title']}\n\n"
                f"{item['ig_summary']}\n\n"
                f"💬 Aracın doğrudan linkini DM'den göndermem için yoruma AI yaz! 👇\n"
                f"🔖 Daha sonra denemek için sağ alttan kaydet.\n"
                f"🔗 Günlük ücretsiz AI kısayolları profildeki Telegram kanalımızda.\n\n"
                f"#yapayzeka #ai #teknoloji #verimlilik #otomasyon"
            )
            with open("ig_caption.txt", "w", encoding="utf-8") as f:
                f.write(full_caption)
            print(f"Sabah Pro Post ve Telegram yayını hazırlandı: {topic_title}")

    elif mode == "publish_ig":
        if slot == "aksam" and os.path.exists("reels_post.mp4"):
            publish_media_to_instagram("REELS")
        elif slot == "ogle" and os.path.exists("carousel_1.jpg"):
            publish_carousel_to_instagram()
        elif os.path.exists("ig_post.jpg"):
            publish_media_to_instagram("IMAGE")
        else:
            print("Yayınlanacak medya dosyası bulunamadı.")
