"""
Claude API ile ham Amazon başlıklarından jenerik keyword üretir.

product_queue.json'daki ham başlıkları Claude'a gönderir:
  "Acclsoop Balloon Pump Electric with Dual Nozzles & Tying Tool"
  → "electric balloon pump"

  "Megababe Thigh Rescue Gel | Clear Anti-Friction Barrier for Chafing"
  → "anti-chafing gel"

Kullanım:
    python scripts/generate_keywords.py             # tüm pending item'ları işle
    python scripts/generate_keywords.py --dry-run   # sadece göster, kaydetme
    python scripts/generate_keywords.py --limit 10  # ilk 10 item (test)
"""

import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json
import os
import argparse
import logging
from pathlib import Path
from datetime import datetime

import anthropic
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
QUEUE_FILE = BASE_DIR / "data" / "product_queue.json"
LOG_DIR = BASE_DIR / "data" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(BASE_DIR / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_DIR / "generate_keywords.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

BATCH_SIZE = 30  # Tek API çağrısında kaç başlık işlensin

SYSTEM_PROMPT = """You are an Amazon FBA product research assistant. Your job is to generate the ideal Helium 10 Xray search keyword for each product title.

The keyword must be:
- Generic (no brand names)
- Broad enough to show a real market (not too specific/niche)
- Specific enough to be relevant (not just "water bottle")
- The kind of term a customer would actually search on Amazon
- 2-5 words, lowercase

Avoid:
- Brand names (Acclsoop, goodr, COROS, Hydro Flask, etc.)
- Overly specific modifiers that reduce search volume (exact colors, exact sizes, specific model names)
- Too broad terms that mix unrelated products ("accessories", "outdoor gear")
- Single words

Examples:
Input: ["Acclsoop Balloon Pump Electric with Dual Nozzles & Tying Tool",
        "Megababe Thigh Rescue Gel | Clear Anti-Friction Barrier for Chafing",
        "goodr Operation: Blackout Polarized Aviator Sunglasses for Men",
        "COROS PACE 4 Ultralight Sport GPS Watch, 1.2 AMOLED Touchscreen",
        "Hydro Flask Micro Bottle Boot - Bottom Protector Sleeve",
        "NebkDask Replacement Lid for Owala Freesip 24oz 32oz",
        "Zaclotre Gymnastics Leotards for Girls Hollow Back Sparkly Sequin"]
Output: ["electric balloon pump", "anti-chafing gel", "polarized sunglasses men", "gps sport watch", "water bottle silicone sleeve", "water bottle replacement lid", "girls gymnastics leotard"]

Return ONLY a JSON array of strings, same order as input, no extra text."""


def generate_keywords_batch(client: anthropic.Anthropic, raw_titles: list[str]) -> list[str]:
    """
    Claude API'ye bir batch ham başlık gönderir, jenerik keyword'leri döndürür.

    Args:
        client: Anthropic client
        raw_titles: Ham Amazon başlık listesi

    Returns:
        Temizlenmiş keyword listesi (aynı sıra, aynı uzunluk)
    """
    titles_json = json.dumps(raw_titles, ensure_ascii=False)

    message = client.messages.create(
        model="claude-haiku-4-5-20251001",  # Hızlı ve ucuz, bu görev için yeterli
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[
            {"role": "user", "content": f"Extract generic keywords from these titles:\n{titles_json}"}
        ],
    )

    response_text = message.content[0].text.strip()

    # Markdown kod bloğu varsa temizle: ```json ... ``` veya ``` ... ```
    if response_text.startswith("```"):
        lines = response_text.split("\n")
        # İlk ve son satır ``` ise at
        lines = [l for l in lines if not l.strip().startswith("```")]
        response_text = "\n".join(lines).strip()

    # JSON parse et
    try:
        keywords = json.loads(response_text)
        if not isinstance(keywords, list):
            raise ValueError("Response is not a list")
        if len(keywords) != len(raw_titles):
            logger.warning(
                f"Uzunluk uyuşmazlığı: {len(raw_titles)} başlık → {len(keywords)} keyword"
            )
            # Eksik olanları boş bırak
            while len(keywords) < len(raw_titles):
                keywords.append("")
            keywords = keywords[:len(raw_titles)]
        return keywords
    except (json.JSONDecodeError, ValueError) as e:
        logger.error(f"API yanıtı parse edilemedi: {e}")
        logger.error(f"Yanıt: {response_text[:200]}")
        # Hata durumunda orijinal başlıkları küçük harfle döndür (fallback)
        return [t.lower()[:50] for t in raw_titles]


def process_queue(dry_run: bool = False, limit: int = 0):
    """
    product_queue.json'daki tüm pending item'ların keyword'lerini güncelle.

    Args:
        dry_run: True ise sadece göster, kaydetme
        limit:   Kaç item işlensin (0 = hepsi)
    """
    if not QUEUE_FILE.exists():
        logger.error(f"Kuyruk dosyası bulunamadı: {QUEUE_FILE}")
        return

    with open(QUEUE_FILE, "r", encoding="utf-8") as f:
        queue = json.load(f)

    items = queue.get("items", [])
    pending = [i for i, item in enumerate(items) if item.get("status") == "pending"]

    if limit > 0:
        pending = pending[:limit]

    if not pending:
        print("İşlenecek pending item yok.")
        return

    print(f"Toplam pending: {len(pending)} item")
    print(f"Batch boyutu: {BATCH_SIZE}")
    print(f"Tahmini API çağrısı: {(len(pending) + BATCH_SIZE - 1) // BATCH_SIZE}")
    if dry_run:
        print("[DRY RUN — değişiklik kaydedilmeyecek]\n")

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        logger.error("ANTHROPIC_API_KEY .env dosyasında bulunamadı")
        return

    client = anthropic.Anthropic(api_key=api_key)

    updated = 0
    # Batch'lere böl
    for batch_start in range(0, len(pending), BATCH_SIZE):
        batch_indices = pending[batch_start: batch_start + BATCH_SIZE]
        batch_items = [items[i] for i in batch_indices]
        raw_titles = [item["raw_title"] for item in batch_items]

        batch_num = batch_start // BATCH_SIZE + 1
        total_batches = (len(pending) + BATCH_SIZE - 1) // BATCH_SIZE
        logger.info(f"Batch {batch_num}/{total_batches}: {len(raw_titles)} başlık işleniyor...")

        keywords = generate_keywords_batch(client, raw_titles)

        # Sonuçları göster ve kaydet
        for idx, (item_idx, keyword) in enumerate(zip(batch_indices, keywords)):
            old_keyword = items[item_idx]["keyword"]
            raw = items[item_idx]["raw_title"]

            if keyword and keyword != old_keyword:
                print(f"  [{idx+1}] {raw[:60]}")
                print(f"       Eski: {old_keyword}")
                print(f"       Yeni: {keyword}")
                if not dry_run:
                    items[item_idx]["keyword"] = keyword
                    items[item_idx]["keyword_source"] = "claude"
                updated += 1
            else:
                print(f"  [{idx+1}] {raw[:60]}")
                print(f"       Keyword: {keyword} (değişmedi)")

    if not dry_run and updated > 0:
        queue["last_updated"] = datetime.now().isoformat()
        with open(QUEUE_FILE, "w", encoding="utf-8") as f:
            json.dump(queue, f, indent=2, ensure_ascii=False)
        print(f"\n{updated} keyword güncellendi → {QUEUE_FILE}")
    elif dry_run:
        print(f"\n[DRY RUN] {updated} keyword güncellenecekti.")
    else:
        print("\nDeğişiklik yok.")


def main():
    parser = argparse.ArgumentParser(description="Claude API ile jenerik keyword üret")
    parser.add_argument("--dry-run", action="store_true", help="Sadece göster, kaydetme")
    parser.add_argument("--limit",   type=int, default=0,  help="İlk N item'ı işle (test için)")
    args = parser.parse_args()

    process_queue(dry_run=args.dry_run, limit=args.limit)


if __name__ == "__main__":
    main()
