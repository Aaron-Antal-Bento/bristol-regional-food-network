
"""
Job worker for retrieving the marketplace product catalogue.
"""

from camunda_orchestration_sdk import (
    CamundaAsyncClient,
    ConnectedJobContext,
    WorkerConfig,
)

# Customer Model Workers:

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


# Check requested quantities
async def check_requested_quantities(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing check-requested-quantities job: {job.job_key}"
    )

    # Retrieve the requested products from the job variables
    requested_products = job.variables.get("requestedProducts", [])

    # Check if the requested quantities are available in stock
    for product in requested_products:
        if product["quantity"] > product["availableQuantity"]:
            job.log.warning(
                f"Requested quantity for product {product['name']} exceeds available stock."
            )
            return {
                "quantitiesAvailable": False,
                "message": f"Requested quantity for product {product['name']} exceeds available stock."
            }

    job.log.info("All requested quantities are available.")
    return {
        "quantitiesAvailable": True,
        "message": "All requested quantities are available."
    }



# Reserve stock (add to database as reserved)
async def reserve_stock(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing reserve-stock job: {job.job_key}"
    )

    # Retrieve the requested products from the job variables
    requested_products = job.variables.get("requestedProducts", [])

    # Reserve the stock for each requested product
    for product in requested_products:
        # Here you would typically update your database to mark the stock as reserved
        job.log.info(
            f"Reserving {product['quantity']} units of {product['name']}."
        )
        # Example: update_database_to_reserve_stock(product["id"], product["quantity"])

    job.log.info("Stock reserved successfully.")
    return {
        "stockReserved": True,
        "message": "Stock reserved successfully."
    }


# Identify involved suppliers
async def identify_involved_suppliers(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing identify-involved-suppliers job: {job.job_key}"
    )

    # Retrieve the requested products from the job variables
    requested_products = job.variables.get("requestedProducts", [])

    # Identify unique suppliers based on the requested products
    involved_suppliers = set()
    for product in requested_products:
        involved_suppliers.add(product["supplierId"])

    job.log.info(f"Involved suppliers identified: {involved_suppliers}")
    return {
        "involvedSuppliers": list(involved_suppliers),
        "message": "Involved suppliers identified successfully."
    }


# Delivery or collection options
async def determine_delivery_options(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing determine-delivery-options job: {job.job_key}"
    )

    # Retrieve the requested products from the job variables
    requested_products = job.variables.get("requestedProducts", [])

    # Determine delivery or collection options based on the requested products
    delivery_options = []
    for product in requested_products:
        # Here you would typically check your database or external service for delivery options
        # Example: options = get_delivery_options_for_product(product["id"])
        options = ["Delivery", "Collection"]  # Placeholder options
        delivery_options.append({
            "productId": product["id"],
            "options": options
        })

    job.log.info("Delivery options determined successfully.")
    return {
        "deliveryOptions": delivery_options,
        "message": "Delivery options determined successfully."
    }


# Create marketplace order
async def create_marketplace_order(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing create-marketplace-order job: {job.job_key}"
    )

    # Retrieve the requested products and customer details from the job variables
    requested_products = job.variables.get("requestedProducts", [])
    customer_details = job.variables.get("customerDetails", {})

    # Here you would typically create a new order in your database
    # Example: order_id = create_order_in_database(requested_products, customer_details)
    order_id = "ORDER12345"  # Placeholder order ID

    job.log.info(f"Marketplace order created successfully with ID: {order_id}")
    return {
        "orderId": order_id,
        "message": "Marketplace order created successfully."
    }   


# Split into producer specific orders
async def split_into_producer_orders(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing split-into-producer-orders job: {job.job_key}"
    )

    # Retrieve the requested products from the job variables
    requested_products = job.variables.get("requestedProducts", [])

    # Split the requested products into separate orders for each producer
    producer_orders = {}
    for product in requested_products:
        producer_id = product["supplierId"]
        if producer_id not in producer_orders:
            producer_orders[producer_id] = []
        producer_orders[producer_id].append(product)

    job.log.info(f"Producer orders created successfully: {producer_orders}")
    return {
        "producerOrders": producer_orders,
        "message": "Producer orders created successfully."
    }


# Confirm overall market order
async def confirm_market_order(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing confirm-market-order job: {job.job_key}"
    )

    # Retrieve the order ID from the job variables
    order_id = job.variables.get("orderId", "")

    # Here you would typically update the order status in your database
    # Example: update_order_status(order_id, "confirmed")
    job.log.info(f"Market order confirmed successfully: {order_id}")
    return {
        "message": "Market order confirmed successfully."
    }


# Update inventory and reserved stock
async def update_inventory_and_reserved_stock(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing update-inventory-and-reserved-stock job: {job.job_key}"
    )

    # Retrieve the requested products from the job variables
    requested_products = job.variables.get("requestedProducts", [])

    # Update inventory and reserved stock for each requested product
    for product in requested_products:
        # Here you would typically update your database to reflect the new inventory levels
        job.log.info(
            f"Updating inventory for {product['name']}: reducing available quantity by {product['quantity']}."
        )
        # Example: update_inventory_in_database(product["id"], product["quantity"])

    job.log.info("Inventory and reserved stock updated successfully.")
    return {
        "inventoryUpdated": True,
        "message": "Inventory and reserved stock updated successfully."
    }


# Payment Model Workers:   
 

