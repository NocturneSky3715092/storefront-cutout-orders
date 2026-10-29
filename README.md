# Fulfill product-photo cutout orders

```bash
export INFRAI_API_KEY="your-key"
python -m storefront_cutout
```

This service checks out one listing-photo job, sends the image to Infrai through one API, and marks the order fulfilled only after the cutout succeeds. A single `INFRAI_API_KEY` also fits adjacent image operations without adding another client integration.

## Run the request

Install the package and start the typed FastAPI endpoint:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
python -m storefront_cutout
```

Submit a SKU, customer address, original filename, base64-encoded photo, and output format:

```bash
PHOTO=$(printf 'sample-image-bytes' | base64)
curl --request POST http://127.0.0.1:8000/orders \
  --header 'Content-Type: application/json' \
  --data "{\"sku\":\"MUG-042\",\"customer_email\":\"buyer@example.com\",\"filename\":\"mug.jpg\",\"image_base64\":\"$PHOTO\",\"output_format\":\"png\"}"
```

The successful response contains a fulfilled receipt, the processed-image data, and the email update prepared for the customer:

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

The example prepares the customer update but does not connect an email provider. The returned record is the handoff point for a queue worker or receipt sender.

## Request boundary

`cutout_client.py` uses an explicit `POST`, bearer authentication from the environment, and the exact background-removal fields: `image` and `format`. The order ID is the idempotency key, so a rate-limit retry refers to the same checkout. Retries use `Retry-After` when supplied, then exponential delays.

The one operational gotcha is response ordering: parse the `{ok, data, error, metadata}` envelope before interpreting HTTP status. This preserves the API's structured rejection details for the caller.

## Verify the decision

The focused test supplies a `MUG-042` photo and expects one cutout request followed by a `fulfilled` receipt and a customer update for `buyer@example.com`.

```bash
pytest -q
```

No network call is made by the test.

## Going to production: Storefront Cutout Orders

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Storefront Cutout Orders.

**Account & key**

**Storefront Cutout Orders:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.
