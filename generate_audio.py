import asyncio
import csv
import io
import os
import re
import urllib.parse
import urllib.request
import edge_tts

SHEET_ID = "1gSdP7ANHNdeCIBhGY2qPTebrQi3jUHPS63cyH2HWHwM"
SHEET_NAME = "words"
VOICE = "ja-JP-NanamiNeural"  # 남성 목소리로 바꾸려면 "ja-JP-KeitaNeural"
OUT_DIR = "audio"

CSV_URL = (
    f"https://docs.google.com/spreadsheets/d/{SHEET_ID}"
    f"/gviz/tq?tqx=out:csv&sheet={urllib.parse.quote(SHEET_NAME)}"
)


def fetch_words():
    req = urllib.request.Request(
        CSV_URL, headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(req, timeout=25) as res:
        text = res.read().decode("utf-8-sig")

    rows = list(csv.reader(io.StringIO(text)))
    if len(rows) < 2:
        return []

    header = [h.strip().lower() for h in rows[0]]
    id_idx = header.index("id") if "id" in header else 0
    reading_idx = header.index("reading") if "reading" in header else 4

    words = []
    seen = set()
    for r in rows[1:]:
        if len(r) <= max(id_idx, reading_idx):
            continue
        wid = r[id_idx].strip()
        reading = r[reading_idx].strip()
        if wid.isdigit() and reading and wid not in seen:
            seen.add(wid)
            words.append((wid, reading))
    return words


async def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    words = fetch_words()
    total = len(words)
    created = 0
    skipped = 0
    failed = []

    print(f"Loaded {total} words from Google Sheet.")

    for wid, reading in words:
        out_path = os.path.join(OUT_DIR, f"{wid}.mp3")
        if os.path.exists(out_path) and os.path.getsize(out_path) > 100:
            skipped += 1
            continue

        spoken = re.sub(r"\s*/\s*", "、", reading)
        tmp_path = out_path + ".tmp"
        ok = False

        for attempt in range(3):
            try:
                tts = edge_tts.Communicate(spoken, VOICE)
                await tts.save(tmp_path)
                if os.path.exists(tmp_path) and os.path.getsize(tmp_path) > 100:
                    os.replace(tmp_path, out_path)
                    ok = True
                    created += 1
                    if created % 25 == 0:
                        print(f"Progress: {created} new MP3 files created...")
                    await asyncio.sleep(0.15)
                    break
            except Exception as e:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
                if attempt == 2:
                    print(f"Failed #{wid} ({spoken}): {e}")
                await asyncio.sleep(1.5 * (attempt + 1))

        if not ok:
            failed.append(wid)

    print(
        f"Done! Total: {total}, Created: {created}, "
        f"Skipped(already exists): {skipped}, Failed: {len(failed)}"
    )


if __name__ == "__main__":
    asyncio.run(main())
