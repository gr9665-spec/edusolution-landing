"""첫 화면의 팀 유튜브 영상 띠, 수치 한 줄, 영상 목록 동기화."""
import json

import pytest

from site_build import data, render
from tools import youtube_sync


def video(n=1, **over):
    return {"id": "abcdefghij%d" % n, "title": "영상 %d" % n, "channel": "팀", "published": "2026-12-%02d" % n, **over}


def test_video_strip_links_to_youtube_and_escapes_titles():
    html = render.video_strip([video(title='<b>"제목"</b>')])
    assert 'href="https://www.youtube.com/watch?v=abcdefghij1"' in html
    assert 'src="https://i.ytimg.com/vi/abcdefghij1/mqdefault.jpg"' in html
    assert "<b>" not in html and "&lt;b&gt;" in html
    assert render.video_strip([]) == ""


def test_video_strip_shows_no_titles_but_names_each_link():
    html = render.video_strip([video(title="긴 영상 제목")])
    assert 'alt="긴 영상 제목"' in html
    assert ">긴 영상 제목<" not in html


def test_video_strip_says_whose_youtube_it_is():
    html = render.video_strip([video()], {"name": "팀", "url": "https://www.youtube.com/@EDUSOLUTIONN"})
    assert "에듀솔루션 팀 유튜브" in html
    assert 'href="https://www.youtube.com/@EDUSOLUTIONN"' in html
    assert "에듀솔루션 팀 유튜브</span>" in render.video_strip([video()])


def test_video_strip_flows_with_a_hidden_copy_only_when_there_are_enough():
    few = render.video_strip([video(n) for n in (1, 2)])
    many = render.video_strip([video(n) for n in (1, 2, 3, 4)])
    assert "is-static" in few and "data-clone aria-hidden" not in few
    assert "is-flow" in many and 'data-clone aria-hidden="true"' in many
    assert many.count('tabindex="-1"') == 4


@pytest.mark.parametrize("bad", [{"id": "../x"}, {"id": 'a"onload="x1'}, {"title": ""}, {"channel": ""}])
def test_videos_data_rejects_unsafe_or_empty_values(bad):
    with pytest.raises(data.DataError):
        data.validate_videos([video(**bad)])


def test_stats_show_the_shared_basis_date_only_once():
    stats = [{"value": 9000, "label": "누적 수강생", "asOf": "2026-10"}, {"value": 8, "label": "운영 기간", "asOf": "2026-10"}]
    assert render.stats_strip(stats).count("2026.10 기준") == 1
    stats[1]["asOf"] = "2026-11"
    html = render.stats_strip(stats)
    assert "2026.10 기준" in html and "2026.11 기준" in html


FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns="http://www.w3.org/2005/Atom">
%s</feed>"""


def entry(vid, date, short=False):
    path = "shorts/%s" % vid if short else "watch?v=%s" % vid
    return ("<entry><yt:videoId>%s</yt:videoId><title>제목 %s</title><published>%sT00:00:00+00:00</published>"
            '<link rel="alternate" href="https://www.youtube.com/%s"/></entry>\n' % (vid, vid, date, path))


def test_sync_skips_shorts_and_takes_turns_between_channels():
    feeds = {
        "UCa": FEED % (entry("a1", "2026-12-09") + entry("as", "2026-12-08", short=True) + entry("a2", "2026-12-07")),
        "UCb": FEED % entry("b1", "2026-12-01"),
    }
    channels = [{"name": "가", "channelId": "UCa"}, {"name": "나", "channelId": "UCb"}]
    got = youtube_sync.collect(channels, [], feeds.__getitem__)
    assert [v["id"] for v in got] == ["a1", "b1", "a2"]
    assert got[1] == {"id": "b1", "title": "제목 b1", "channel": "나", "published": "2026-12-01"}


def test_sync_keeps_the_previous_videos_of_a_channel_that_fails():
    def fetch(cid):
        if cid == "UCb":
            raise OSError("HTTP 500")
        return FEED % entry("a1", "2026-12-09")

    previous = [{"id": "b9", "title": "예전 영상", "channel": "나", "published": "2026-11-01"}]
    channels = [{"name": "가", "channelId": "UCa"}, {"name": "나", "channelId": "UCb"}]
    assert [v["id"] for v in youtube_sync.collect(channels, previous, fetch)] == ["a1", "b9"]
