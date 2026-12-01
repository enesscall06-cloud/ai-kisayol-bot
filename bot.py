import os
import sys
import math
import time
import wave
import struct
import asyncio
import textwrap
import requests
import edge_tts
from PIL import Image, ImageDraw, ImageFont

# Pillow 10+ ve MoviePy uyumluluk yaması
if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS

from moviepy.editor import ImageClip, AudioFileClip, CompositeAudioClip, concatenate_videoclips
from google import genai
from google.genai import types

def get_secret(name: str, required: bool = True) -> str:
    val = os.environ.get(name, "").strip()
    if required and not val:
        print(f"HATA: '{name}' adlı GitHub Secret boş veya eksik!")
        sys.exit(1)
    return val

GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
BOT_TOKEN = get_secret("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = get_secret("TELEGRAM_CHANNEL_ID")

IG_USER_ID = get_secret("IG_USER_ID", required=False)
IG_ACCESS_TOKEN = get_secret("IG_ACCESS_TOKEN", required=False)
GITHUB_REPO = os.environ.get("GITHUB_REPO", "enesscall06-cloud/ai-kisayol-bot").strip()

if not CHANNEL_ID.startswith("@") and not CHANNEL_ID.startswith("-100"):
    CHANNEL_ID = f"@{CHANNEL_ID}"

slot = sys.argv[1] if len(sys.argv) > 1 else "sabah"
mode = sys.argv[2] if len(sys.argv) > 2 else "prepare"

# v1beta üzerinden tüm güncel ve preview modellere erişim sağla
client = genai.Client(api_key=GEMINI_API_KEY, http_options=types.HttpOptions(api_version="v1beta"))
HISTORY_FILE = "gecmis.txt"

def load_history() -> str:
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f if line.strip()]
            return ", ".join(lines[-60:]) if lines else "Henüz yok"
    return "Henüz yok"

def save_to_history(topic_summary: str):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(topic_summary.strip() + "\n")

past_topics = load_history()

PROMPTS = {
    "sabah": f"""
    Sen 'AI Kısayol' adlı Türkçe teknoloji kanalının yöneticisisin.
    Bugün için gerçekten var olan, ücretsiz veya ücretsiz planı güçlü, iş hızlandıran tek bir yapay zeka aracı tanıt.
    Daha önce paylaştığın araçlar (tekrar etme): [{past_topics}]
    
    Çıktıyı tam olarak şu 4 parçaya ayır (aralarına sadece üç tire --- koy, başka yerde --- kullanma):
    1. ARAC_ADI (Sadece aracın kısa adı, örn: NotebookLM)
    2. IG_BASLIK (Instagram görseli için maksimum 5 kelimelik vurucu başlık)
    3. IG_OZET (Instagram görseli için maksimum 25 kelimelik, aracın ne işe yaradığını anlatan net özet)
    4. TELEGRAM_METNI (Telegram için HTML formatında <b>kalın</b> ve <a href="URL">doğrudan link</a> içeren detaylı paylaşım. Sonda 'Kayıtlı Mesajlar'ına ilet!' çağrısı olsun. Markdown ** veya ``` kullanma.)
    """,
    "ogle": f"""
    Sen 'AI Kısayol' adlı Türkçe teknoloji kanalının yöneticisisin.
    ChatGPT, Claude veya Gemini'ye kopyala-yapıştır yapılabilecek yüksek faydalı pratik bir prompt şablonu paylaş ve bunu 4 sayfalık Instagram Karusel (kaydırmalı post) olarak kurgula.
    Daha önce paylaştığın konular (tekrar etme): [{past_topics}]
    
    Çıktıyı tam olarak şu 6 parçaya ayır (aralarına sadece üç tire --- koy, başka yerde --- kullanma):
    1. PROMPT_KONUSU
    2. SLAYT_1_KAPAK (Kaydırmaya teşvik eden maksimum 6 kelimelik vurucu kapak başlığı)
    3. SLAYT_2_SORUN (Bu promptun hangi sorunu çözdüğünü anlatan maksimum 22 kelimelik açıklama)
    4. SLAYT_3_PROMPT (Kopyalanabilir kısa ve öz prompt özeti, maksimum 28 kelime)
    5. IG_ACIKLAMA (Instagram karusel gönderisi için 2 cümlelik açıklama)
    6. TELEGRAM_METNI (Telegram için HTML formatında <b>kalın</b> ve tam <code>prompt</code> içeren paylaşım. Markdown ** veya ``` kullanma.)
    """,
    "aksam": f"""
    Sen 'AI Kısayol' adlı Türkçe teknoloji kanalının yöneticisisin.
    Günün en viral, ücretsiz yapay zeka aracını tanıt ve bunun için 3 sahnelik kısa bir Reels videosu senaryosu yaz.
    Daha önce paylaştığın araçlar (tekrar etme): [{past_topics}]
    
    Çıktıyı tam olarak şu 6 parçaya ayır (aralarına sadece üç tire --- koy, başka yerde --- kullanma):
    1. ARAC_ADI
    2. SAHNE_1_KANCA (İzleyiciyi ilk 3 saniyede durduracak maksimum 10 kelimelik merak uyandırıcı soru/cümle)
    3. SAHNE_2_COZUM (Aracın ne işe yaradığını anlatan maksimum 14 kelimelik vurucu açıklama)
    4. SAHNE_3_YONLENDIRME (Maksimum 11 kelimelik çağrı: Ücretsiz sitenin linkini DM'den göndermem için yoruma AI yaz!)
    5. REELS_ACIKLAMA (Instagram Reels açıklaması için 2 cümlelik özet)
    6. TELEGRAM_METNI (Telegram için HTML formatında <b>kalın</b> ve <a href="URL">doğrudan link</a> içeren detaylı paylaşım. Markdown ** veya ``` kullanma.)
    """
}

