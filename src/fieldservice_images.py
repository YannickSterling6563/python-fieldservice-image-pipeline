import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict

BASE_URL = os.environ.get("INFRAI_BASE_URL", "https://api.infrai.cc")
API_KEY = os.environ.get("INFRAI_API_KEY")
BUCKET = os.environ.get("INFRAI_BUCKET", "fieldservice-photos")


class InfraiError(RuntimeError):
    pass


class InfraiClient:
    def __init__(self, base_url: str = BASE_URL, key: str | None = API_KEY):
        if not key:
            raise ValueError("Set INFRAI_API_KEY before running the example")
        self.base_url, self.key = base_url.rstrip("/"), key

    def call(self, method: str, path: str, body: Dict[str, Any] | None = None) -> Any:
        payload = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(
            self.base_url + path,
            data=payload,
            method=method,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        for attempt in range(4):
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    envelope = json.loads(response.read().decode())
                    status = response.status
                    retry_after = response.headers.get("Retry-After")
            except urllib.error.HTTPError as exc:
                envelope = json.loads(exc.read().decode())
                status = exc.code
                retry_after = exc.headers.get("Retry-After")
            if not envelope.get("ok"):
                if status == 429 and attempt < 3:
                    time.sleep(float(retry_after or 2 ** attempt))
                    continue
                error = envelope.get("error") or {}
                raise InfraiError(f"{error.get('code', 'REQUEST_FAILED')}: {error.get('message', 'request rejected')}")
            return envelope.get("data")
        raise InfraiError("request retry limit reached")

    def ensure_bucket(self) -> None:
        self.call("POST", "/v1/storage/bucket/create", {"name": BUCKET})

    def put(self, key: str, data: bytes, content_type: str) -> Any:
        # Capability used by this workflow: storage.object.put.
        return self.call("PUT", f"/v1/storage/object/put/{BUCKET}/{key}", {
            "data_base64": base64.b64encode(data).decode(),
            "content_type": content_type,
        })

    def resize(self, data: bytes, width: int, height: int) -> Any:
        return self.call("POST", "/v1/image/process", {
            "image": base64.b64encode(data).decode(),
            "ops": [{
                "op": "resize",
                "width": width,
                "height": height,
                "fit": "cover",
                "enlarge": False,
            }],
            "format": "jpeg",
            "store": False,
        })


@dataclass(frozen=True)
class WorkOrderPhoto:
    work_order_id: str
    technician_id: str
    dispatch_status: str
    follow_up_required: bool


def needs_follow_up(photo: WorkOrderPhoto) -> bool:
    return photo.follow_up_required or photo.dispatch_status in {"delayed", "blocked"}


def process_photo(client: InfraiClient, photo: WorkOrderPhoto, image: bytes) -> Dict[str, Any]:
    client.ensure_bucket()
    original_key = f"work-orders/{photo.work_order_id}/original.jpg"
    client.put(original_key, image, "image/jpeg")
    transformed = client.resize(image, 1200, 900)
    thumb = base64.b64decode(transformed["data_base64"])
    thumb_key = f"work-orders/{photo.work_order_id}/thumbnail.jpg"
    client.put(thumb_key, thumb, "image/jpeg")
    return {"work_order_id": photo.work_order_id, "thumbnail_key": thumb_key, "follow_up": needs_follow_up(photo)}


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m src.fieldservice_images path/to/photo.jpg")
    photo = WorkOrderPhoto("WO-1042", "tech-17", "delayed", True)
    with open(sys.argv[1], "rb") as handle:
        result = process_photo(InfraiClient(), photo, handle.read())
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
