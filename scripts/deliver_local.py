#!/usr/bin/env python3
"""Studio → media repo delivery helper (run by an operator's Claude Code).

Usage:
  deliver_local.py <post_doc.json> <assets_dir> <repo_root> [folder]

- post_doc.json : a `posts` document exported from the kofi MAG studio (ArtifactData out_dir)
- assets_dir    : folder holding the post's assets saved as <asset_id>.<ext>
- folder        : media/posts/<folder> (defaults to post.delivery.folder, else YYYY-MM-DD_<doc id>)

Writes NN.jpg (JPEG q95, RGB) in carousel order and post.json with status "ready".
Prints the folder name. Does not commit or push.
"""
import json, sys, pathlib, re
from datetime import date
from PIL import Image

doc_path, assets_dir, repo = map(pathlib.Path, sys.argv[1:4])
doc = json.loads(doc_path.read_text(encoding="utf-8"))
post = doc.get("data", doc)  # out_dir files may wrap the body
folder = (sys.argv[4] if len(sys.argv) > 4 else None) or (post.get("delivery") or {}).get("folder") \
    or f"{date.today().isoformat()}_{re.sub(r'[^A-Za-z0-9-]+', '-', doc_path.stem)}"
dest = repo / "posts" / folder
dest.mkdir(parents=True, exist_ok=True)

images = post.get("images") or []
if not 1 <= len(images) <= 20:
    sys.exit(f"이미지 수 {len(images)} — 1~20장이어야 함")
names = []
for i, im in enumerate(images, 1):
    src = next(iter(sorted(assets_dir.glob(im["asset"] + ".*"))), None)
    if not src:
        sys.exit(f"자산 파일 없음: {im['asset']}")
    out = dest / f"{i:02d}.jpg"
    img = Image.open(src)
    if img.format == "JPEG" and img.mode == "RGB":
        out.write_bytes(src.read_bytes())          # keep original bytes
    else:
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGBA"); bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[-1]); img = bg
        img.convert("RGB").save(out, "JPEG", quality=95, subsampling=0, optimize=True)
    names.append(out.name)

# remove stale numbered images beyond the new count
for old in dest.glob("[0-9][0-9].jpg"):
    if old.name not in names:
        old.unlink()

caption = post.get("caption") or ""
if len(caption) > 2200:
    sys.exit(f"캡션 {len(caption)}자 — 2200자 초과")
pj = {"id": folder, "title": post.get("title", ""), "status": "ready",
      "images": names, "caption": caption, "studio_doc": doc_path.stem}
(dest / "post.json").write_text(json.dumps(pj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(folder)
