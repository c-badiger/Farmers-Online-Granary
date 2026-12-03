from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

COMMODITY_MAP = {
    "wheat": "Wheat",
    "jowar": "Jowar",
    "sorghum": "Jowar",
    "tur": "Tur / Arhar",
    "arhar": "Tur / Arhar",
    "foxtail millet": "Foxtail Millet",
    "ragi": "Ragi",
}


def money(value):
    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def calculate_fair_price(
    product_name,
    production_cost,
    harvesting_cost,
    packaging_cost,
    transport_cost,
    desired_profit,
    apmc_response,
):
    costs = [
        production_cost,
        harvesting_cost,
        packaging_cost,
        transport_cost,
        desired_profit,
    ]

    if any(Decimal(str(value)) < 0 for value in costs):
        raise ValueError("Costs and desired profit cannot be negative.")

    total_cost = sum(
        (Decimal(str(value)) for value in costs),
        Decimal("0"),
    )

    minimum_price = money(total_cost)

    normalized_name = product_name.strip().lower()
    commodity = COMMODITY_MAP.get(normalized_name)

    if not commodity:
        return {
            "product": product_name,
            "minimum_acceptable_price": str(minimum_price),
            "suggested_min_price": str(minimum_price),
            "suggested_max_price": str(minimum_price),
            "market_benchmark": None,
            "market_date": None,
            "market_data_warning": (
                "No matching APMC commodity is available. "
                "Your suggested price is based only on your entered costs."
            ),
            "explanation": (
                "Your minimum price includes production, harvesting, "
                "packaging, transport, and desired profit."
            ),
        }

    records = [
        item
        for item in apmc_response.get("prices", [])
        if item.get("commodity", "").strip().lower() == commodity.lower()
    ]

    if not records:
        return {
            "product": product_name,
            "minimum_acceptable_price": str(minimum_price),
            "suggested_min_price": str(minimum_price),
            "suggested_max_price": str(minimum_price),
            "market_benchmark": None,
            "market_date": None,
            "market_data_warning": (
                f"No APMC records found for {commodity}. "
                "The price is based only on your entered costs."
            ),
            "explanation": (
                f"Your minimum acceptable price is ₹{minimum_price} per kg. "
                "This includes your production, harvesting, packaging, "
                "transport costs and desired profit. "
                "Since APMC market data is unavailable for this product, "
                "the suggested selling price is based only on your entered costs. "
                "Check your local market price before finalizing your selling price."
            ),
        }

    latest = max(records, key=lambda item: item.get("date", ""))

    # Convert APMC prices from ₹ per quintal to ₹ per kg.
    market_min = Decimal(str(latest["min_price"])) / Decimal("100")
    market_max = Decimal(str(latest["max_price"])) / Decimal("100")
    market_modal = Decimal(str(latest["modal_price"])) / Decimal("100")

    # Calculate the suggested range.
    suggested_min = max(minimum_price, market_min)
    suggested_max = max(suggested_min, market_max)

    market_date = latest.get("date")
    warning = ""

    try:
        parsed_date = datetime.fromisoformat(market_date.replace("Z", "+00:00"))

        age_days = (datetime.now(timezone.utc) - parsed_date).days

        if age_days > 30:
            warning = (
                f"Market data is {age_days} days old. "
                "Treat this as a historical benchmark, not today's rate."
            )
        else:
            warning = "Market data is recent, but local prices may vary."

    except (ValueError, AttributeError, TypeError):
        warning = "Market data date could not be verified."

    # Check whether the farmer's minimum price exceeds the market maximum.
    if minimum_price > market_max:
        price_gap = money(minimum_price - market_max)

        warning += (
            f" Your minimum acceptable price is ₹{minimum_price}/kg, "
            f"which is ₹{price_gap}/kg above the APMC market maximum "
            f"of ₹{money(market_max)}/kg. There is no overlap between "
            "your minimum price and the recorded market range. "
            "Review your costs or check current local market prices "
            "before deciding to sell."
        )

    if apmc_response.get("fallback"):
        warning += (
            " Historical fallback records are being used because "
            "the live market service was unavailable."
        )

    return {
        "product": product_name,
        "minimum_acceptable_price": str(minimum_price),
        "suggested_min_price": str(money(suggested_min)),
        "suggested_max_price": str(money(suggested_max)),
        "market_benchmark": {
            "commodity": commodity,
            "min_price_per_kg": str(money(market_min)),
            "max_price_per_kg": str(money(market_max)),
            "modal_price_per_kg": str(money(market_modal)),
            "market": latest.get("market"),
            "source": latest.get("source", "CEDA AGMARKNET"),
        },
        "market_date": market_date,
        "market_data_warning": warning,
        "explanation": (
            "Your minimum acceptable price includes all entered costs "
            "and desired profit. The market benchmark is converted "
            "from ₹ per quintal to ₹ per kg. The suggested range "
            "does not guarantee a sale at that price."
        ),
    }
