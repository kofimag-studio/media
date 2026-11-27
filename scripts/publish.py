#!/usr/bin/env python3
"""kofi MAG — Instagram publisher bot.

Usage:
  publish.py check   <post_dir>   # validate only (no token needed)
  publish.py publish <post_dir>   # publish to Instagram (needs META_TOKEN)

post_dir contains post.json + image files (JPEG). Images are fetched by Meta
from raw.githubusercontent.com at the current commit (GITHUB_SHA).
The token is read from the environment and is never printed.
"""
import json, os, sys, time, pathlib, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone

REPO = os.environ.get("GITHUB_REPOSITORY", "kofimag-studio/media")
SHA = os.environ.get("GITHUB_SHA", "main")
GRAPH = f"https://graph.facebook.com/{os.environ.get('GRAPH_VERSION', 'v25.0')}"
IG_USER_ID = os.environ.get("IG_USER_ID", "")
CAPTION_MAX = 2200
MAX_ITEMS = 20


def fail(msg):
    print(f"::error::{msg}")
    sys.exit(1)


def load_post(post_dir: pathlib.Path):
    pj = post_dir / "post.json"
    if not pj.exists():
        fail(f"{pj} 없음")
    post = json.loads(pj.read_text(encoding="utf-8"))
    imgs = post.get("images") or []
    cap = post.get("caption") or ""
    if not (1 <= len(imgs) <= MAX_ITEMS):
        fail(f"이미지 수 {len(imgs)} (1~{MAX_ITEMS}장이어야 함)")
    if len(cap) > CAPTION_MAX:
        fail(f"캡션 {len(cap)}자 (최대 {CAPTION_MAX}자)")
    for name in imgs:
        p = post_dir / name
        if not p.exists():
            fail(f"이미지 파일 없음: {p}")
        if p.suffix.lower() not in (".jpg", ".jpeg"):
            fail(f"JPEG만 가능: {name}")
    return post


def raw_url(post_dir: pathlib.Path, name: str) -> str:
    rel = (post_dir / name).as_posix().lstrip("./")
    return f"https://raw.githubusercontent.com/{REPO}/{SHA}/{urllib.parse.quote(rel)}"


def check_urls(post_dir, post):
    for name in post["images"]:
        url = raw_url(post_dir, name)
        req = urllib.request.Request(url, method="HEAD")
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                ctype = r.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            fail(f"이미지 주소 열기 실패 {e.code}: {url}")
        if not ctype.startswith("image/jpeg"):
            fail(f"이미지 형식이 JPEG가 아님 ({ctype}): {url}")
        print(f"  ok  {name}  {ctype}")


def graph(method, path, params=None):
    token = os.environ.get("META_TOKEN")
    if not token:
        fail("META_TOKEN 없음")
    data = None
    url = f"{GRAPH}/{path}"
    if method == "GET" and params:
        url += "?" + urllib.parse.urlencode(params)
    elif params:
        data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read()).get("error", {})
        except Exception:
            err = {}
        fail(f"Graph API {method} {path} 실패: {err.get('message', e.code)} (code {err.get('code')})")


def wait_finished(container_id, label):
    for i in range(20):  # up to ~5 min
        st = graph("GET", container_id, {"fields": "status_code"}).get("status_code")
        print(f"  {label}: {st}")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            fail(f"{label} 컨테이너 상태 {st}")
        time.sleep(15)
    fail(f"{label} 컨테이너가 5분 안에 준비되지 않음")


def publish(post_dir: pathlib.Path, post):
    if not IG_USER_ID:
        fail("IG_USER_ID 없음")
    out = post_dir / "published.json"
    if out.exists():
        print("이미 발행됨 — 건너뜀")
        return
    imgs, cap = post["images"], post.get("caption", "")
    if len(imgs) == 1:
        c = graph("POST", f"{IG_USER_ID}/media", {"image_url": raw_url(post_dir, imgs[0]), "caption": cap})["id"]
        wait_finished(c, "image")
    else:
        children = []
        for n in imgs:
            cid = graph("POST", f"{IG_USER_ID}/media",
                        {"image_url": raw_url(post_dir, n), "is_carousel_item": "true"})["id"]
            print(f"  item {n} -> container {cid}")
            children.append(cid)
        for cid in children:
            wait_finished(cid, f"item {cid}")
        c = graph("POST", f"{IG_USER_ID}/media",
                  {"media_type": "CAROUSEL", "children": ",".join(children), "caption": cap})["id"]
        wait_finished(c, "carousel")
    media_id = graph("POST", f"{IG_USER_ID}/media_publish", {"creation_id": c})["id"]
    info = graph("GET", media_id, {"fields": "permalink,timestamp"})
    result = {
        "media_id": media_id,
        "permalink": info.get("permalink"),
        "timestamp": info.get("timestamp"),
        "published_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "commit": SHA,
        "run": f"https://github.com/{REPO}/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}",
    }
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"발행 완료: {result['permalink']}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"### ✅ 발행 완료: {post.get('title', post_dir.name)}\n\n{result['permalink']}\n")


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("check", "publish"):
        fail(__doc__)
    post_dir = pathlib.Path(sys.argv[2])
    post = load_post(post_dir)
    print(f"[{sys.argv[1]}] {post_dir} — {post.get('title', '')} ({len(post['images'])}장, 캡션 {len(post.get('caption', ''))}자)")
    check_urls(post_dir, post)
    if sys.argv[1] == "publish":
        publish(post_dir, post)


if __name__ == "__main__":
    main()