def get_available_models() -> list:
    preferred = [
        "gemini-3.8-flash",
        "gemini-3.8-flash-lite",
        "gemini-3.1-pro-preview",
        "gemini-2.5-flash",
        "gemini-2.0-flash"
    ]
    discovered = []
    try:
        for m in client.models.list():
            name = (m.name or "").replace("models/", "")
            methods = getattr(m, "supported_actions", None) or getattr(m, "supported_generation_methods", None) or []
            if "gemini" in name and ("generateContent" in methods or not methods):
                discovered.append(name)
    except Exception as e:
        print(f"Model listesi çekilemedi, varsayılan liste kullanılacak: {e}")

    ordered = [m for m in preferred if not discovered or m in discovered]
    for m in discovered:
        if m not in ordered and not any(x in m for x in ["embedding", "imagen", "veo", "tts", "audio"]):
            ordered.append(m)
    return ordered or preferred

def generate_content(slot_name: str):
    models_to_try = get_available_models()[:5]
    print(f"Kullanılacak model sırası: {models_to_try}")
    prompt_text = PROMPTS.get(slot_name, PROMPTS["sabah"])

    for round_num in range(1, 5):
        for model_name in models_to_try:
            for attempt in range(1, 3):
                try:
                    print(f"[Tur {round_num}/4] {model_name} deneniyor (Deneme {attempt}/2)...")
                    response = client.models.generate_content(
                        model=model_name,
                        contents=prompt_text,
                    )
                    if response and response.text:
                        parts = [p.strip() for p in response.text.strip().split("---") if p.strip()]
                        if len(parts) >= 4:
                            print(f"Başarılı! İçerik {model_name} ile üretildi.")
                            return parts
                except Exception as e:
                    err_str = str(e)
                    print(f"{model_name} hata: {err_str}")
                    if "404" in err_str or "NOT_FOUND" in err_str:
                        break
                    time.sleep(15 * attempt)
        wait_sec = 45 * round_num
        print(f"Modeller yoğun, {wait_sec} saniye dinlenip tekrar denenecek...")
        time.sleep(wait_sec)

    raise RuntimeError("Tüm Gemini modelleri şu an yoğun, yayın yapılamadı.")

def draw_grid_background(draw: ImageDraw.Draw, width: int, height: int):
    for x in range(0, width, 90):
        draw.line([(x, 0), (x, height)], fill=(24, 24, 30), width=2)
    for y in range(0, height, 90):
        draw.line([(0, y), (width, y)], fill=(24, 24, 30), width=2)

