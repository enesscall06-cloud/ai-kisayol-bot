name: AI Kisayol Otonom Buyume Motoru

on:
  workflow_dispatch:
    inputs:
      slot:
        description: "Zaman dilimi (sabah / ogle / aksam)"
        required: false
        default: "aksam"
      mode:
        description: "Calisma modu (all / prepare / publish / reply-comments / s4s)"
        required: false
        default: "all"
  schedule:
    # Turkiye saati 08:30 (UTC 05:30) - Sabah Reels + Story + Telegram
    - cron: "30 5 * * *"
    # Turkiye saati 12:45 (UTC 09:45) - Ogle Reels + Story + Telegram
    - cron: "45 9 * * *"
    # Turkiye saati 20:30 (UTC 17:30) - Aksam Prime Time Reels + Story + Telegram + S4S
    - cron: "30 17 * * *"
    # Her 2 saatte bir Instagram yorumlarini tarayip otomatik yanit + DM gonderir
    - cron: "15 */2 * * *"

permissions:
  contents: write

jobs:
  run-bot:
    runs-on: ubuntu-latest
    steps:
      - name: Depoyu Cek
        uses: actions/checkout@v4

      - name: Python Kur
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Sistem Fontlari ve FFmpeg Kur
        run: |
          sudo apt-get update -qq
          sudo apt-get install -y -qq ffmpeg fonts-montserrat fonts-dejavu-core

      - name: Python Paketlerini Kur
        run: |
          pip install -q requests Pillow moviepy==1.0.3 edge-tts

      - name: Icerikleri Hazirla veya Etkilesim Calistir
        env:
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHANNEL_ID: ${{ secrets.TELEGRAM_CHANNEL_ID }}
          ADMIN_CHAT_ID: ${{ secrets.ADMIN_CHAT_ID }}
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
          IG_USER_ID: ${{ secrets.IG_USER_ID }}
          IG_ACCESS_TOKEN: ${{ secrets.IG_ACCESS_TOKEN }}
          GITHUB_REPO: ${{ github.repository }}
        run: |
          if [ "${{ github.event_name }}" = "schedule" ] && [ "${{ github.event.schedule }}" = "15 */2 * * *" ]; then
            python bot.py aksam reply-comments
          elif [ "${{ github.event.inputs.mode }}" = "reply-comments" ] || [ "${{ github.event.inputs.mode }}" = "s4s" ]; then
            python bot.py "${{ github.event.inputs.slot }}" "${{ github.event.inputs.mode }}"
          else
            python bot.py "${{ github.event.inputs.slot }}" prepare
          fi

      - name: Uretilen Medya ve Kayitlari GitHub'a Yukle
        run: |
          git config user.name "AI Kisayol Bot"
          git config user.email "bot@aikisayol.ai"
          git add reels_output.mp4 story_output.jpg cover_output.jpg pending_post.json kuyruk.json gecmis.txt ig_replied_comments.txt s4s_gecmis.txt s4s_raporlanan.txt 2>/dev/null || true
          git diff --staged --quiet || (git commit -m "chore: medya ve otomasyon kayitlari guncellendi" && git push)

      - name: Instagram ve Telegram Yayinini Tamamla
        if: ${{ !(github.event_name == 'schedule' && github.event.schedule == '15 */2 * * *') && github.event.inputs.mode != 'reply-comments' && github.event.inputs.mode != 's4s' && github.event.inputs.mode != 'prepare' }}
        env:
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHANNEL_ID: ${{ secrets.TELEGRAM_CHANNEL_ID }}
          ADMIN_CHAT_ID: ${{ secrets.ADMIN_CHAT_ID }}
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
          IG_USER_ID: ${{ secrets.IG_USER_ID }}
          IG_ACCESS_TOKEN: ${{ secrets.IG_ACCESS_TOKEN }}
          GITHUB_REPO: ${{ github.repository }}
        run: |
          python bot.py "${{ github.event.inputs.slot }}" publish
          git add kuyruk.json gecmis.txt ig_replied_comments.txt s4s_gecmis.txt s4s_raporlanan.txt 2>/dev/null || true
          git rm -f pending_post.json 2>/dev/null || true
          git diff --staged --quiet || (git commit -m "chore: yayin sonrasi kuyruk guncellendi" && git push)
