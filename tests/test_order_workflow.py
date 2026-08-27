import base64
import asyncio

from storefront_cutout.order_workflow import CheckoutRequest, OrderState, OrderWorkflow


class RecordingRemover:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def remove_background(
        self, image: bytes, *, filename: str, order_id: str, format: str
    ) -> dict[str, object]:
        self.calls.append(
            {"image": image, "filename": filename, "order_id": order_id, "format": format}
        )
        return {"id": "img_ready", "format": format}


def test_checkout_fulfills_order_after_cutout_and_prepares_update() -> None:
    remover = RecordingRemover()
    workflow = OrderWorkflow(remover)
    request = CheckoutRequest(
        sku="MUG-042",
        customer_email="buyer@example.com",
        filename="mug.jpg",
        image_base64=base64.b64encode(b"product-photo").decode(),
        output_format="png",
    )

    result = asyncio.run(workflow.checkout(request))

    assert result.receipt.state is OrderState.FULFILLED
    assert result.receipt.sku == "MUG-042"
    assert result.processed_image == {"id": "img_ready", "format": "png"}
    assert result.customer_update.recipient == "buyer@example.com"
    assert remover.calls == [
        {
            "image": b"product-photo",
            "filename": "mug.jpg",
            "order_id": result.receipt.order_id,
            "format": "png",
        }
    ]
