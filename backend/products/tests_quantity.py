from decimal import Decimal

from django.test import SimpleTestCase

from .serializers import ProductSerializer
from .quantity import (
    convert_quantity,
    minimum_quantity_for_unit,
    quantity_in_kg,
    validate_order_quantity,
)


class ProductQuantityTests(SimpleTestCase):
    def test_minimum_quantity_converts_for_supported_weight_units(self):
        self.assertEqual(minimum_quantity_for_unit("kg"), Decimal("20"))
        self.assertEqual(minimum_quantity_for_unit("quintal"), Decimal("0.2"))
        self.assertEqual(minimum_quantity_for_unit("ton"), Decimal("0.02"))
        self.assertIsNone(minimum_quantity_for_unit("piece"))

    def test_weight_quantities_convert_without_changing_piece_quantities(self):
        self.assertEqual(quantity_in_kg(Decimal("1.5"), "quintal"), Decimal("150.0"))
        self.assertEqual(convert_quantity(Decimal("0.2"), "quintal", "kg"), Decimal("20"))
        self.assertIsNone(quantity_in_kg(Decimal("2"), "piece"))

    def test_minimum_rejects_19kg_and_accepts_20kg_and_99kg(self):
        for quantity in ("19", "0.19", "0.019"):
            unit = {"19": "kg", "0.19": "quintal", "0.019": "ton"}[quantity]
            with self.subTest(quantity=quantity, unit=unit):
                with self.assertRaisesRegex(ValueError, "20 kg"):
                    validate_order_quantity(Decimal(quantity), unit)

        for quantity, unit in (
            ("20", "kg"),
            ("99", "kg"),
            ("0.2", "quintal"),
            ("0.02", "ton"),
        ):
            with self.subTest(quantity=quantity, unit=unit):
                validate_order_quantity(Decimal(quantity), unit)

    def test_piece_quantity_keeps_existing_validation_rules(self):
        validate_order_quantity(Decimal("1"), "piece")

    def test_piece_stock_precision_is_unchanged_by_weight_precision(self):
        piece_stock = ProductSerializer(
            data={"unit": "piece", "quantity": "2.001"},
            partial=True,
        )
        self.assertFalse(piece_stock.is_valid())
        self.assertIn("quantity", piece_stock.errors)

        tonne_stock = ProductSerializer(
            data={"unit": "ton", "quantity": "0.001"},
            partial=True,
        )
        self.assertTrue(tonne_stock.is_valid(), tonne_stock.errors)
