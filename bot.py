import os
import sys
import time
import textwrap
import requests
from PIL import Image, ImageDraw, ImageFont
from google import genai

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

slot = sys.argv[1] if len(sys.argv) > 1 else "ogle"
mode = sys.argv[2] if len(sys.argv) > 2 else "prepare"

client = genai.Client(api_key=GEMINI_API_KEY)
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
    
    Çıktıyı tam olarak şu 4 parçaya ayır (aralarına üç tire --- koy):
    1. ARAC_ADI
    2. IG_BASLIK (Instagram görseli için maksimum 5 kelimelik vurucu başlık)
    3. IG_OZET (Instagram görseli için maksimum 25 kelimelik, aracın ne işe yaradığını anlatan net özet)
    4. TELEGRAM_METNI (Telegram için HTML formatında <b>kalın</b> ve <a href="URL">link</a> içeren detaylı paylaşım. Sonda 'Kayıtlı Mesajlar'ına ilet!' çağrısı olsun.)
    """,
    "ogle": f"""
    Sen 'AI Kısayol' adlı Türkçe teknoloji kanalının yöneticisisin.
    ChatGPT, Claude veya Gemini'ye kopyala-yapıştır yapılabilecek yüksek faydalı pratik bir prompt şablonu paylaş.
    Daha önce paylaştığın konular (tekrar etme): [{past_topics}]
    
    Çıktıyı tam olarak şu 4 parçaya ayır (aralarına üç tire --- koy):
    1. PROMPT_KONUSU
    2. IG_BASLIK (Instagram görseli için maksimum 5 kelimelik vurucu başlık)
    3. IG_OZET (Instagram görseli için maksimum 25 kelimelik özet)
    4. TELEGRAM_METNI (Telegram için HTML formatında <b>kalın</b> ve <code>prompt</code> içeren paylaşım.)
    """,
    "aksam": f"""
    Sen 'AI Kısayol' adlı Türkçe teknoloji kanalının yöneticisisin.
    Günün en viral yapay zeka kısayolunu ve pratik kullanım senaryosunu paylaş.
    Daha önce paylaştığın araçlar (tekrar etme): [{past_topics}]
    
    Çıktıyı tam olarak şu 4 parçaya ayır (aralarına üç tire --- koy):
    1. ARAC_ADI
    2. IG_BASLIK (Instagram görseli için maksimum 5 kelimelik vurucu başlık)
    3. IG_OZET (Instagram görseli için maksimum 25 kelimelik özet)
    4. TELEGRAM_METNI (Telegram için HTML formatında <b>kalın</b> ve <a href="URL">link</a> içeren paylaşım.)
    """
}

def generate_content(slot_name: str):
    models_to_try = ["gemini-3.8-flash", "gemini-2.5-flash"]
    prompt_text = PROMPTS.get(slot_name, PROMPTS["sabah"])

    for model_name in models_to_try:
        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt_text,
                )
                parts = [p.strip() for p in response.text.strip().split("---")]
                if len(parts) >= 4:
                    return parts[0], parts[1], parts[2], parts[3]
                return (
                    f"{slot_name}_yayini",
                    "Günün AI Kısayolu",
                    "İşini hızlandıran ücretsiz yapay zeka aracı yayında!",
                    response.text.strip(),
                )
            except Exception as e:
                print(f"{model_name} (Deneme {attempt + 1}/3) geçici hata: {e}")
                time.sleep(5)

    raise RuntimeError("Tüm Gemini modelleri şu an yoğun, yayın yapılamadı.")

def create_instagram_card(title: str, summary: str, output_path: str = "ig_post.jpg"):
    width, height = 1080, 1350
    img = Image.new("RGB", (width, height), color=(15, 15, 18))
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 0, width, 24], fill=(255, 107, 0))
    draw.rectangle([80, 140, 380, 200], fill=(255, 107, 0))

    try:
        font_badge = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30)
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 68)
        font_body = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 44)
        font_footer = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
    except Exception:
        font_badge = font_title = font_body = font_footer = ImageFont.load_default()

    draw.text((105, 153), "AI KISAYOL", fill=(15, 15, 18), font=font_badge)

    wrapped_title = textwrap.fill(title.upper(), width=20)
    draw.multiline_text((80, 270), wrapped_title, fill=(255, 255, 255), font=font_title, spacing=18)

    wrapped_summary = textwrap.fill(summary, width=34)
    draw.multiline_text((80, 650), wrapped_summary, fill=(210, 210, 215), font=font_body, spacing=16)

    draw.rectangle([80, 1110, width - 80, 1230], outline=(255, 107, 0), width=4)
    draw.text((115, 1152), "Aracın linki Telegram kanalımızda -> @aikisayol", fill=(255, 107, 0), font=font_footer)

    img.save(output_path, "JPEG", quality=95)
    return output_path

def send_telegram_message(text: str):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHANNEL_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }
    res = requests.post(url, json=payload, timeout=30)
    res.raise_for_status()

def post_to_instagram():
    if not IG_USER_ID or not IG_ACCESS_TOKEN:
        print("HATA: IG_USER_ID veya IG_ACCESS_TOKEN eksik!")
        return
    if not os.path.exists("ig_post.jpg") or not os.path.exists("ig_caption.txt"):
        print("Bu yayın slotu için Instagram görseli oluşturulmadı, atlanıyor.")
        return

    with open("ig_caption.txt", "r", encoding="utf-8") as f:
        caption = f.read().strip()

    # Doğrudan kendi GitHub depomuzdaki saf JPEG URL'si (önbellek kırıcı parametreli)
    image_url = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main/ig_post.jpg?v={int(time.time())}"
    print(f"GitHub Görsel URL'si: {image_url}")

    try:
        create_url = f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media"
        r1 = requests.post(create_url, data={
            "image_url": image_url,
            "caption": caption,
            "access_token": IG_ACCESS_TOKEN
        }, timeout=30)
        if not r1.ok:
            print(f"INSTAGRAM KONTEYNER HATASI ({r1.status_code}): {r1.text}")
            return
        creation_id = r1.json()["id"]

        time.sleep(10)

        publish_url = f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media_publish"
        r2 = requests.post(publish_url, data={
            "creation_id": creation_id,
            "access_token": IG_ACCESS_TOKEN
        }, timeout=30)
        if not r2.ok:
            print(f"INSTAGRAM YAYINLAMA HATASI ({r2.status_code}): {r2.text}")
            return

        print("Instagram paylaşımı başarıyla yayınlandı!")
    except Exception as e:
        print(f"INSTAGRAM API GENEL HATA: {e}")

if __name__ == "__main__":
    if mode == "prepare":
        topic_title, ig_title, ig_summary, tg_text = generate_content(slot)
        send_telegram_message(tg_text)
        save_to_history(topic_title)

        if slot in ["ogle", "aksam"]:
            create_instagram_card(ig_title, ig_summary, "ig_post.jpg")
            ig_caption = (
                f"{ig_title} ⚡\n\n"
                f"{ig_summary}\n\n"
                f"🔗 Bu aracın doğrudan linki ve günlük ücretsiz AI kısayolları profildeki Telegram kanalımızda! 👆\n\n"
                f"#yapayzeka #ai #teknoloji #verimlilik #otomasyon"
            )
            with open("ig_caption.txt", "w", encoding="utf-8") as f:
                f.write(ig_caption)

        print(f"{slot} içeriği hazırlandı ve Telegram'a atıldı! Hafıza: {topic_title}")

    elif mode == "publish_ig":
        if slot in ["ogle", "aksam"]:
            post_to_instagram()
