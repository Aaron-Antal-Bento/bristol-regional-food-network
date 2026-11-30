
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

# Customer Model Workers:

# Check requested quantities

# Reserve stock (add to database as reserved)

# Identify involved suppliers

# Delivery or collection options

# Create marketplace order

# Split into producer specific orders

# Confirm overall market order

# Update inventory and reserved stock



# Payment Model Workers:   
 
# ============================================================
# send-payment-for-validation
# ============================================================
"""
Task Name:
    Send payment details for validation

Zeebe Type:
    send-payment-for-validation

Inputs Expected:
    orderID
    cardholderName
    cardNumber
    expirationMonth
    expirationYear
    cvv
    billingZip

Responsibilities:
    - Send payment details to external payment provider.
    - Generate a payment identifier if needed.
    - Trigger/Publish Camunda message:
          payment-validated
      Correlation Key:
          orderID
    - Include payment result in message payload.

Outputs:
    paymentValidated (bool)
    paymentId
"""

# ============================================================
# calculate-market-commision
# ============================================================
"""
Task Name:
    Calculate 5% market commision

Zeebe Type:
    calculate-market-commision

Inputs Expected:
    orderTotal

Responsibilities:
    - Calculate marketplace commission.
    - Calculate producer payout amount.

Example:
    commission = orderTotal * 0.05
    producerAmount = orderTotal - commission

Outputs:
    commission
    producerAmount
"""

# ============================================================
# update-inventory-quantities
# ============================================================
"""
Task Name:
    Update Inventory Quantities

Zeebe Type:
    update-inventory-quantities

Used In:
    Single vendor path
    Multi vendor path

Inputs Expected:
    orderItems

Responsibilities:
    - Locate producer inventory system.
    - Reduce stock quantities for purchased items.
    - Validate stock availability.
    - Persist inventory updates.

Outputs:
    inventoryUpdated (bool)
"""

# ============================================================
# increment-vendor-index
# ============================================================
"""
Task Name:
    Increment Vendor Index / Select Vendor At Index

Zeebe Type:
    increment-vendor-index

Inputs Expected:
    vendorIndex
    vendors

Responsibilities:
    - Increment current vendor pointer.
    - Select current vendor from vendor list.
    - Determine whether all vendors processed.

Example:
    vendorIndex += 1

Outputs:
    vendorIndex
    currentVendor
    allVendorsProcessed (bool)
"""

# ============================================================
# pay-single-producer
# ============================================================
"""
Task Name:
    Pay Producer

Zeebe Type:
    pay-single-producer

Inputs Expected:
    orderID
    currentVendor
    producerAmount

Responsibilities:
    - Send payment request to payment service.
    - Transfer funds to producer.
    - Wait for asynchronous confirmation.

Important:
    BPMN expects a message:
        payment-validated
    Correlation Key:
        orderID

Message Payload:
        producerPaymentSuccessful

Outputs:
    producerPaymentSuccessful (bool)
"""

# ============================================================
# create-financial-audit
# ============================================================
"""
Task Name:
    Create Financial Audit Trail

Zeebe Type:
    create-financial-audit

Inputs Expected:
    orderID
    commission
    producerAmount
    paymentValidated

Responsibilities:
    - Create permanent audit record.
    - Store transaction information.
    - Record timestamps.
    - Record producer payouts.
    - Record marketplace commission.

Outputs:
    auditId
    auditCreated
"""

# ============================================================
# create-market-order
# ============================================================
"""
Task Name:
    Create Market Place Order

Zeebe Type:
    create-market-order

Inputs Expected:
    orderID
    customer information
    purchased items
    payment information
    auditId

Responsibilities:
    - Create final marketplace order record.
    - Store order in order database.
    - Mark order status as completed.
    - Associate audit trail.

Outputs:
    marketplaceOrderId
    orderCreated
"""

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
