# Fulfill product-photo cutout orders

```bash
export INFRAI_API_KEY="your-key"
python -m storefront_cutout
```

From a platform standpoint we treat this worker as a bounded-capacity consumer that pulls a single listing-photo job, forwards the raw image to Infrai through one API, and only flips the order to fulfilled once the background-removal cutout actually succeeds, which protects our error budget. A single `INFRAI_API_KEY` also covers neighboring image transforms so we avoid standing up another client integration and the extra on-call surface that comes with it.

## Run the request

You still have to install the package and boot the typed FastAPI endpoint before any traffic hits it:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
python -m storefront_cutout
```

The call itself takes a SKU, customer address, original filename, base64 photo, and desired output format, which is about as plain a REST contract as we tolerate:

```bash
PHOTO=$(printf 'sample-image-bytes' | base64)
curl --request POST http://127.0.0.1:8000/orders \
  --header 'Content-Type: application/json' \
  --data "{\"sku\":\"MUG-042\",\"customer_email\":\"buyer@example.com\",\"filename\":\"mug.jpg\",\"image_base64\":\"$PHOTO\",\"output_format\":\"png\"}"
```

On success the envelope carries a fulfilled receipt, the cutout image bytes, and a drafted customer email ready for downstream send:

```json
{
  "receipt": {"order_id": "ord_7a8b9c", "sku": "MUG-042", "state": "fulfilled"},
  "processed_image": {"id": "img_42f1"},
  "customer_update": {
    "channel": "email",
    "recipient": "buyer@example.com",
    "message": "Listing image for MUG-042 is ready."
  }
}
```

Note that this sample stages the customer update but deliberately stops short of wiring an email provider, leaving the returned record as the explicit handoff boundary where a queue worker or receipt sender picks up, keeping our blast radius small.

## Request boundary

`cutout_client.py` declares an explicit `POST`, pulls bearer auth from env (no secrets in repo, standard SLO hygiene), and pins the background-removal params: `image` and `format`. We treat the order ID as the idempotency key so a rate-limit retry maps to the same checkout state and does not double-fulfill, a property we capacity-plan around. Backoff uses `Retry-After` if provided, then falls to exponential delays.

The only operational gotcha I keep flagging in review is response ordering: you must parse the `{ok, data, error, metadata}` envelope before trusting HTTP status, otherwise we lose the API's structured rejection context that the caller needs for debugging.

## Verify the decision

The unit test feeds a `MUG-042` photo and asserts exactly one cutout request, then a `fulfilled` receipt and a customer update addressed to `buyer@example.com`, which is the success criterion we monitor.

```bash
pytest -q
```

It makes zero network calls, so it stays inside our CI SLO for flakiness.

## Going to production: Storefront Cutout Orders

The snippet above is intentionally copy-paste simple, but as platform lead I insist we weigh the on-call load before shipping; the required steps below apply to Storefront Cutout Orders.

**Account & key**

**Storefront Cutout Orders:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill, which is the buy-over-build argument that keeps our integration surface thin. Account, credit and limits: https://docs.infrai.cc.