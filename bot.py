def fetch_ai_s4s_candidates(seen_channels: set) -> list:
    """Gemini AI üzerinden 2 turda 60+ gerçek Türk teknoloji/yapay zeka/girişimcilik Telegram kanalı üretir."""
    if not GEMINI_API_KEY:
        return []

    model_candidates = [
        "gemini-3-flash-preview",
        "gemini-2.5-flash-latest",
        "gemini-2.0-flash",
        "gemini-1.5-flash-latest"
    ]

    all_cleaned = []
    local_seen = set(seen_channels)

    batches = [
        "Yapay Zeka, Prompt Mühendisliği, Yazılım Geliştirme, Python, Web Tasarım, Siber Güvenlik, Teknoloji Haberleri",
        "Dijital Pazarlama, E-Ticaret, Girişimcilik, Freelance İşler, Ücretsiz Eğitim Kaynakları, İngilizce Öğrenme, Verimlilik"
    ]

    for batch_topics in batches:
        seen_sample = ", ".join(list(local_seen)[-80:])
        prompt = f"""
Türkiye'de yayın yapan, Türkçe içerik paylaşan gerçek halka açık Telegram kanallarının kullanıcı adlarını (handle) listele.
Odak Kategoriler: {batch_topics}

DAHA ÖNCE KONTROL EDİLENLER (BUNLARI YAZMA):
{seen_sample}

KURALLAR:
1. Sadece gerçekte var olan, Türkçe içerikli Telegram kanallarının '@' olmadan kullanıcı adlarını döndür.
2. Bot veya kişisel hesap yazma, sadece halka açık kanal kullanıcı adları yaz.
3. Tam 35 adet farklı kullanıcı adı üret ve SADECE JSON dizisi döndür: ["kanal1", "kanal2", ...]
"""
        for model_name in model_candidates:
            api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
            try:
                res = HTTP.post(
                    api_url,
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9}
                    },
                    timeout=45
                )
                if not res.ok:
                    continue
                raw_text = res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                raw_text = re.sub(r"^```json\s*|\s*```$", "", raw_text, flags=re.MULTILINE).strip()
                arr = json.loads(raw_text)
                if isinstance(arr, list):
                    for x in arr:
                        c = re.sub(r"[^a-zA-Z0-9_]", "", str(x).lstrip("@"))
                        if len(c) >= 5 and c.lower() not in local_seen:
                            all_cleaned.append(c)
                            local_seen.add(c.lower())
                    break
            except Exception as e:
                print("Gemini S4S aday üretme uyarısı:", model_name, e)

    return all_cleaned
