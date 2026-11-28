import os
import sys
import json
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

if not CHANNEL_ID.startswith("@") and not CHANNEL_ID.startswith("-100"):
    CHANNEL_ID = f"@{CHANNEL_ID}"

slot = sys.argv[1] if len(sys.argv) > 1 else "sabah"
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
    draw.rectangle([80, 140, 380, 200
