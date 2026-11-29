Python
import os
import sys
import time
import requests

IG_USER_ID = os.environ.get("IG_USER_ID", "").strip()
IG_ACCESS_TOKEN = os.environ.get("IG_ACCESS_TOKEN", "").strip()

if not IG_USER_ID or not IG_ACCESS_TOKEN:
    print("HATA: IG_USER_ID veya IG_ACCESS_TOKEN eksik!")
    sys.exit(1)

REPLIED_FILE = "replied_comments.txt"
KEYWORDS = ["ai", "aı", "link", "lınk", "site", "nedir", "gönder", "gonder", "istiyorum"]

DM_TEXT = (
    "Selam! 👋 Yorumun için teşekkürler.\n\n"
    "Paylaşımdaki ücretsiz yapay zeka aracının doğrudan erişim linkini ve "
    "her gün paylaştığımız tüm AI kısayollarını Telegram kanalımıza sabitledim.\n\n"
    "Aşağıdaki butona dokunarak veya linkten doğrudan katılabilirsin:\n"
    "https://t.me/aikisayol"
)

def load_replied() -> set:
    if os.path.exists(REPLIED_FILE):
        with open(REPLIED_FILE, "r", encoding="utf-8") as f:
            return {line.strip() for line in f if line.strip()}
    return set()

def save_replied(comment_id: str):
    with open(REPLIED_FILE, "a", encoding="utf-8") as f:
        f.write(comment_id.strip() + "\n")

def send_private_reply_dm(comment_id: str) -> bool:
    graph_base = "https://" + "graph.facebook.com"
    url = f"{graph_base}/v21.0/{IG_USER_ID}/messages"

    # 1. Önce tıklanabilir resmi Buton Şablonu ile gönder
    button_payload = {
        "recipient": {"comment_id": comment_id},
        "message": {
            "attachment": {
                "type": "template",
                "payload": {
                    "template_type": "button",
                    "text": (
                        "Selam! 👋 Paylaşımdaki ücretsiz yapay zeka aracının linkini "
                        "ve tüm AI kısayollarını Telegram kanalımıza sabitledim. 👇"
                    ),
                    "buttons": [
                        {
                            "type": "web_url",
                            "url": "https://t.me/aikisayol",
                            "title": "Telegram Kanalına Git 🚀"
                        }
                    ]
                }
            }
        }
    }

    r = requests.post(url, params={"access_token": IG_ACCESS_TOKEN}, json=button_payload, timeout=30)
    if r.ok:
        print(f"Tıklanabilir butonlu DM gönderildi -> Yorum ID: {comment_id}")
        return True

    # 2. Buton şablonu kısıtlanırsa temiz satırlı düz link mesajına düş
    print(f"Buton şablonu uyarısı, temiz link mesajı deneniyor: {r.text}")
    text_payload = {
        "recipient": {"comment_id": comment_id},
        "message": {"text": DM_TEXT}
    }
    r2 = requests.post(url, params={"access_token": IG_ACCESS_TOKEN}, json=text_payload, timeout=30)
    if r2.ok:
        print(f"Temiz linkli DM gönderildi -> Yorum ID: {comment_id}")
        return True

    print(f"DM gönderim hatası ({r2.status_code}): {r2.text}")
    return False

def reply_to_comment_publicly(comment_id: str):
    graph_base = "https://" + "graph.facebook.com"
    url = f"{graph_base}/v21.0/{comment_id}/replies"
    requests.post(url, data={
        "message": "DM kutuna tıklanabilir linki gönderdim, kontrol edebilirsin! 🚀",
        "access_token": IG_ACCESS_TOKEN
    }, timeout=30)

def scan_and_reply():
    replied_ids = load_replied()
    graph_base = "https://" + "graph.facebook.com"

    media_url = f"{graph_base}/v21.0/{IG_USER_ID}/media"
    r_media = requests.get(media_url, params={
        "fields": "id",
        "limit": 10,
        "access_token": IG_ACCESS_TOKEN
    }, timeout=30)

    if not r_media.ok:
        print(f"Gönderiler çekilemedi: {r_media.text}")
        return

    media_list = r_media.json().get("data", [])
    new_replies = 0

    for media in media_list:
        media_id = media["id"]
        comments_url = f"{graph_base}/v21.0/{media_id}/comments"
        r_comm = requests.get(comments_url, params={
            "fields": "id,text,from",
            "limit": 50,
            "access_token": IG_ACCESS_TOKEN
        }, timeout=30)

        if not r_comm.ok:
            continue

        for comment in r_comm.json().get("data", []):
            c_id = comment.get("id")
            c_text = (comment.get("text") or "").lower().strip()
            c_from_id = (comment.get("from") or {}).get("id", "")

            if not c_id or c_id in replied_ids or c_from_id == IG_USER_ID:
                continue

            if any(kw in c_text for kw in KEYWORDS):
                if send_private_reply_dm(c_id):
                    reply_to_comment_publicly(c_id)
                    save_replied(c_id)
                    replied_ids.add(c_id)
                    new_replies += 1
                    time.sleep(2)

    print(f"Tarama tamamlandı. Yeni gönderilen DM sayısı: {new_replies}")

if __name__ == "__main__":
    scan_and_reply()
