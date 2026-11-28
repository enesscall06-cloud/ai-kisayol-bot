import os
import sys
import json
import requests
from google import genai

def get_secret(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if not val:
        print(f"HATA: '{name}' adlı GitHub Secret boş veya eksik!")
        sys.exit(1)
    return val

GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
BOT_TOKEN = get_secret("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = get_secret("TELEGRAM_CHANNEL_ID")

if not CHANNEL_ID.startswith("@") and not CHANNEL_ID.startswith("-100"):
    CHANNEL_ID = f"@{CHANNEL_ID}"

slot = sys.argv[1] if len(sys.argv) > 1 else "sabah"
client = genai.Client(api_key=GEMINI_API_KEY)

PROMPTS = {
    "sabah": """
    Sen 'AI Kısayol' adlı Türkçe Telegram kanalının yöneticisisin.
    Bugün için gerçekten var olan, ücretsiz veya ücretsiz planı güçlü, iş hızlandıran tek bir yapay zeka aracı tanıt.
    Format kuralları:
    - Sadece Telegram'ın desteklediği basit HTML etiketlerini kullan (<b>kalın</b>, <i>italik</i>, <a href="URL">link</a>). Başka hiçbir HTML etiketi kullanma.
    - Kısa, net, okunabilir ve heyecan verici olsun.
    - En sonda 'Kaydetmeyi ve arkadaşına göndermeyi unutma!' çağrısı olsun.
    Sadece gönderi metnini döndür, ekstra açıklama yazma.
    """,
    "ogle": """
    Sen 'AI Kısayol' adlı Türkçe Telegram kanalının yöneticisisin.
    Takipçilerin ChatGPT veya Gemini'ye kopyala-yapıştır yapabileceği yüksek faydalı, pratik bir prompt (komut) şablonu paylaş.
    Format kuralları:
    - Sadece <b>kalın</b> ve <code>kopyalanacak prompt</code> etiketlerini kullan.
    - Kısa ve uygulanabilir olsun.
    Sadece gönderi metnini döndür, ekstra açıklama yazma.
    """,
    "aksam": """
    Sen 'AI Kısayol' adlı Türkçe Telegram kanalının yöneticisisin.
    Akşam saatinde Reels/TikTok'tan kanala yeni gelen aboneleri karşılayan 'Günün Viral AI Kısayolu ve Bonus İpucu' gönderisi hazırla.
    Format kuralları:
    - Sadece <b>kalın</b> ve <a href="URL">link</a> etiketlerini kullan.
    - Hem günlük hayattan pratik bir kullanım senaryosu hem de aracın adını/linkini ver.
    Sadece gönderi metnini döndür, ekstra açıklama yazma.
    """
}

def generate_post(slot_name: str) -> str:
    try:
        response = client.models.generate_content(
            model="gemini-3.8-flash",
            contents=PROMPTS.get(slot_name, PROMPTS["sabah"]),
        )
        return response.text.strip()
    except Exception as e:
        print(f"GEMINI API HATASI: {e}")
        sys.exit(1)

def send_telegram_message(text: str):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHANNEL_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }
    res = requests.post(url, json=payload, timeout=30)
    if not res.ok:
        print(f"TELEGRAM HATASI ({res.status_code}): {res.text}")
        res.raise_for_status()

def send_daily_poll():
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPoll"
    payload = {
        "chat_id": CHANNEL_ID,
        "question": "Yarın hangi alanda ücretsiz yapay zeka aracı paylaşalım?",
        "options": json.dumps([
            "Görsel & Video Tasarımı",
            "Sunum & PDF Özetleme",
            "Sosyal Medya & İçerik Üretimi",
            "Kodlama & Otomasyon"
        ]),
        "is_anonymous": True
    }
    res = requests.post(url, json=payload, timeout=30)
    if not res.ok:
        print(f"ANKET HATASI ({res.status_code}): {res.text}")
        res.raise_for_status()

if __name__ == "__main__":
    print(f"'{slot}' yayını hazırlanıyor... Hedef kanal: {CHANNEL_ID}")
    post_text = generate_post(slot)
    send_telegram_message(post_text)
    if slot == "ogle":
        send_daily_poll()
    print(f"{slot} yayını başarıyla paylaşıldı!")