def create_instagram_card(title: str, summary: str, output_path: str = "ig_post.jpg", badge_text: str = "AI KISAYOL", page_indicator: str = ""):
    width, height = 1080, 1350
    img = Image.new("RGB", (width, height), color=(14, 14, 18))
    draw = ImageDraw.Draw(img)
    draw_grid_background(draw, width, height)

    draw.rectangle([0, 0, width, 24], fill=(255, 107, 0))
    draw.rectangle([80, 140, 440, 204], fill=(255, 107, 0))

    font_badge = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30)
    font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 66)
    font_body = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 44)
    font_footer = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)

    draw.text((105, 155), badge_text, fill=(14, 14, 18), font=font_badge)
    if page_indicator:
        draw.text((width - 180, 155), page_indicator, fill=(255, 107, 0), font=font_badge)

    draw.multiline_text((80, 280), textwrap.fill(title.upper(), width=20), fill=(255, 255, 255), font=font_title, spacing=18)
    draw.multiline_text((80, 660), textwrap.fill(summary, width=34), fill=(215, 215, 222), font=font_body, spacing=16)

    draw.rectangle([80, 1110, width - 80, 1230], outline=(255, 107, 0), width=4)
    footer_msg = "Sola kaydır ->" if page_indicator and not page_indicator.startswith("4") else "Link için yoruma AI yaz -> DM'den gelsin!"
    draw.text((115, 1152), footer_msg, fill=(255, 107, 0), font=font_footer)

    img.save(output_path, "JPEG", quality=95)

def create_carousel_slides(s1_title: str, s2_problem: str, s3_prompt: str):
    create_instagram_card(
        title=s1_title,
        summary="İşini 10 kat hızlandıracak kopyala-yapıştır yapay zeka komutu bu seride. Kaydetmeyi unutma!",
        output_path="carousel_1.jpg",
        badge_text="PROMPT REHBERİ",
        page_indicator="1/4"
    )
    create_instagram_card(
        title="NE İŞE YARAR?",
        summary=s2_problem,
        output_path="carousel_2.jpg",
        badge_text="ADIM 1 • ÇÖZÜM",
        page_indicator="2/4"
    )
    create_instagram_card(
        title="KOPYALA & YAPIŞTIR",
        summary=f'"{s3_prompt}"',
        output_path="carousel_3.jpg",
        badge_text="ADIM 2 • KOMUT",
        page_indicator="3/4"
    )
    create_instagram_card(
        title="DAHA FAZLA AI KISAYOLU",
        summary="Bu komutun tam şablonunu DM'den anında göndermem için yoruma AI yaz! Tüm arşiv Telegram kanalımızda.",
        output_path="carousel_4.jpg",
        badge_text="AI KISAYOL",
        page_indicator="4/4"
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
            beat_env = math.exp(-4.0 * (t % 0.5))
            bass = math.sin(2 * math.pi * 65.41 * t) * 0.45 * beat_env
            pad = math.sin(2 * math.pi * 130.81 * t) * 0.25 + math.sin(2 * math.pi * 196.00 * t) * 0.15
            val = int(max(-32767, min(32767, (bass + pad) * 32767 * 0.14)))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(frames)

async def generate_tts_audio(text: str, output_mp3: str):
    communicate = edge_tts.Communicate(text, "tr-TR-AhmetNeural", rate="+12%")
    await communicate.save(output_mp3)

def render_reels_frame(badge: str, main_text: str, step_num: int, total_steps: int, img_path: str):
    width, height = 1080, 1920
    img = Image.new("RGB", (width, height), color=(12, 12, 16))
    draw = ImageDraw.Draw(img)
    draw_grid_background(draw, width, height)

    draw.rectangle([0, 0, width, 28], fill=(255, 107, 0))
    draw.rectangle([90, 240, 580, 312], fill=(255, 107, 0))

    font_badge = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
    font_main = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 72)
    font_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 36)

    draw.text((115, 258), badge, fill=(12, 12, 16), font=font_badge)

    wrapped = textwrap.fill(main_text, width=19)
    draw.multiline_text((90, 560), wrapped, fill=(255, 255, 255), font=font_main, spacing=24)

    bar_width = int((width - 180) * (step_num / total_steps))
    draw.rectangle([90, 1520, width - 90, 1542], fill=(45, 45, 55))
    draw.rectangle([90, 1520, 90 + bar_width, 1542], fill=(255, 107, 0))

    draw.text((90, 1585), "Yoruma 'AI' yaz -> Link DM'den gelsin!", fill=(255, 107, 0), font=font_sub)
    img.save(img_path, "JPEG", quality=95)

