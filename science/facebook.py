"""Publish a Reel to a Facebook Page from a public video URL."""
import requests

from core.common import GRAPH, ok


def publish_reel(video_url, caption, page_id, token):
    start = ok(requests.post(f"{GRAPH}/{page_id}/video_reels",
                             data={"upload_phase": "start", "access_token": token}, timeout=60))
    ok(requests.post(start["upload_url"],
                     headers={"Authorization": f"OAuth {token}", "file_url": video_url}, timeout=600))
    ok(requests.post(f"{GRAPH}/{page_id}/video_reels",
                     data={"upload_phase": "finish", "video_id": start["video_id"], "video_state": "PUBLISHED",
                           "description": caption, "access_token": token}, timeout=60))
    return start["video_id"]
