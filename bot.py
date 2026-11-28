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
    Sen 'AI Kısayol' adlı Türkçe Telegram kanalının yöneticisisin.
    Bugün için gerçekten var olan, ücretsiz veya ücretsiz planı güçlü, iş hızlandıran tek bir yapay zeka aracı tanıt.
    
    ÖNEMLİ KURAL (TEKRAR YASAĞI):
    Daha önce şu araçları/konuları paylaştın, bunları KESİNLİKLE tekrar etme: [{past_topics}]
    
    Format kuralları:
    - Sadece Telegram'ın desteklediği basit HTML etiketlerini kullan (<b>kalın</b>, <i>italik</i>, <a href="URL">link</a>). Başka hiçbir HTML etiketi kullanma.
    - Kısa, net, okunabilir ve heyecan verici olsun.
    - Telegram'da 'Kaydet' butonu yoktur; bu yüzden en sonda 'Kayıtlı Mesajlar'ına ilet ki lazım olduğunda elinin altında olsun! 👇' veya 'İhtiyacı olan arkadaşına iletmeyi unutma!' gibi Telegram'a uygun doğal bir çağrı kullan.
    
    Çıktıyı şu formatta ver (ilk satıra sadece aracın adını yaz, üç tire koy, altına gönderi metnini yaz):
    ARAC_ADI
    ---
    GÖNDERİ_METNİ
    """,
    "ogle": f"""
    Sen 'AI Kısayol' adlı Türkçe Telegram kanalının yöneticisisin.
    Takipçilerin ChatGPT, Claude veya Gemini'ye kopyala-yapıştır yapabileceği yüksek faydalı, pratik bir prompt (komut) şablonu paylaş.
    
    Daha önce paylaştığın konular (tekrar etme): [{past_topics}]
    
    Format kuralları:
    - Sadece <b>kalın</b> ve <code>kopyalanacak prompt</code> etiketlerini kullan.
    - Kısa ve uygulanabilir olsun.
    - En sonda 'Kopyalayıp kendi işine göre uyarla ve arkadaşınla paylaş!' çağrısı olsun.
    
    Çıktıyı şu formatta ver:
    PROMPT_KONUSU
    ---
    GÖNDERİ_METNİ
    """,
    "aksam": f"""
    Sen 'AI Kısayol' adlı Türkçe Telegram kanalının yöneticisisin.
    Akşam saatinde kanala yeni gelen aboneleri karşılayan 'Günün Viral AI Kısayolu ve Pratik Kullanım İpucu' gönderisi hazırla.
    
    Daha önce paylaştığın araçlar (tekrar etme): [{past_topics}]
    
    Format kuralları:
    - Sadece <b>kalın</b> ve <a href="URL">link</a> etiketlerini kullan.
    - Hem günlük hayattan pratik bir kullanım senaryosu hem de aracın adını/doğrudan linkini ver.
    - Telegram'a uygun olarak 'Kayıtlı Mesajlar'a iletmeyi veya arkadaşınla paylaşmayı unutma!' şeklinde bitir.
    
    Çıktıyı şu formatta ver:
    ARAC_ADI
    ---
    GÖNDERİ_METNİ
    """
}

def generate_post(slot_name: str):
    try:
        response = client.models.generate_content(
            model="gemini-3.8-flash",
            contents=PROMPTS.get(slot_name, PROMPTS["sabah"]),
        )
        raw = response.text.strip()
        if "---" in raw:
            title, body = raw.split("---", 1)
            return title.strip(), body.strip()
        return f"{slot_name}_yayini", raw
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
    topic_title, post_text = generate_post(slot)
    send_telegram_message(post_text)
    save_to_history(topic_title)
    if slot == "ogle":
        send_daily_poll()
    print(f"{slot} yayını başarıyla paylaşıldı! Hafızaya kaydedildi: {topic_title}")
