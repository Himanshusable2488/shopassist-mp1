"""ShopAssist's tools - YOU own this file.

Three tools, all READ-ONLY: they look things up and check rules. None of them cancels, refunds or changes anything -
actions that change data need a human approval step (Module 6), so customers do those on the website.

Remember Session 21, Section 7: type hints catch "abc", but they don't catch a WRONG VALUE. A tool that gets a
nonsense argument must RAISE ValueError with a message that says what's wrong. agent.run_tool() turns that into an
"INVALID: ..." message for the model, so the model asks the customer instead of guessing (S20's Fix B).
"""
import json
import re
from datetime import date
from pathlib import Path

from langchain_core.tools import tool

DATA = json.loads((Path(__file__).resolve().parents[1] / "data" / "orders.json").read_text(encoding="utf-8"))
ORDERS = {o["order_id"]: o for o in DATA["orders"]}
TODAY = date.fromisoformat(DATA["store_today"])          # fixed, so every run gives the same answers

RETURN_WINDOW_DAYS = 10                                  # normal returns: within 10 days of delivery
DAMAGED_WINDOW_DAYS = 30                                 # damaged / defective / wrong item: within 30 days
NON_RETURNABLE = {"innerwear", "groceries", "gift_cards"}
REASONS = {"wrong_size", "changed_mind", "damaged", "defective", "wrong_item", "not_as_described"}
ORDER_ID = re.compile(r"^ORD-\d{5}$")
METRO_PREFIXES = {"11", "40", "50", "56", "60", "70"}    # Delhi, Mumbai, Hyderabad, Bengaluru, Chennai, Kolkata



def _find(order_id: str) -> dict:
    """Look an order up. GIVEN. Raises ValueError for invalid or missing orders."""

    # T2: Validate order ID format first
    if not re.fullmatch(r"ORD-\d{5}", order_id):
        raise ValueError(
            f"order_id must look like ORD-12345, got {order_id!r}"
        )

    # Check whether the order exists
    if order_id not in ORDERS:
        raise ValueError(
            f"no order {order_id} - ask the customer to check the order number"
        )

    return ORDERS[order_id]



@tool(parse_docstring=True)
def get_order_status(order_id: str) -> dict:
    """Status of ONE order: placed, shipped, out for delivery, delivered or cancelled, with its dates. Use when the
    customer asks where their order is or when it will arrive. Do NOT use it for general policy questions.

    Args:
        order_id: the order number exactly as the customer gave it, e.g. ORD-10233
    """
    o = _find(order_id)
    keys = ("order_id", "item", "status", "ordered_on", "delivered_on", "expected_delivery", "cancelled_on")
    return {k: o[k] for k in keys if k in o} | {"store_today": TODAY.isoformat()}



@tool(parse_docstring=True)
def get_delivery_estimate(pincode: str, speed: str = "standard") -> dict:
    """How many working days delivery takes to an Indian pincode, and what it costs.
    Use when the customer asks how long delivery will take to their area,
    or the price of express delivery.

    Args:
        pincode: The 6-digit Indian postal code, e.g. 500081.
        speed: Delivery speed; allowed values are "standard" or "express".
    """

    # T2: Validate pincode
    if not re.fullmatch(r"\d{6}", pincode):
        raise ValueError(
            f"pincode must contain exactly 6 digits, got {pincode!r}"
        )

    # T2: Validate delivery speed
    if speed not in {"standard", "express"}:
        raise ValueError(
            f"Invalid speed. Allowed values are: standard, express"
        )

    # Existing delivery calculation logic
    metro = pincode[:2] in METRO_PREFIXES

    if speed == "express":
        return {
            "pincode": pincode,
            "speed": "express",
            "days": "next day" if metro else "2-3 working days",
            "charge_rupees": 99
        }

    return {
        "pincode": pincode,
        "speed": "standard",
        "days": "2-3 working days" if metro else "4-6 working days",
        "charge_rupees": 0,
        "note": "free standard delivery on orders above Rs 499; Rs 49 below that"
    }



@tool(parse_docstring=True)
def check_return_eligibility(order_id: str, reason: str) -> dict:
    """Check whether a customer's order is eligible for a return.

    ALWAYS use this tool when a customer asks whether a specific order
    can be returned. Extract the order_id from the conversation history.

    Map the customer's reason to one of these exact values:
    - wrong_size: item does not fit or is the wrong size
    - changed_mind: customer no longer wants the item or changed their mind
    - damaged: item arrived damaged or broken
    - defective: item does not work or has a defect
    - wrong_item: customer received a different item
    - not_as_described: item differs from its description

    Do not ask the customer to repeat information already provided.
    Never invent an order ID or return reason.

    Args:
        order_id: The order ID in ORD-12345 format.
        reason: One of the six exact values listed above.
    """
    # T2: Validate the return reason
    if reason not in REASONS:
        raise ValueError(
            f"Invalid reason. Allowed values are: {', '.join(sorted(REASONS))}"
        )

    # Find the order
    o = _find(order_id)

    # 1. Check whether the order has been delivered
    if o["status"] != "delivered":
        return {
            "eligible": False,
            "why": f"not delivered yet (status: {o['status']})"
        }

    # 2. Check whether the product category is returnable
    if o["category"] in NON_RETURNABLE:
        return {
            "eligible": False,
            "why": f"{o['category']} is non-returnable"
        }

    # 3. Calculate the applicable return window
    special_reasons = {"damaged", "defective", "wrong_item"}

    window = (
        DAMAGED_WINDOW_DAYS
        if reason in special_reasons
        else RETURN_WINDOW_DAYS
    )

    days = (TODAY - date.fromisoformat(o["delivered_on"])).days

    # Check whether the return window has expired
    if days > window:
        return {
            "eligible": False,
            "why": f"delivered {days} days ago; window is {window} days"
        }

    # 4. Return eligibility details
    return {
        "eligible": True,
        "days_since_delivery": days,
        "window_days": window,
        "refund_rupees": o["price"],
        "how": "start the return on the website: My Orders > Return"
    }



TOOLS = {"get_order_status": get_order_status, "get_delivery_estimate": get_delivery_estimate,
         "check_return_eligibility": check_return_eligibility}
