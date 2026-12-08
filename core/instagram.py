"""Upload media to Cloudinary and publish it to one Instagram account."""
import time

import requests

from .common import E, GRAPH, ok


def upload(path, kind):
    res = "video" if kind == "reel" else "image"
    with open(path, "rb") as fh:
        r = requests.post(f"https://api.cloudinary.com/v1_1/{E['CLOUDINARY_CLOUD_NAME']}/{res}/upload",
                          data={"upload_preset": E["CLOUDINARY_UPLOAD_PRESET"]}, files={"file": fh}, timeout=600)
    return ok(r)["secure_url"]


def publish(kind, url, caption, ig_user_id, access_token):
    p = {"caption": caption, "access_token": access_token}
    p.update({"media_type": "REELS", "video_url": url} if kind == "reel" else {"image_url": url})
    cid = ok(requests.post(f"{GRAPH}/{ig_user_id}/media", data=p, timeout=60))["id"]
    for _ in range(40):  # wait for Instagram to finish processing
        s = ok(requests.get(f"{GRAPH}/{cid}", params={"fields": "status_code", "access_token": access_token}, timeout=30))
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") == "ERROR":
            raise RuntimeError("Instagram could not process the media")
        time.sleep(15)
    return ok(requests.post(f"{GRAPH}/{ig_user_id}/media_publish",
                            data={"creation_id": cid, "access_token": access_token}, timeout=60))["id"]
