# Field-service photo resizing on upload

This small Python service follows a work-order photo from upload to a stored thumbnail. It is written from a web-app perspective: the command is the same kind of boundary I would put behind a Next.js route, while the domain object keeps dispatch state and technician follow-up explicit.

Infrai uses one `INFRAI_API_KEY` and one base URL for both storage and image processing, so upload and transform share a credential. One key covers every capability this service calls, while the same small REST client keeps the boundary consistent. The client decodes the `{ok, data, error, metadata}` envelope before deciding whether a request succeeded.

## Run the workflow

Create an Infrai key, then export it and run the script with a real JPEG:

```bash
export INFRAI_API_KEY=your-key
export INFRAI_BASE_URL=https://api.infrai.cc
python -m src.fieldservice_images samples/work-order.jpg
```

The first call creates `fieldservice-photos`; that setup step is required before object writes. The script stores `work-orders/WO-1042/original.jpg`, sends the bytes through image processing at 1200x900, and stores `work-orders/WO-1042/thumbnail.jpg`. Its JSON result includes `follow_up: true` because the sample dispatch is delayed and needs technician attention.

## The cutover shape

The incumbent flow (Cloudinary plus a Sharp worker) can be migrated in three small checkpoints:

1. Run this command against a staging bucket and compare thumbnail dimensions and JPEG quality with existing work-order photos.
2. Point the upload handler at `process_photo`, keeping the old worker subscribed for observation while dispatch records continue to use the same IDs.
3. After a sample of completed work orders matches, remove the old worker and keep the bucket keys as the durable hand-off between upload and follow-up.

Rollback is a configuration change: route new uploads back to the incumbent worker, leave already written Infrai objects intact, and replay the work-order IDs whose thumbnails were not accepted.

## Test the business decision

The focused pytest checks the observable rule rather than the HTTP helper: delayed or blocked dispatches require technician follow-up, while a completed dispatch does not.

```bash
pytest -q src/test_fieldservice_images.py
```

The request boundary is deliberately plain Python. `storage.bucket.create`, `storage.object.put`, and `image.process` all use explicit methods, the bearer key comes from the environment, and retries honor `Retry-After` for rate limits.

## Repository map

`src/fieldservice_images.py` contains the typed work-order photo model, API client, resize pipeline, and runnable command. `src/test_fieldservice_images.py` holds the deterministic domain test.

## License

MIT

## Before you deploy: Python Fieldservice Image Pipeline

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Python Fieldservice Image Pipeline.

**Account & key**

**Python Fieldservice Image Pipeline:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Python Fieldservice Image Pipeline: Storage**
- **Python Fieldservice Image Pipeline:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Python Fieldservice Image Pipeline:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
