"""오사카 여행 유튜브 최신 영상 목록을 videos.json으로 저장한다.
YT_API_KEY 환경변수가 있으면 YouTube Data API를, 없으면 yt-dlp 검색(업로드 날짜순)을 쓴다."""
import json, os, re, subprocess, sys, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta

GROUPS = [
    ("오사카 여행 최신", "오사카 여행 브이로그"),
    ("오사카 당일치기", "오사카 당일치기"),
    ("도톤보리 · 난바 맛집", "도톤보리 난바 맛집"),
    ("오사카 스시 · 오마카세", "오사카 스시 맛집"),
    ("구로몬 시장 · 신세카이", "구로몬시장 신세카이"),
    ("우메다 · 텐진바시", "우메다 맛집"),
    ("팬스타 크루즈", "팬스타 크루즈 오사카"),
    ("간사이공항 이동", "간사이공항 난바 가는법"),
]
PER = 8
HANGUL = re.compile(r"[가-힣]")
VID = re.compile(r"^[A-Za-z0-9_-]{11}$")

def via_api(q, key):
    after = (datetime.now(timezone.utc) - timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%SZ")
    url = "https://www.googleapis.com/youtube/v3/search?" + urllib.parse.urlencode({
        "part": "snippet", "q": q, "type": "video", "order": "date", "maxResults": 25,
        "relevanceLanguage": "ko", "regionCode": "KR", "publishedAfter": after, "key": key})
    with urllib.request.urlopen(url, timeout=30) as r:
        data = json.load(r)
    out = []
    for it in data.get("items", []):
        s = it["snippet"]
        out.append({"id": it["id"]["videoId"], "title": s["title"], "channel": s["channelTitle"],
                    "date": s["publishedAt"][:10]})
    return out

def via_ytdlp(q):
    res = subprocess.run(["yt-dlp", "--flat-playlist", "-J", "--no-warnings", "--playlist-end", "40",
                          "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": q, "sp": "CAI="})],
                         capture_output=True, text=True, timeout=180)
    if res.returncode != 0:
        print(res.stderr[-500:], file=sys.stderr)
        return []
    out = []
    for e in json.loads(res.stdout).get("entries") or []:
        if not e:
            continue
        d = e.get("duration")
        if d and d < 60:  # 쇼츠 제외
            continue
        ts = e.get("timestamp") or e.get("release_timestamp")
        out.append({"id": e.get("id", ""), "title": e.get("title") or "", "channel": e.get("channel") or e.get("uploader") or "",
                    "date": datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d") if ts else "",
                    "dur": int(d) if d else None, "views": e.get("view_count")})
    return out

def main():
    key = os.environ.get("YT_API_KEY", "").strip()
    seen, groups = set(), []
    for name, q in GROUPS:
        try:
            items = via_api(q, key) if key else via_ytdlp(q)
        except Exception as ex:
            print(f"{q}: {ex}", file=sys.stderr)
            items = []
        picked = []
        for v in items:
            if not VID.match(v["id"]) or v["id"] in seen or not HANGUL.search(v["title"]):
                continue
            seen.add(v["id"])
            picked.append(v)
            if len(picked) >= PER:
                break
        if picked:
            groups.append({"name": name, "query": q, "items": picked})
    if not groups:
        print("영상을 하나도 못 가져와서 기존 목록을 유지합니다.", file=sys.stderr)
        sys.exit(0)
    kst = timezone(timedelta(hours=9))
    with open("videos.json", "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now(kst).strftime("%Y-%m-%d %H:%M"), "source": "api" if key else "yt-dlp",
                   "groups": groups}, f, ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