def create_reels_video(scenes: list, output_video: str = "reels_post.mp4"):
    clips = []
    badges = ["BUNU BİLİYOR MUYDUN?", "İŞTE ÇÖZÜM ⚡", "YORUMA 'AI' YAZ 👇"]

    for idx, text in enumerate(scenes):
        audio_file = f"scene_{idx}.mp3"
        frame_file = f"scene_{idx}.jpg"
        asyncio.run(generate_tts_audio(text, audio_file))
        render_reels_frame(badges[idx], text, idx + 1, len(scenes), frame_file)

        audio_clip = AudioFileClip(audio_file)
        dur = audio_clip.duration + 0.35
        img_clip = (
            ImageClip(frame_file)
            .set_duration(dur)
            .resize(lambda t: 1.0 + 0.04 * (t / dur))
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
    print(f"Bot başlatıldı -> Slot: {slot}, Mod: {mode}")
    if mode == "prepare":
        parts = generate_content(slot)

        if slot == "aksam" and len(parts) >= 6:
            topic_title, s1, s2, s3, reels_cap, tg_text = parts[0], parts[1], parts[2], parts[3], parts[4], parts[5]
            send_telegram_message(tg_text)
            save_to_history(topic_title)
            create_reels_video([s1, s2, s3], "reels_post.mp4")

            full_caption = (
                f"{reels_cap}\n\n"
                f"💬 Ücretsiz aracın doğrudan linkini DM'den anında göndermem için yoruma AI yaz! 👇\n"
                f"🔗 Tüm araç arşivi profildeki Telegram kanalımızda.\n\n"
                f"#yapayzeka #ai #teknoloji #reels #verimlilik"
            )
            with open("ig_caption.txt", "w", encoding="utf-8") as f:
                f.write(full_caption)
            print(f"Akşam fon müzikli Reels videosu ve Telegram yayını hazır! Hafıza: {topic_title}")

        elif slot == "ogle" and len(parts) >= 6:
            topic_title, s1, s2, s3, ig_cap, tg_text = parts[0], parts[1], parts[2], parts[3], parts[4], parts[5]
            send_telegram_message(tg_text)
            save_to_history(topic_title)
            create_carousel_slides(s1, s2, s3)

            full_caption = (
                f"{ig_cap}\n\n"
                f"💬 Tam kopyala-yapıştır komutu DM'den göndermem için yoruma AI yaz! 👇\n"
                f"🔗 Tüm araç arşivi profildeki Telegram kanalımızda.\n\n"
                f"#yapayzeka #ai #chatgpt #prompt #verimlilik"
            )
            with open("ig_caption.txt", "w", encoding="utf-8") as f:
                f.write(full_caption)
            print(f"Öğle 4'lü Karusel ve Telegram yayını hazır! Hafıza: {topic_title}")

        else:
            if len(parts) >= 4:
                topic_title, ig_title, ig_summary, tg_text = parts[0], parts[1], parts[2], parts[3]
            else:
                topic_title = parts[0] if parts else f"{slot}_yayini"
                ig_title = "Günün AI Kısayolu"
                ig_summary = "İşini hızlandıran ücretsiz yapay zeka aracı ve pratik komutlar yayında!"
                tg_text = parts[-1] if parts else "Günün yapay zeka kısayolu yayında!"

            send_telegram_message(tg_text)
            save_to_history(topic_title)
            create_instagram_card(ig_title, ig_summary, "ig_post.jpg")

            full_caption = (
                f"{ig_title} ⚡\n\n"
                f"{ig_summary}\n\n"
                f"💬 Aracın doğrudan linkini DM'den göndermem için yoruma AI yaz! 👇\n"
                f"🔗 Günlük ücretsiz AI kısayolları profildeki Telegram kanalımızda.\n\n"
                f"#yapayzeka #ai #teknoloji #verimlilik #otomasyon"
            )
            with open("ig_caption.txt", "w", encoding="utf-8") as f:
                f.write(full_caption)
            print(f"{slot} Post ve Telegram yayını hazır! Hafıza: {topic_title}")

    elif mode == "publish_ig":
        if slot == "aksam" and os.path.exists("reels_post.mp4"):
            publish_media_to_instagram("REELS")
        elif slot == "ogle" and os.path.exists("carousel_1.jpg"):
            publish_carousel_to_instagram()
        elif os.path.exists("ig_post.jpg"):
            publish_media_to_instagram("IMAGE")
        else:
            print("Yayınlanacak medya dosyası bulunamadı.")
