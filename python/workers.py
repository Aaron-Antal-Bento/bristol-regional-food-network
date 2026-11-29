
"""
Job worker for retrieving the marketplace product catalogue.
"""

from camunda_orchestration_sdk import (
    CamundaAsyncClient,
    ConnectedJobContext,
    WorkerConfig,
)


async def request_product_catalogue(
    job: ConnectedJobContext,
) -> dict[str, object]:

    job.log.info(
        f"Processing request-product-catalogue job: {job.job_key}"
    )

    # Small sample product catalogue
    products = [
        {
        "id": 1,
        "name": "Milk",
        "quantity": 2,
        "reserved": 0,
        "price": 1.65
        },
        {
        "id": 2,
        "name": "Bread",
        "quantity": 1,
        "reserved": 0,
        "price": 1.20
        },
        {
        "id": 3,
        "name": "Eggs",
        "quantity": 12,
        "reserved": 0,
        "price": 2.50
        },
        {
        "id": 4,
        "name": "Cheese",
        "quantity": 1,
        "reserved": 0,
        "price": 3.75
        },
        {
        "id": 5,
        "name": "Apples",
        "quantity": 6,
        "reserved": 0,
        "price": 2.00
        },
        {
        "id": 6,
        "name": "Pasta",
        "quantity": 3,
        "reserved": 0,
        "price": 0.95
        },
    ]

    job.log.info("Product catalogue retrieved successfully.")

    # Return the catalogue and retrieval confirmation
    return {
        "catalogueReceived": True,
        "productCatalogue": products,
    }


def register_workers(client: CamundaAsyncClient) -> None:
    """Register the product catalogue worker."""

    client.create_job_worker(
        config=WorkerConfig(
            job_type="request-product-catalogue",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="request-product-catalogue-worker",
        ),
        callback=request_product_catalogue,
    )
