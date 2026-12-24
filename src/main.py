"""Daily entry point: pick a verse, render the short video, publish to every platform
for which credentials are present in the environment. Missing credentials for a
platform simply skip that platform (so you can enable them one at a time).

Per-platform results are written to state/last_run.json, and the process exits non-zero
if any attempted upload failed, so a broken platform shows up as a red run in GitHub
(and triggers GitHub's failure e-mail) instead of a silent green one."""
import datetime as dt
import json
import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_video import build_video
from download_fonts import ensure_fonts
from fetch_verse import pick_verse

LAST_RUN_FILE = Path(__file__).resolve().parent.parent / "state" / "last_run.json"


def _try(results: dict, label: str, fn) -> None:
    try:
        fn()
        results[label] = {"status": "ok"}
        print(f"[ok] {label}")
    except Exception as exc:
        results[label] = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"[:500]}
        print(f"[FAILED] {label}")
        traceback.print_exc()


def main() -> None:
    ensure_fonts()
    verse = pick_verse()
    print(f"Selected verse: {verse['surah_name_en']} {verse['surah_number']}:{verse['ayah_in_surah']}")

    video_path = build_video(verse)
    print(f"Video rendered: {video_path}")

    results: dict = {}

    if os.environ.get("YOUTUBE_REFRESH_TOKEN"):
        from upload_youtube import upload_short
        _try(results, "youtube", lambda: upload_short(str(video_path), verse))
    else:
        results["youtube"] = {"status": "skipped"}

    if os.environ.get("IG_ACCESS_TOKEN"):
        from upload_instagram import upload_reel
        _try(results, "instagram", lambda: upload_reel(str(video_path), verse))
    else:
        results["instagram"] = {"status": "skipped"}

    if os.environ.get("TIKTOK_ACCESS_TOKEN"):
        from upload_tiktok import upload_video
        _try(results, "tiktok", lambda: upload_video(str(video_path), verse))
    else:
        results["tiktok"] = {"status": "skipped"}

    LAST_RUN_FILE.parent.mkdir(parents=True, exist_ok=True)
    LAST_RUN_FILE.write_text(
        json.dumps(
            {
                "time_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                "verse": f"{verse['surah_name_en']} {verse['surah_number']}:{verse['ayah_in_surah']}",
                "results": results,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    statuses = [r["status"] for r in results.values()]
    if "failed" in statuses or "ok" not in statuses:
        sys.exit(1)


if __name__ == "__main__":
    main()
