"""
Tam Araştırma Pipeline'ı.

product_queue.json'daki pending keyword'leri sırayla işler:
  1. Keyword'ü al (Claude API tarafından temizlenmiş)
  2. xray_csv_automation.py ile Xray'i çalıştır → XLSX indir
  3. score_xray_results.py ile skorla
  4. research_tracker.json'a kaydet → Excel'i yenile
  5. Keyword'ü "done" olarak işaretle

Kullanım:
    python scripts/run_pipeline.py                    # kuyruktaki tüm pending
    python scripts/run_pipeline.py --limit 3          # ilk 3 keyword
    python scripts/run_pipeline.py --keyword "golf rangefinder"  # tek keyword
    python scripts/run_pipeline.py --status           # kuyruk durumunu göster
"""

import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json
import os
import argparse
import logging
import importlib.util
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent.parent
QUEUE_FILE = BASE_DIR / "data" / "product_queue.json"
RESULTS_DIR = BASE_DIR / "data" / "xray_results"
LOG_DIR = BASE_DIR / "data" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_DIR / "run_pipeline.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


def load_queue() -> dict:
    with open(QUEUE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_queue(queue: dict):
    queue["last_updated"] = datetime.now().isoformat()
    with open(QUEUE_FILE, "w", encoding="utf-8") as f:
        json.dump(queue, f, indent=2, ensure_ascii=False)


def mark_status(queue: dict, category: str, subcategory: str, keyword: str, status: str):
    """Kuyruktaki bir item'ın statusunu güncelle."""
    for item in queue["items"]:
        if (item["category"] == category and
                item["subcategory"] == subcategory and
                item["keyword"] == keyword):
            item["status"] = status
            item["processed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            break


def get_latest_xray_json() -> str | None:
    """data/xray_results/ içindeki en son JSON dosyasını bul."""
    import glob
    import os
    files = glob.glob(str(RESULTS_DIR / "xray_*.json"))
    if not files:
        return None
    return max(files, key=os.path.getmtime)


def load_module(name: str, path: Path):
    """Bir Python script'ini modül olarak yükle."""
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_xray(keyword: str) -> bool:
    """
    xray_csv_automation.py'ı çalıştır.
    process_keyword() fonksiyonunu doğrudan çağırır.

    Returns:
        True: başarılı, False: başarısız
    """
    logger.info(f"Xray başlatılıyor: '{keyword}'")
    try:
        xray_mod = load_module(
            "xray_csv_automation",
            BASE_DIR / "scripts" / "xray_csv_automation.py"
        )
        log_dir = xray_mod.ensure_dirs()
        xray_logger = xray_mod.setup_logging(log_dir)

        result = xray_mod.process_keyword(keyword, xray_logger, first_keyword=True)
        if result:
            logger.info(f"Xray tamamlandı: {result.get('product_count', 0)} ürün")
            return True
        else:
            logger.error(f"Xray başarısız: {keyword}")
            return False
    except Exception as e:
        logger.error(f"Xray hatası: {e}", exc_info=True)
        return False


def run_scoring(category: str, subcategory: str) -> dict | None:
    """
    En son Xray JSON'unu score et ve tracker'a kaydet.

    Returns:
        Analiz sonucu dict veya None
    """
    json_path = get_latest_xray_json()
    if not json_path:
        logger.error("Xray JSON bulunamadı")
        return None

    logger.info(f"Skorlanıyor: {json_path}")
    try:
        score_mod = load_module(
            "score_xray_results",
            BASE_DIR / "scripts" / "score_xray_results.py"
        )
        result = score_mod.score_file(json_path)
        score_mod.print_result(result)
        score_mod.save_to_tracker(result, category, subcategory)
        return result
    except Exception as e:
        logger.error(f"Skorlama hatası: {e}", exc_info=True)
        return None


def process_item(item: dict, first: bool = True) -> bool:
    """
    Tek bir kuyruk item'ını işle.

    Returns:
        True: başarılı
    """
    keyword    = item["keyword"]
    category   = item["category"]
    subcategory = item["subcategory"]

    print(f"\n{'='*60}")
    print(f"KEYWORD    : {keyword}")
    print(f"KATEGORİ   : {category} > {subcategory}")
    print(f"{'='*60}")

    # 1. Xray çalıştır
    ok = run_xray(keyword)
    if not ok:
        logger.error(f"Xray başarısız, atlanıyor: {keyword}")
        return False

    # 2. Skorla + tracker'a kaydet
    result = run_scoring(category, subcategory)
    if not result:
        logger.error(f"Skorlama başarısız: {keyword}")
        return False

    logger.info(
        f"TAMAMLANDI: {keyword} → "
        f"{result['verdict']} ({result['score']}/100)"
    )
    return True


def show_status():
    """Kuyruk durumunu göster."""
    queue = load_queue()
    items = queue.get("items", [])
    pending  = [i for i in items if i["status"] == "pending"]
    running  = [i for i in items if i["status"] == "running"]
    done     = [i for i in items if i["status"] == "done"]
    failed   = [i for i in items if i["status"] == "failed"]

    print(f"\nKuyruk Durumu — {QUEUE_FILE.name}")
    print(f"  Toplam  : {len(items)}")
    print(f"  Pending : {len(pending)}")
    print(f"  Running : {len(running)}")
    print(f"  Done    : {len(done)}")
    print(f"  Failed  : {len(failed)}")

    if pending:
        print(f"\nSıradaki 5 keyword:")
        for item in pending[:5]:
            print(f"  → {item['keyword']:<45} ({item['category']} > {item['subcategory']})")


def main():
    parser = argparse.ArgumentParser(description="Tam araştırma pipeline'ı")
    parser.add_argument("--limit",   type=int, default=0,   help="Kaç keyword işlensin (0=hepsi)")
    parser.add_argument("--keyword", help="Tek keyword çalıştır")
    parser.add_argument("--status",  action="store_true",   help="Kuyruk durumunu göster")
    args = parser.parse_args()

    if args.status:
        show_status()
        return

    queue = load_queue()
    items = queue.get("items", [])

    if args.keyword:
        # Manuel tek keyword — kategori/subcat bilgisini kullanıcıdan almadan çalıştır
        # Kuyruktaki item'ı bul
        target = next(
            (i for i in items if i["keyword"].lower() == args.keyword.lower()),
            None
        )
        if not target:
            print(f"'{args.keyword}' kuyruğunda bulunamadı.")
            print("Kuyruktan bağımsız çalıştırmak için doğrudan xray_csv_automation.py kullanın.")
            return
        pending_items = [target]
    else:
        pending_items = [i for i in items if i["status"] == "pending"]
        if args.limit > 0:
            pending_items = pending_items[:args.limit]

    if not pending_items:
        print("İşlenecek pending keyword yok.")
        show_status()
        return

    print(f"\n{len(pending_items)} keyword işlenecek.")
    print("BAŞLAMADAN ÖNCE: Chrome kapalı olmalı, mouse'a dokunma.\n")
    input("Hazır olunca ENTER'a bas...")

    success = 0
    fail = 0

    for i, item in enumerate(pending_items):
        # Statusu "running" yap
        mark_status(queue, item["category"], item["subcategory"], item["keyword"], "running")
        save_queue(queue)

        ok = process_item(item, first=(i == 0))

        if ok:
            mark_status(queue, item["category"], item["subcategory"], item["keyword"], "done")
            success += 1
        else:
            mark_status(queue, item["category"], item["subcategory"], item["keyword"], "failed")
            fail += 1

        save_queue(queue)

        # Sonraki keyword için Chrome'u kapat ve bekle
        if i < len(pending_items) - 1:
            logger.info("Sonraki keyword için 10 saniye bekleniyor...")
            import time
            time.sleep(10)

    print(f"\n{'='*60}")
    print(f"PIPELINE TAMAMLANDI")
    print(f"  Başarılı : {success}")
    print(f"  Başarısız: {fail}")
    print(f"{'='*60}")
    show_status()


if __name__ == "__main__":
    main()
