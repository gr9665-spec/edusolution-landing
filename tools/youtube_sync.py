"""에듀솔루션 팀 유튜브 채널의 최신 영상을 data/videos.json 에 적는다. 첫 화면의 흐르는 영상 띠가 이 파일을 쓴다.

사용법(저장소 루트):  python tools/youtube_sync.py
유튜브가 채널마다 공개하는 RSS 목록을 읽는다(로그인·API 키 없음). 채널 목록은 data/video_channels.json.
한 채널을 못 읽으면 그 채널은 전에 받아 둔 영상을 그대로 둔다. 표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Callable, Mapping, Sequence

ROOT = Path(__file__).resolve().parent.parent
FEED_URL = "https://www.youtube.com/feeds/videos.xml?channel_id=%s"
PER_CHANNEL = 12
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}


def fetch_feed(channel_id: str) -> str:
    request = urllib.request.Request(FEED_URL % channel_id, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in (1, 2, 3):
        try:
            with urllib.request.urlopen(request, timeout=30) as resp:
                return resp.read(2 * 1024 * 1024).decode("utf-8")
        except OSError:        # 유튜브 RSS는 가끔 404·500을 냈다가 곧 돌아온다
            if attempt == 3:
                raise
            time.sleep(3 * attempt)


def parse_feed(xml: str, channel: str) -> list:
    """긴 영상만(쇼츠 제외) 최신순으로 PER_CHANNEL개."""
    videos = []
    for item in ET.fromstring(xml.encode("utf-8")).findall("a:entry", NS):
        link = item.find("a:link", NS)
        if link is not None and "/shorts/" in link.get("href", ""):
            continue
        videos.append({
            "id": item.findtext("yt:videoId", "", NS),
            "title": item.findtext("a:title", "", NS).strip(),
            "channel": channel,
            "published": item.findtext("a:published", "", NS)[:10],
        })
    videos.sort(key=lambda v: v["published"], reverse=True)
    return videos[:PER_CHANNEL]


def collect(channels: Sequence[Mapping], previous: Sequence[Mapping], fetch: Callable = fetch_feed) -> list:
    """채널들을 한 편씩 번갈아 섞는다(같은 채널이 몰려 보이지 않게)."""
    per_channel = []
    for ch in channels:
        try:
            videos = parse_feed(fetch(ch["channelId"]), ch["name"])
        except (OSError, ET.ParseError) as exc:
            print("%s 채널을 읽지 못해 이전 목록을 씁니다: %s" % (ch["name"], exc), file=sys.stderr)
            videos = []
        per_channel.append(videos or [dict(v) for v in previous if v["channel"] == ch["name"]])
    return [videos[i] for i in range(PER_CHANNEL) for videos in per_channel if i < len(videos)]


def main(root: Path = ROOT) -> None:
    target = root / "data" / "videos.json"
    channels = json.loads((root / "data" / "video_channels.json").read_text(encoding="utf-8"))
    previous = json.loads(target.read_text(encoding="utf-8")) if target.exists() else []
    videos = collect(channels, previous)
    target.write_bytes((json.dumps(videos, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print("영상 %d개" % len(videos))


if __name__ == "__main__":
    main()
