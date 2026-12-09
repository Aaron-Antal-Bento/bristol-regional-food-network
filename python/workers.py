"""
Job workers for the marketplace process, backed by the SQLite database
through db_helper.py.
"""

from typing import Any

from camunda_orchestration_sdk import (
    CamundaAsyncClient,
    ConnectedJobContext,
    WorkerConfig,
)

import database.db_helper as db


def _job_variables(job: ConnectedJobContext) -> dict[str, Any]:
    return job.variables.to_dict()


def _customer_basket_items(variables: dict[str, Any]) -> list[dict[str, Any]]:
    customer_basket = variables.get("customerBasket")
    if not isinstance(customer_basket, list):
        raise ValueError("customerBasket must be a list.")
    if any(not isinstance(item, dict) for item in customer_basket):
        raise ValueError("Every customerBasket item must be an object.")
    return customer_basket


def _basket_product_id(value: Any, source: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{source} product id must be a positive integer.")
    try:
        product_id = int(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{source} product id must be a positive integer.") from error
    if product_id <= 0 or (
        not isinstance(value, str) and product_id != value
    ):
        raise ValueError(f"{source} product id must be a positive integer.")
    return product_id


def _resolve_basket_product_id(
    item: dict[str, Any],
    basket_selection: list[Any],
    source: str,
) -> int:
    for key in ("id", "product_id", "productId", "itemID", "itemId"):
        if item.get(key) not in (None, ""):
            return _basket_product_id(item[key], source)

    item_name = item.get("name")
    if not isinstance(item_name, str) or not item_name.strip():
        raise ValueError(f"{source} item is missing its product ID and name.")

    matches: set[int] = set()
    for selection in basket_selection:
        if not isinstance(selection, dict) or selection.get("name") != item_name:
            continue

        selection_id = next(
            (
                selection[key]
                for key in ("id", "product_id", "productId", "itemID", "itemId")
                if selection.get(key) not in (None, "")
            ),
            None,
        )
        if selection_id is None:
            continue

        item_price = item.get("price")
        selection_price = selection.get("price")
        if item_price is not None and selection_price is not None:
            try:
                if round(float(item_price), 2) != round(float(selection_price), 2):
                    continue
            except (TypeError, ValueError):
                pass

        matches.add(_basket_product_id(selection_id, "basketSelection"))

    if len(matches) == 1:
        return matches.pop()
    if matches:
        raise ValueError(
            f"{source} item {item_name!r} matches multiple product IDs: "
            f"{sorted(matches)}."
        )
    raise ValueError(
        f"{source} item {item_name!r} is missing its product ID and could not "
        "be matched to basketSelection."
    )


def _basket_quantity(value: Any, source: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{source} quantity must be a non-negative integer.")
    try:
        quantity = int(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{source} quantity must be a non-negative integer.") from error
    if not isinstance(value, str) and quantity != value:
        raise ValueError(f"{source} quantity must be an integer.")
    return quantity


# Customer Model Workers:

# Get all product categories
async def get_product_categories(
    job: ConnectedJobContext,
) -> dict[str, object]:

    job.log.info(
        f"Processing get-product-categories job: {job.job_key}"
    )

    categories = db.get_categories()

    job.log.info(f"Product categories retrieved successfully ({len(categories)} categories).")

    # Return the catalogue and retrieval confirmation
    return {
        "productCategories": categories,
    }


# Get filtered product catalogue
async def request_product_catalogue(
    job: ConnectedJobContext,
) -> dict[str, object]:

    job.log.info(
        f"Processing request-product-catalogue job: {job.job_key}"
    )

    variables = _job_variables(job)
    search_query = variables.get("searchQuery")
    search_categories = variables.get("searchCategory")
    products = db.get_product_catalogue(
        search_query=search_query,
        search_categories=search_categories,
    )

    job.log.info(f"Product catalogue retrieved successfully ({len(products)} products).")

    # Return the catalogue and retrieval confirmation
    return {
        "catalogueReceived": True,
        "productCatalogue": products,
    }


async def add_items_to_basket(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(f"Processing add-items-to-basket job: {job.job_key}")

    variables = _job_variables(job)
    basket_selection = variables.get("basketSelection", [])
    customer_basket = variables.get("customerBasket", [])
    if not isinstance(basket_selection, list):
        raise ValueError("basketSelection must be a list.")
    if customer_basket is None:
        customer_basket = []

    # Keep the basket container shape, but use one product-id key for every item.
    basket_container: dict[str, Any] | None = None
    if isinstance(customer_basket, dict):
        basket_container = dict(customer_basket)
        existing_items = basket_container.get("user_basket", [])
        if not isinstance(existing_items, list):
            raise ValueError("customerBasket.user_basket must be a list.")
    elif isinstance(customer_basket, list):
        existing_items = customer_basket
    else:
        raise ValueError("customerBasket must be a list or a customer basket object.")

    basket_product_key = "id"
    basket: list[dict[str, Any]] = []
    item_positions: dict[int, int] = {}

    # Normalize existing entries and combine any duplicate products.
    for existing_item in existing_items:
        if not isinstance(existing_item, dict):
            raise ValueError("Every customerBasket item must be an object.")
        product_id = _resolve_basket_product_id(
            existing_item,
            basket_selection,
            "customerBasket",
        )
        quantity = _basket_quantity(existing_item.get("quantity"), "customerBasket")
        if quantity < 0:
            raise ValueError("customerBasket quantities must be non-negative.")
        position = item_positions.get(product_id)
        if position is not None:
            basket[position]["quantity"] += quantity
            continue

        normalized_item = dict(existing_item)
        for key in ("id", "product_id", "productId", "itemID", "itemId"):
            normalized_item.pop(key, None)
        normalized_item[basket_product_key] = product_id
        normalized_item["quantity"] = quantity
        item_positions[product_id] = len(basket)
        basket.append(normalized_item)

    # Apply only checked selections with a positive quantity.
    added_quantity = 0
    selection_fields = {
        "id",
        "product_id",
        "productId",
        "itemID",
        "itemId",
        "selectedQuantity"
    }
    for selection in basket_selection:
        if not isinstance(selection, dict):
            raise ValueError("Every basketSelection item must be an object.")

        quantity = _basket_quantity(
            selection.get("selectedQuantity"),
            "basketSelection",
        )
        if quantity <= 0:
            continue

        product_id = _basket_product_id(selection.get("id"), "basketSelection")
        name = selection.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Selected basket items must have a product name.")

        position = item_positions.get(product_id)
        if position is None:
            basket_item = {
                key: value
                for key, value in selection.items()
                if key not in selection_fields
            }
            basket_item[basket_product_key] = product_id
            basket_item["quantity"] = quantity
            item_positions[product_id] = len(basket)
            basket.append(basket_item)
        else:
            basket[position]["quantity"] += quantity
        added_quantity += quantity

    # Refresh price and available stock for every item, including existing rows.
    products = db.get_products_by_ids(item_positions)
    missing_product_ids = sorted(set(item_positions) - products.keys())
    if missing_product_ids:
        raise db.ProductNotFoundError(
            f"Products not found in customer basket: {missing_product_ids}"
        )

    for product_id, position in item_positions.items():
        product = products[product_id]
        basket[position]["price"] = product["price"]
        basket[position]["availableQuantity"] = product["available_quantity"]

    # Return the basket in the same list-or-object shape it arrived in.
    if basket_container is not None:
        basket_container["user_basket"] = basket
        if "item_count" in basket_container:
            basket_container["item_count"] = len(basket)
        updated_customer_basket: object = basket_container
    else:
        updated_customer_basket = basket

    job.log.info(f"Added {added_quantity} unit(s) to the customer basket.")
    return {
        "customerBasket": updated_customer_basket,
        "message": "Customer basket updated successfully.",
    }


# Check requested quantities
async def check_requested_quantities(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing check-requested-quantities job: {job.job_key}"
    )

    variables = _job_variables(job)
    customer_basket = _customer_basket_items(variables)

    result = db.check_stock_availability(customer_basket)

    quantities_available = result["available"]
    out_of_stock_items = result["shortages"]
    if not quantities_available:
        job.log.warning(result["message"])
    else:
        job.log.info("All requested quantities are available.")

    available_by_id = {
        item["id"]: item["available"]
        for item in out_of_stock_items
    }
    remaining_by_id = dict(available_by_id)
    updated_basket = []
    for item in customer_basket:
        product_id = _basket_product_id(item.get("id"), "customerBasket")
        quantity = _basket_quantity(item.get("quantity"), "customerBasket")
        if product_id in remaining_by_id:
            quantity = min(quantity, remaining_by_id[product_id])
            remaining_by_id[product_id] -= quantity
            if quantity == 0:
                continue
        updated_basket.append({**item, "quantity": quantity})

    return {
        "quantitiesAvailable": quantities_available,
        "outOfStockItems": out_of_stock_items,
        "customerBasket": updated_basket,
    }


# Reserve stock (add to database as reserved)
async def reserve_stock(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing reserve-stock job: {job.job_key}"
    )

    customer_basket = _customer_basket_items(_job_variables(job))

    # Reserve stock for all products in one go (all-or-nothing)
    try:
        db.reserve_stock(customer_basket)
    except (db.InsufficientStockError, ValueError) as error:
        job.log.warning(f"Could not reserve stock: {error}")
        return {
            "stockReserved": False,
            "message": f"Could not reserve stock: {error}"
        }

    job.log.info("Stock reserved successfully.")
    return {
        "stockReserved": True,
        "message": "Stock reserved successfully."
    }


async def unreserve_stock(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(f"Processing unreserve-stock job: {job.job_key}")

    customer_basket = _customer_basket_items(_job_variables(job))
    try:
        db.release_reserved_stock(customer_basket)
    except (db.DatabaseHelperError, ValueError) as error:
        job.log.warning(f"Could not unreserve stock: {error}")
        return {
            "stockUnreserved": False,
            "message": f"Could not unreserve stock: {error}",
        }

    job.log.info("Reserved stock released successfully.")
    return {
        "stockUnreserved": True,
        "message": "Reserved stock released successfully.",
    }


# Identify involved producers and their fulfilment options
async def identify_producers_and_fulfilment_options(
    job: ConnectedJobContext,
) -> dict[str, object]:
    job.log.info(
        f"Processing identify-producers job: {job.job_key}"
    )

    customer_basket = _customer_basket_items(_job_variables(job))

    # Identify producers and their supported delivery/collection methods.
    producers_with_fulfilment_options = db.get_involved_producers(customer_basket)

    job.log.info(
        f"Involved producers and fulfilment options identified: "
        f"{producers_with_fulfilment_options}"
    )
    return {
        "involvedProducers": producers_with_fulfilment_options,
        "message": "Involved producers identified successfully."
    }


# Create marketplace order
async def create_marketplace_order(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing create-marketplace-order job: {job.job_key}"
    )

    variables = _job_variables(job)
    customer_basket = _customer_basket_items(variables)
    if not customer_basket:
        raise ValueError("Cannot create a marketplace order without any items.")

    customer_info = variables.get("customerInfo")
    if not isinstance(customer_info, dict):
        raise ValueError("customerInfo must be an object.")
    customer_info = dict(customer_info)
    for field in ("customerName", "emailAddress"):
        value = customer_info.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"customerInfo.{field} is required to create a marketplace order."
            )
        customer_info[field] = value.strip()

    shipping_info = variables.get("shippingInfo")
    if not isinstance(shipping_info, dict):
        raise ValueError("shippingInfo must be an object.")
    shipping_info = dict(shipping_info)
    for field in ("shippingPostalCode", "shippingStreet"):
        value = shipping_info.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"shippingInfo.{field} is required to create a marketplace order."
            )
        shipping_info[field] = value.strip()

    raw_delivery_selection = variables.get("deliverySelection")
    if not isinstance(raw_delivery_selection, list):
        raise ValueError("deliverySelection must be a list.")
    if any(not isinstance(selection, dict) for selection in raw_delivery_selection):
        raise ValueError("Every deliverySelection item must be an object.")
    delivery_selection = [dict(selection) for selection in raw_delivery_selection]
    if not delivery_selection:
        raise ValueError("At least one delivery option must be selected.")
    for selection in delivery_selection:
        selected_option = selection.get("selectedOption")
        if not isinstance(selected_option, str) or not selected_option.strip():
            raise ValueError(
                "Every deliverySelection item must have a selectedOption."
            )
        selection["selectedOption"] = selected_option.strip()

    selected_preferences = variables.get(
        "selectedPrefrences",
        variables.get("selectedPreferences", {}),
    )
    if not isinstance(selected_preferences, dict):
        raise ValueError("selectedPrefrences must be an object.")

    order_details = {
        "customerInfo": customer_info,
        "shippingInfo": shipping_info,
        "deliverySelection": delivery_selection,
        "selectedPrefrences": selected_preferences,
        "confirmPayment": variables.get("confirmPayment"),
    }

    # Create the order and its line items (priced from the database)
    order = db.create_order(customer_basket, order_details)

    job.log.info(
        f"Marketplace order created successfully with ID: {order['orderId']} "
        f"({order['orderReference']})"
    )
    return {
        "orderId": order["orderId"],
        "orderReference": order["orderReference"],
        "orderTotal": order["total"],
        "message": "Marketplace order created successfully."
    }


# Split into producer specific orders
async def split_into_producer_orders(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing split-order job: {job.job_key}"
    )

    customer_basket = _customer_basket_items(_job_variables(job))

    # Split the requested products into separate orders for each producer
    producer_orders = db.group_items_by_producer(customer_basket)

    job.log.info(f"Producer orders created successfully: {producer_orders}")
    return {
        "producerOrders": producer_orders,
    }


# Confirm overall market order
async def confirm_market_order(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing confirm-marketplace-order job: {job.job_key}"
    )

    # Retrieve the order ID from the job variables
    order_id = _job_variables(job).get("orderId", "")

    # Mark the order as confirmed in the database
    db.confirm_order(order_id)

    job.log.info(f"Market order confirmed successfully: {order_id}")
    return {
        "message": "Market order confirmed successfully."
    }


# Update inventory
async def update_inventory(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing update-inventory job: {job.job_key}"
    )

    customer_basket = _customer_basket_items(_job_variables(job))

    # Commit the sale by reducing on-hand stock and releasing its reservation.
    db.commit_reserved_stock(customer_basket)

    job.log.info("Inventory updated and reserved stock released successfully.")
    return {
        "inventoryUpdated": True,
        "message": "Inventory updated and reserved stock released successfully."
    }


# Payment Model Workers:


# send-payment-for-validation
async def send_payment_for_validation(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing send-payment-for-validation job: {job.job_key}"
    )

    # Retrieve the order ID and payment details from the job variables
    variables = _job_variables(job)
    order_id = variables.get("orderId", "")
    payment_details = variables.get("paymentDetails", {})

    # Here you would typically send the payment details to a payment service for validation
    # Example: validation_result = send_payment_to_service(order_id, payment_details)
    validation_result = True  # Placeholder validation result
    

    job.log.info(f"Payment validation result for order {order_id}: {validation_result}")
    return {
        "paymentValidated": validation_result,
        "currentProducerIndex": 0, # set 
        "message": "Payment validation completed."
    }


# calculate-market-commision
async def calculate_market_commission(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing calculate-market-commission job: {job.job_key}"
    )

    # Use the order total from the job variables, or look it up from the order
    variables = _job_variables(job)
    selected_producer = variables.get("selectedProducer", {})
    if not isinstance(selected_producer, dict):
        raise ValueError("selectedProducer must be an object.")
    order_total = selected_producer.get("producerTotal", 0.0)
    if order_total is None:
        raise ValueError("selectedProducer must have a producerTotal.")
    
    # Calculate the marketplace commission (5% of the order total)
    commission_amount = db.calculate_commission(order_total)

    # Subtract the commission from the order total to get the amount to pay to the producer
    new_total = order_total - commission_amount
    variables["selectedProducer"]["producerTotal"] = new_total
    job.log.info(f"Marketplace commission calculated: {commission_amount} for order total: {order_total}")
    job.log.info(f"After Marketplace Commission: Producer Total: {new_total}" )
    return {
        "commissionAmount": commission_amount,
        "selectedProducer": selected_producer,
        "message": "Marketplace commission calculated successfully."
    }



# increment-producer-index
async def increment_producer_index(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing increment-producer-index job: {job.job_key}"
    )

    # Retrieve the current producer index from the job variables
    variables = _job_variables(job)
    current_producer_index = variables.get(
        "currentProducerIndex", variables.get("newProducerIndex", 0)
    )
    if isinstance(current_producer_index, bool) or not isinstance(current_producer_index, int):
        raise ValueError("currentProducerIndex must be a non-negative integer.")
    if current_producer_index < 0:
        raise ValueError("currentProducerIndex must be a non-negative integer.")

    # Increment the producer index
    new_producer_index = current_producer_index + 1

    job.log.info(f"Producer index incremented from {current_producer_index} to {new_producer_index}")
    return {
        "newProducerIndex": new_producer_index,
        "currentProducerIndex": new_producer_index,
        "message": "Producer index incremented successfully."
    }

# pay-single-producer
async def pay_single_producer(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing pay-single-producer job: {job.job_key}"
    )

    # Retrieve the producer ID and payment amount from the job variables
    variables = _job_variables(job)
    selected_producer = variables.get("selectedProducer", {})
    if not isinstance(selected_producer, dict):
        raise ValueError("selectedProducer must be an object.")

    producer_id = selected_producer.get("producerId")
    if producer_id is None:
        raise ValueError("selectedProducer must have a producerId.")

    payment_amount = selected_producer.get("producerTotal", 0.0)
    if payment_amount is None:
        raise ValueError("selectedProducer must have a producerTotal.")

    # Here you would typically process the payment to the producer
    # Example: payment_result = process_payment_to_producer(producer_id, payment_amount)
    payment_result = True  # Placeholder payment result

    job.log.info(f"Payment of {payment_amount} for producer {producer_id}: {payment_result}")
    return {
        "paymentResult": payment_result,
        "message": "Payment to producer processed successfully."
    }


# create-financial-audit
async def create_financial_audit(job: ConnectedJobContext) -> dict[str, object]:
    job.log.info(
        f"Processing create-financial-audit job: {job.job_key}"
    )

    # Retrieve the amount paid from current selected producer in the job variables
    variables = _job_variables(job)
    auditCreated = variables.get("auditCreated", False)
    if not isinstance(auditCreated, bool):
        raise ValueError("auditCreated must be a boolean.")
    else:
        variables["auditCreated"] = False # This prevents false positives in the audit creation process during the loop


    selected_producer = variables.get("selectedProducer", {})
    if not isinstance(selected_producer, dict):
        raise ValueError("selectedProducer must be an object.")
    producer_id = selected_producer.get("producerId")
    if isinstance(producer_id, bool) or not isinstance(producer_id, int):
        raise ValueError("selectedProducer must have an integer producerId.")
    payment_amount = selected_producer.get("producerTotal", 0.0)
    if payment_amount is None:
        raise ValueError("selectedProducer must have a producerTotal.")
    order_reference = variables.get("orderReference", "")
    # Record a Payment audit and a Commission audit for the order
    audit_ids = db.record_order_payment_audits(
        order_reference=order_reference,
        order_total=payment_amount,
        producer_id=producer_id,
    )

    job.log.info(f"Financial audit created for order {order_reference}: {audit_ids}")
    return {
        "auditCreated": True,
        "paymentAuditId": audit_ids["paymentAuditId"],
        "commissionAuditId": audit_ids["commissionAuditId"],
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
    variables = _job_variables(job)
    producers = variables.get("producerOrders", [])
    if not isinstance(producers, list) or not producers:
        raise ValueError("producers must be a non-empty list.")

    selected_index = variables.get(
        "currentProducerIndex", variables.get("newProducerIndex", 0)
    )
    if isinstance(selected_index, bool) or not isinstance(selected_index, int):
        raise ValueError("currentProducerIndex must be an integer.")
    if selected_index < 0 or selected_index >= len(producers):
        raise ValueError(
            f"currentProducerIndex {selected_index} is outside the producer list."
        )

    selected_producer = producers[selected_index]
    if isinstance(selected_producer, dict):
        producer_id = selected_producer.get(
            "producerId",
            selected_producer.get(
                "producer_id",
                selected_producer.get("id"),
            ),
        )
    else:
        producer_id = selected_producer
    if producer_id is None:
        raise ValueError(
            f"Producer at index {selected_index} does not have an identifier."
        )

    job.log.info(f"Producer index selected: {selected_index}")
    result: dict[str, object] = {
        "selectedProducerIndex": selected_index,
        "selectedProducer": selected_producer,
        "message": "Producer index selected successfully."
    }
    result["producerId"] = producer_id
    return result

# Notification tasks

async def notify_customer_unavailable_products(
    job_context: ConnectedJobContext
) -> dict:

    # Retrieve process variables
    variables = job_context.variables.to_dict()

    unavailable_products = variables.get("outOfStockItems", [])
    customer_name = variables.get("customerName", "Customer")
    customer_email = variables.get("customerEmail", "")

    # Stop if there are no unavailable products
    if not unavailable_products:
        job_context.log.info("No unavailable products to notify customer about.")
        return {"notificationSent": False}

    # Build notification message
    product_names = [
        product["name"] for product in unavailable_products
    ]

    products_text = "\n".join(
        f"- {name}" for name in product_names
    )

    message = (
        f"Hello {customer_name},\n\n"
        "Unfortunately, the following products in your order "
        "are currently unavailable:\n\n"
        f"{products_text}\n\n"
        "We apologise for the inconvenience."
    )

    # Simulate sending a notification
    print(f"\nSending notification to: {customer_email}")
    print(message)

    job_context.log.info(
        f"Customer notified about {len(unavailable_products)} unavailable products."
    )

    return {
        "notificationSent": True
    }


async def notify_relevant_producers(
    job_context: ConnectedJobContext
) -> dict:

    # Retrieve process variables
    variables = job_context.variables.to_dict()

    producer_orders = variables.get("producerOrders", [])

    if not producer_orders:
        job_context.log.info("No producer orders to notify.")
        return {"producersNotified": 0}

    producers_notified = 0

    # Notify each producer
    for producer_order in producer_orders:

        producer_id = producer_order["producerId"]
        producer_total = producer_order["producerTotal"]
        products = producer_order["products"]

        # Format product details
        product_details = "\n".join(
            f"- {product['productName']} "
            f"(Quantity: {product['quantity']}, "
            f"Price: £{product['price']:.2f})"
            for product in products
        )

        # Build notification message
        message = (
            f"New order received!\n\n"
            f"Producer ID: {producer_id}\n\n"
            f"Products ordered:\n"
            f"{product_details}\n\n"
            f"Total: £{producer_total:.2f}\n"
        )

        # Simulate sending notification
        print(f"\nNotifying producer {producer_id}")
        print(message)

        producers_notified += 1

    job_context.log.info(
        f"Successfully notified {producers_notified} producers."
    )

    return {
        "producersNotified": producers_notified
    }


async def notify_customer_order_confirmed(
    job_context: ConnectedJobContext
) -> dict:

    # Retrieve process variables
    variables = job_context.variables.to_dict()

    customer_basket = variables.get("customerBasket", [])
    customer_name = variables.get("customerName", "Customer")
    customer_email = variables.get("customerEmail", "")

    if not customer_basket:
        job_context.log.info("Customer basket is empty.")
        return {"orderConfirmationSent": False}

    # Calculate order total
    order_total = sum(
        product["price"] * product["quantity"]
        for product in customer_basket
    )

    # Format product details
    product_details = "\n".join(
        f"- {product['name']} "
        f"(Quantity: {product['quantity']}, "
        f"Price: £{product['price']:.2f} each, "
        f"Subtotal: £{product['price'] * product['quantity']:.2f})"
        for product in customer_basket
    )

    # Build confirmation message
    message = (
        f"Hello {customer_name},\n\n"
        "Thank you for your order! Your order has been confirmed.\n\n"
        f"Order details:\n"
        f"{product_details}\n\n"
        f"Order Total: £{order_total:.2f}\n\n"
        "Thank you for shopping with us!"
    )

    # Simulate sending confirmation
    print(f"\nSending order confirmation to: {customer_email}")
    print(message)

    job_context.log.info(
        f"Order confirmation generated. Total: £{order_total:.2f}"
    )

    return {
        "orderConfirmationSent": True,
        "orderTotal": round(order_total, 2)
    }




def register_workers(client: CamundaAsyncClient) -> None:
    """Register all marketplace workers."""

    client.create_job_worker(
        config=WorkerConfig(
            job_type="get-product-categories",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="get-product-categories-worker",
        ),
        callback=get_product_categories,
    )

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
            job_type="add-items-to-basket",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="add-items-to-basket-worker",
        ),
        callback=add_items_to_basket,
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
            job_type="unreserve-stock",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="unreserve-stock-worker",
        ),
        callback=unreserve_stock,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="identify-producers",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="identify-producers-worker",
        ),
        callback=identify_producers_and_fulfilment_options,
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
        callback=update_inventory,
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

    # Notification workers
    client.create_job_worker(
        config=WorkerConfig(
            job_type="notify-customer-unavailable-products",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="notify-customer-unavailable-products-worker",
        ),
        callback=notify_customer_unavailable_products,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="notify-relevant-producers",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="notify-relevant-producers-worker",
        ),
        callback=notify_relevant_producers,
    )

    client.create_job_worker(
        config=WorkerConfig(
            job_type="notify-customer-order-confirmed",
            job_timeout_milliseconds=10_000,
            max_concurrent_jobs=5,
            worker_name="notify-customer-order-confirmed-worker",
        ),
        callback=notify_customer_order_confirmed,
    )