# send-payment-for-validation
async def send_payment_for_validation(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing send-payment-for-validation job: {job.job_key}"
    )

    # Retrieve the order ID and payment details from the job variables
    order_id = job.variables.get("orderId", "")
    payment_details = job.variables.get("paymentDetails", {})

    # Here you would typically send the payment details to a payment service for validation
    # Example: validation_result = send_payment_to_service(order_id, payment_details)
    validation_result = True  # Placeholder validation result

    job.log.info(f"Payment validation result for order {order_id}: {validation_result}")
    return {
        "paymentValidated": validation_result,
        "message": "Payment validation completed."
    }


# calculate-market-commision
async def calculate_market_commission(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing calculate-market-commission job: {job.job_key}"
    )

    # Retrieve the order total from the job variables
    order_total = job.variables.get("orderTotal", 0.0)

    # Calculate the marketplace commission (5% of the order total)
    commission_rate = 0.05
    commission_amount = order_total * commission_rate

    job.log.info(f"Marketplace commission calculated: {commission_amount} for order total: {order_total}")
    return {
        "commissionAmount": commission_amount,
        "message": "Marketplace commission calculated successfully."
    }


# increment-producer-index
async def increment_producer_index(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing increment-producer-index job: {job.job_key}"
    )

    # Retrieve the current producer index from the job variables
    current_producer_index = job.variables.get("currentProducerIndex", 0)

    # Increment the producer index
    new_producer_index = current_producer_index + 1

    job.log.info(f"Producer index incremented from {current_producer_index} to {new_producer_index}")
    return {
        "newProducerIndex": new_producer_index,
        "message": "Producer index incremented successfully."
    }


# pay-single-producer
async def pay_single_producer(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing pay-single-producer job: {job.job_key}"
    )

    # Retrieve the producer ID and payment amount from the job variables
    producer_id = job.variables.get("producerId", "")
    payment_amount = job.variables.get("paymentAmount", 0.0)

    # Here you would typically process the payment to the producer
    # Example: payment_result = process_payment_to_producer(producer_id, payment_amount)
    payment_result = True  # Placeholder payment result

    job.log.info(f"Payment result for producer {producer_id}: {payment_result}")
    return {
        "paymentResult": payment_result,
        "message": "Payment to producer processed successfully."
    }


# create-financial-audit
async def create_financial_audit(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing create-financial-audit job: {job.job_key}"
    )

    # Retrieve the order ID and payment details from the job variables
    order_id = job.variables.get("orderId", "")
    payment_details = job.variables.get("paymentDetails", {})

    # Here you would typically create a financial audit record in your database
    # Example: audit_result = create_audit_record(order_id, payment_details)
    audit_result = True  # Placeholder audit result

    job.log.info(f"Financial audit created for order {order_id}: {audit_result}")
    return {
        "auditCreated": audit_result,
        "message": "Financial audit created successfully."
    }


# display-successful-payment-message
async def display_successful_payment_message(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing display-successful-payment-message job: {job.job_key}"
    )

    # Here you would typically display a success message to the user
    # Example: display_message_to_user("Payment successful!")

    job.log.info("Payment successful message displayed to user.")
    return {
        "messageDisplayed": True,
        "message": "Payment successful message displayed to user."
    }


# select-producer-index
async def select_producer_index(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing select-producer-index job: {job.job_key}"
    )

    # Retrieve the list of producers from the job variables
    producers = job.variables.get("producers", [])

    # Here you would typically select a producer index based on some criteria
    # Example: selected_index = select_producer_based_on_criteria(producers)
    selected_index = 0  # Placeholder selected index

    job.log.info(f"Producer index selected: {selected_index}")
    return {
        "selectedProducerIndex": selected_index,
        "message": "Producer index selected successfully."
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

    client.create_job_worker(
        config=WorkerConfig(
            job_type="check-requested-quantities",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="check-requested-quantities-worker",
        ),
        callback=check_requested_quantities,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="reserve-stock",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="reserve-stock-worker",
        ),
        callback=reserve_stock,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="identify-producers",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="identify-producers-worker",
        ),
        callback=identify_involved_suppliers,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="determine-delivery-options",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="determine-delivery-options-worker",
        ),
        callback=determine_delivery_options,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="create-marketplace-order",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="create-marketplace-order-worker",
        ),
        callback=create_marketplace_order,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="split-order",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="split-order-worker",
        ),
        callback=split_into_producer_orders,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="confirm-marketplace-order",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="confirm-marketplace-order-worker",
        ),
        callback=confirm_market_order,
    )   

    client.create_job_worker(
        config=WorkerConfig(
            job_type="update-inventory",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="update-inventory-worker",
        ),
        callback=update_inventory_and_reserved_stock,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="send-payment-for-validation",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="send-payment-for-validation-worker",
        ),
        callback=send_payment_for_validation,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="calculate-market-commission",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="calculate-market-commission-worker",
        ),
        callback=calculate_market_commission,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="increment-producer-index",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="increment-producer-index-worker",
        ),
        callback=increment_producer_index,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="pay-single-producer",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="pay-single-producer-worker",
        ),
        callback=pay_single_producer,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="create-financial-audit",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="create-financial-audit-worker",
        ),
        callback=create_financial_audit,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="display-successful-payment",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="display-successful-payment-worker",
        ),
        callback=display_successful_payment_message,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="select-producer-index",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="select-producer-index-worker",
        ),
        callback=select_producer_index,
    )

