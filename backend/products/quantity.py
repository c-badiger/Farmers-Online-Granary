from decimal import Decimal, InvalidOperation


WEIGHT_UNIT_TO_KG = {
    "kg": Decimal("1"),
    "quintal": Decimal("100"),
    "ton": Decimal("1000"),
}
MINIMUM_ORDER_WEIGHT_KG = Decimal("20")


def quantity_in_kg(quantity, unit):
    factor = WEIGHT_UNIT_TO_KG.get(unit)
    if factor is None:
        return None
    return Decimal(quantity) * factor


def minimum_quantity_for_unit(unit):
    factor = WEIGHT_UNIT_TO_KG.get(unit)
    if factor is None:
        return None
    return MINIMUM_ORDER_WEIGHT_KG / factor


def convert_quantity(quantity, from_unit, to_unit):
    if from_unit == to_unit:
        return Decimal(quantity)

    from_factor = WEIGHT_UNIT_TO_KG.get(from_unit)
    to_factor = WEIGHT_UNIT_TO_KG.get(to_unit)
    if from_factor is None or to_factor is None:
        raise ValueError("Cannot convert between weight and piece units.")
    return Decimal(quantity) * from_factor / to_factor


def validate_order_quantity(quantity, unit):
    if unit == "piece":
        factor = None
        precision = Decimal("0.01")
    else:
        factor = WEIGHT_UNIT_TO_KG.get(unit)
        if factor is None:
            raise ValueError("This product has an unsupported selling unit.")
        precision = Decimal("0.001")

    try:
        if quantity != quantity.quantize(precision):
            raise ValueError(
                "Quantity must use increments supported by the product's selling unit."
            )
    except InvalidOperation as error:
        raise ValueError("Quantity is outside the supported range.") from error

    if unit == "piece":
        return

    if quantity_in_kg(quantity, unit) < MINIMUM_ORDER_WEIGHT_KG:
        raise ValueError("Minimum order quantity for this product is 20 kg.")
