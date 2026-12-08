import os
from unittest.mock import Mock, patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient
from requests.exceptions import Timeout

from market_prices.ceda_service import (
    CEDA_BASE_URL,
    CEDAConfigurationError,
    CEDAResponseError,
    CEDAUpstreamError,
    fetch_agmarknet_geographies,
    fetch_agmarknet_markets,
)
from market_prices.fallback_prices import FALLBACK_APMC_PRICES


@override_settings(
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "market-prices-tests",
        }
    }
)
class CEDAServiceTests(TestCase):
    def test_geographies_reads_live_wrapper_and_uses_authentication(self):
        response = Mock()
        records = [
            {
                "census_state_id": 29,
                "census_state_name": "Karnataka",
                "census_district_id": 562,
                "census_district_name": "Dharwad",
            }
        ]
        response.json.return_value = {
            "output": {"type": "success", "data": records}
        }

        with patch.dict(os.environ, {"CEDA_API_KEY": "test-key"}):
            with patch(
                "market_prices.ceda_service.requests.get",
                return_value=response,
            ) as request:
                self.assertEqual(fetch_agmarknet_geographies(), records)

        request.assert_called_once_with(
            f"{CEDA_BASE_URL}/geographies",
            headers={
                "Authorization": "Bearer test-key",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            timeout=30,
        )
        response.raise_for_status.assert_called_once_with()

    def test_markets_reads_live_wrapper_and_sends_expected_payload(self):
        response = Mock()
        records = [
            {
                "market_id": 116,
                "market_name": "Hubli (Amaragol)",
                "census_state_id": 29,
                "census_district_id": 562,
            }
        ]
        response.json.return_value = {
            "output": {"type": "success", "data": records}
        }

        with patch.dict(os.environ, {"CEDA_API_KEY": "test-key"}):
            with patch(
                "market_prices.ceda_service.requests.post",
                return_value=response,
            ) as request:
                self.assertEqual(
                    fetch_agmarknet_markets(
                        state_id=29,
                        district_id=562,
                        commodity_id=30,
                        indicator="price",
                    ),
                    records,
                )

        request.assert_called_once_with(
            f"{CEDA_BASE_URL}/markets",
            headers={
                "Authorization": "Bearer test-key",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json={
                "commodity_id": 30,
                "state_id": 29,
                "district_id": 562,
                "indicator": "price",
            },
            timeout=30,
        )
        response.raise_for_status.assert_called_once_with()

    def test_unsuccessful_output_type_raises_upstream_error(self):
        response = Mock()
        response.json.return_value = {
            "output": {"type": "error", "data": []}
        }

        with patch.dict(os.environ, {"CEDA_API_KEY": "test-key"}):
            with patch(
                "market_prices.ceda_service.requests.get",
                return_value=response,
            ):
                with self.assertRaises(CEDAUpstreamError):
                    fetch_agmarknet_geographies()

    def test_malformed_output_data_raises_response_error(self):
        response = Mock()
        response.json.return_value = {
            "output": {"type": "success", "data": None}
        }

        with patch.dict(os.environ, {"CEDA_API_KEY": "test-key"}):
            with patch(
                "market_prices.ceda_service.requests.get",
                return_value=response,
            ):
                with self.assertRaises(CEDAResponseError):
                    fetch_agmarknet_geographies()


@override_settings(
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "market-prices-tests",
        }
    }
)
class APMCCatalogViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        cache.clear()

    @patch("market_prices.views.fetch_agmarknet_geographies")
    def test_geographies_is_public_normalized_and_cached(self, fetch_geographies):
        fetch_geographies.return_value = [
            {
                "census_state_id": 29,
                "census_state_name": "Karnataka",
                "census_district_id": 562,
                "census_district_name": "Dharwad",
                "private_field": "not returned",
            },
            {
                "census_state_id": 29,
                "census_state_name": "Karnataka",
                "census_district_id": 555,
                "census_district_name": "Belgaum",
            },
            {
                "census_state_id": 29,
                "census_state_name": "Karnataka",
                "census_district_id": 562,
                "census_district_name": "Dharwad",
            },
            {
                "census_state_id": 1,
                "census_state_name": "Jammu & Kashmir",
                "census_district_id": 1,
                "census_district_name": "Kupwara",
            },
        ]
        cache.set(
            "ceda_agmarknet_geographies",
            [{"invalid": "legacy cached data"}],
            60,
        )

        url = reverse("apmc-geographies")
        first_response = self.client.get(url)
        cached_response = self.client.get(url)

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(
            first_response.data["geographies"],
            [
                {
                    "state_id": 29,
                    "state_name": "Karnataka",
                    "districts": [
                        {
                            "district_id": 562,
                            "district_name": "Dharwad",
                        },
                        {
                            "district_id": 555,
                            "district_name": "Belgaum",
                        },
                    ],
                },
                {
                    "state_id": 1,
                    "state_name": "Jammu & Kashmir",
                    "districts": [
                        {
                            "district_id": 1,
                            "district_name": "Kupwara",
                        }
                    ],
                }
            ],
        )
        self.assertFalse(first_response.data["cached"])
        self.assertTrue(cached_response.data["cached"])
        fetch_geographies.assert_called_once_with()

    @patch("market_prices.views.fetch_agmarknet_geographies")
    def test_empty_geographies_are_returned_clearly(self, fetch_geographies):
        fetch_geographies.return_value = []

        response = self.client.get(reverse("apmc-geographies"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["geographies"], [])
        self.assertIn("message", response.data)

    @patch("market_prices.views.fetch_agmarknet_markets")
    def test_market_lookup_requires_positive_integer_ids(self, fetch_markets):
        url = reverse("apmc-markets")
        valid_params = {
            "state_id": "29",
            "district_id": "562",
            "commodity_id": "30",
        }
        invalid_params = [
            {},
            {**valid_params, "state_id": "0"},
            {**valid_params, "district_id": "-1"},
            {**valid_params, "commodity_id": "not-an-id"},
        ]

        for params in invalid_params:
            with self.subTest(params=params):
                response = self.client.get(url, params)
                self.assertEqual(response.status_code, 400)

        fetch_markets.assert_not_called()

    @patch("market_prices.views.fetch_agmarknet_markets")
    def test_market_lookup_is_normalized_and_cache_is_scoped(self, fetch_markets):
        fetch_markets.return_value = [
            {
                "market_id": 116,
                "market_name": "Hubli (Amaragol)",
                "census_state_id": 29,
                "census_district_id": 562,
                "private_field": "not returned",
            }
        ]
        url = reverse("apmc-markets")
        base_params = {
            "state_id": "29",
            "district_id": "562",
            "commodity_id": "30",
        }
        cache.set(
            "ceda_agmarknet_markets_29_562_30_price",
            {"invalid": "legacy cached data"},
            60,
        )

        first_response = self.client.get(url, base_params)
        cached_response = self.client.get(url, base_params)
        self.client.get(url, {**base_params, "state_id": "8"})
        self.client.get(url, {**base_params, "district_id": "104"})
        self.client.get(url, {**base_params, "commodity_id": "1"})

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(
            first_response.data["markets"],
            [
                {
                    "market_id": 116,
                    "market_name": "Hubli (Amaragol)",
                    "state_id": 29,
                    "district_id": 562,
                }
            ],
        )
        self.assertFalse(first_response.data["cached"])
        self.assertTrue(cached_response.data["cached"])
        self.assertEqual(fetch_markets.call_count, 4)
        fetch_markets.assert_any_call(
            state_id=29,
            district_id=562,
            commodity_id=30,
            indicator="price",
        )

    @patch("market_prices.views.fetch_agmarknet_markets")
    def test_empty_markets_are_returned_clearly(self, fetch_markets):
        fetch_markets.return_value = []

        response = self.client.get(
            reverse("apmc-markets"),
            {"state_id": 29, "district_id": 562, "commodity_id": 30},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["markets"], [])
        self.assertIn("message", response.data)

    @patch(
        "market_prices.views.fetch_agmarknet_markets",
        side_effect=CEDAUpstreamError(
            "CEDA markets request was unsuccessful."
        ),
    )
    def test_unsuccessful_upstream_response_is_not_an_empty_success(
        self,
        fetch_markets,
    ):
        response = self.client.get(
            reverse("apmc-markets"),
            {"state_id": 29, "district_id": 562, "commodity_id": 30},
        )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(
            response.data["error"],
            "CEDA market request was unsuccessful.",
        )
        fetch_markets.assert_called_once()

    @patch("market_prices.views.fetch_agmarknet_geographies")
    def test_malformed_geography_records_return_gateway_error(
        self,
        fetch_geographies,
    ):
        fetch_geographies.return_value = [
            {
                "census_state_id": 29,
                "census_state_name": "Karnataka",
                "census_district_id": "562",
                "census_district_name": "Dharwad",
            }
        ]

        response = self.client.get(reverse("apmc-geographies"))

        self.assertEqual(response.status_code, 502)
        self.assertIn("invalid geography data", response.data["error"])

    @patch("market_prices.views.fetch_agmarknet_markets")
    def test_malformed_market_records_return_gateway_error(self, fetch_markets):
        fetch_markets.return_value = [
            {
                "market_id": 116,
                "market_name": "Hubli (Amaragol)",
                "census_district_id": 562,
            }
        ]

        response = self.client.get(
            reverse("apmc-markets"),
            {"state_id": 29, "district_id": 562, "commodity_id": 30},
        )

        self.assertEqual(response.status_code, 502)
        self.assertIn("invalid market data", response.data["error"])

    @patch("market_prices.views.fetch_agmarknet_markets")
    def test_upstream_request_failure_returns_gateway_error(self, fetch_markets):
        from requests.exceptions import Timeout

        fetch_markets.side_effect = Timeout()

        response = self.client.get(
            reverse("apmc-markets"),
            {"state_id": 29, "district_id": 562, "commodity_id": 30},
        )

        self.assertEqual(response.status_code, 502)
        self.assertIn("error", response.data)

    @patch(
        "market_prices.views.fetch_agmarknet_geographies",
        side_effect=CEDAConfigurationError("CEDA API key is not configured."),
    )
    def test_missing_ceda_credentials_return_service_error(self, fetch_geographies):
        response = self.client.get(reverse("apmc-geographies"))

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.data["error"],
            "CEDA credentials are not configured.",
        )
        fetch_geographies.assert_called_once_with()

    @patch(
        "market_prices.views.fetch_agmarknet_prices",
        return_value=[
            {
                "date": "2025-05-21T00:00:00.000Z",
                "min_price": 2220,
                "max_price": 2369,
                "modal_price": 2260,
            }
        ],
    )
    def test_existing_apmc_prices_route_remains_available(self, fetch_prices):
        response = self.client.get(reverse("apmc-prices"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["source"], "CEDA AGMARKNET")
        self.assertEqual(len(response.data["prices"]), 6)
        self.assertEqual(
            response.data["prices"][0],
            {
                "commodity": "Wheat",
                "commodity_id": 1,
                "market": "Hubli (Amaragol)",
                "market_id": 116,
                "date": "2025-05-21T00:00:00.000Z",
                "min_price": 2220,
                "max_price": 2369,
                "modal_price": 2260,
                "unit": "quintal",
                "source": "CEDA AGMARKNET",
            },
        )
        self.assertFalse(response.data["fallback"])
        self.assertIn("cached", response.data)
        self.assertEqual(fetch_prices.call_count, 6)
        fetch_prices.assert_any_call(
            commodity_id=1,
            from_date="2025-03-01",
            to_date="2025-06-01",
        )
        fetch_prices.assert_any_call(
            commodity_id=3,
            from_date="2025-03-01",
            to_date="2025-06-01",
        )
        rice_price = next(
            price
            for price in response.data["prices"]
            if price["commodity_id"] == 3
        )
        self.assertEqual(rice_price["commodity"], "Rice")

    def test_selected_commodity_must_be_supported(self):
        response = self.client.get(
            reverse("apmc-prices"),
            {
                "state_id": 29,
                "district_id": 562,
                "commodity_id": 999,
                "market_id": 116,
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("not supported", response.data["error"])

    def test_selected_market_prices_use_selected_ids_and_labels(self):
        selected_market = {
            "market_id": 116,
            "market_name": "Hubli (Amaragol)",
            "census_state_id": 29,
            "census_district_id": 562,
        }
        price_record = {
            "date": "2025-05-21T00:00:00.000Z",
            "min_price": 2220,
            "max_price": 2369,
            "modal_price": 2260,
        }

        with patch(
            "market_prices.views.fetch_agmarknet_markets",
            return_value=[selected_market],
        ) as fetch_markets:
            with patch(
                "market_prices.views.fetch_agmarknet_prices",
                return_value=[price_record],
            ) as fetch_prices:
                response = self.client.get(
                    reverse("apmc-prices"),
                    {
                        "state_id": 29,
                        "district_id": 562,
                        "commodity_id": 1,
                        "market_id": 116,
                    },
                )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["source"], "CEDA AGMARKNET")
        self.assertFalse(response.data["fallback"])
        self.assertEqual(
            response.data["prices"],
            [
                {
                    "commodity": "Wheat",
                    "commodity_id": 1,
                    "market": "Hubli (Amaragol)",
                    "market_id": 116,
                    **price_record,
                    "unit": "quintal",
                    "source": "CEDA AGMARKNET",
                }
            ],
        )
        fetch_markets.assert_called_once_with(
            state_id=29,
            district_id=562,
            commodity_id=1,
            indicator="price",
        )
        fetch_prices.assert_called_once_with(
            commodity_id=1,
            state_id=29,
            district_id=562,
            market_id=116,
            from_date="2025-03-01",
            to_date="2025-06-01",
        )

    def test_selected_rice_prices_use_agmarknet_commodity_id_three(self):
        selected_market = {
            "market_id": 116,
            "market_name": "Hubli (Amaragol)",
            "census_state_id": 29,
            "census_district_id": 562,
        }
        price_record = {
            "date": "2025-05-21T00:00:00.000Z",
            "min_price": 2220,
            "max_price": 2369,
            "modal_price": 2260,
        }

        with patch(
            "market_prices.views.fetch_agmarknet_markets",
            return_value=[selected_market],
        ) as fetch_markets:
            with patch(
                "market_prices.views.fetch_agmarknet_prices",
                return_value=[price_record],
            ) as fetch_prices:
                response = self.client.get(
                    reverse("apmc-prices"),
                    {
                        "state_id": 29,
                        "district_id": 562,
                        "commodity_id": 3,
                        "market_id": 116,
                    },
                )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["prices"],
            [
                {
                    "commodity": "Rice",
                    "commodity_id": 3,
                    "market": "Hubli (Amaragol)",
                    "market_id": 116,
                    **price_record,
                    "unit": "quintal",
                    "source": "CEDA AGMARKNET",
                }
            ],
        )
        fetch_markets.assert_called_once_with(
            state_id=29,
            district_id=562,
            commodity_id=3,
            indicator="price",
        )
        fetch_prices.assert_called_once_with(
            commodity_id=3,
            state_id=29,
            district_id=562,
            market_id=116,
            from_date="2025-03-01",
            to_date="2025-06-01",
        )

    def test_partial_selection_parameters_return_clear_validation_error(self):
        selection = {
            "state_id": 29,
            "district_id": 562,
            "commodity_id": 1,
            "market_id": 116,
        }
        partial_selections = [
            {"state_id": selection["state_id"]},
            {key: value for key, value in selection.items() if key != "market_id"},
            {key: value for key, value in selection.items() if key != "state_id"},
        ]

        for params in partial_selections:
            with self.subTest(params=params):
                response = self.client.get(reverse("apmc-prices"), params)

                self.assertEqual(response.status_code, 400)
                self.assertIn("Provide state_id", response.data["error"])

    def test_selected_ids_must_be_positive_integers(self):
        valid_selection = {
            "state_id": "29",
            "district_id": "562",
            "commodity_id": "1",
            "market_id": "116",
        }
        invalid_values = ["not-an-id", "0", "-1"]

        with patch("market_prices.views.fetch_agmarknet_markets") as fetch_markets:
            with patch(
                "market_prices.views.fetch_agmarknet_prices"
            ) as fetch_prices:
                for field in valid_selection:
                    for invalid_value in invalid_values:
                        params = {
                            **valid_selection,
                            field: invalid_value,
                        }
                        with self.subTest(field=field, value=invalid_value):
                            response = self.client.get(
                                reverse("apmc-prices"),
                                params,
                            )

                            self.assertEqual(response.status_code, 400)
                            self.assertIn(
                                "positive integers",
                                response.data["error"],
                            )

        fetch_markets.assert_not_called()
        fetch_prices.assert_not_called()

    def test_dynamic_price_cache_keys_include_market_and_commodity(self):
        def market_records(state_id, district_id, commodity_id, indicator):
            return [
                {
                    "market_id": 115,
                    "market_name": "Dharwar",
                    "census_state_id": state_id,
                    "census_district_id": district_id,
                },
                {
                    "market_id": 116,
                    "market_name": "Hubli (Amaragol)",
                    "census_state_id": state_id,
                    "census_district_id": district_id,
                },
            ]

        params = {
            "state_id": 29,
            "district_id": 562,
            "commodity_id": 1,
            "market_id": 116,
        }
        other_market = {**params, "market_id": 115}
        other_commodity = {**params, "commodity_id": 5}

        with patch(
            "market_prices.views.fetch_agmarknet_markets",
            side_effect=market_records,
        ) as fetch_markets:
            with patch(
                "market_prices.views.fetch_agmarknet_prices",
                return_value=[],
            ) as fetch_prices:
                responses = [
                    self.client.get(reverse("apmc-prices"), selection)
                    for selection in (params, other_market, other_commodity)
                ]

        self.assertTrue(all(response.status_code == 200 for response in responses))
        self.assertEqual(fetch_prices.call_count, 3)
        self.assertEqual(fetch_markets.call_count, 2)

        cache_keys = [
            "apmc_prices_dynamic_v1_2025-03-01_2025-06-01_29_562_1_116",
            "apmc_prices_dynamic_v1_2025-03-01_2025-06-01_29_562_1_115",
            "apmc_prices_dynamic_v1_2025-03-01_2025-06-01_29_562_5_116",
        ]
        self.assertEqual(len(set(cache_keys)), 3)
        for cache_key in cache_keys:
            with self.subTest(cache_key=cache_key):
                self.assertIsNotNone(cache.get(cache_key))

    def test_dynamic_price_failure_does_not_return_hubli_fallback(self):
        with patch(
            "market_prices.views.fetch_agmarknet_markets",
            return_value=[
                {
                    "market_id": 115,
                    "market_name": "Dharwar",
                    "census_state_id": 29,
                    "census_district_id": 562,
                }
            ],
        ):
            with patch(
                "market_prices.views.fetch_agmarknet_prices",
                side_effect=Timeout("CEDA is unavailable"),
            ):
                response = self.client.get(
                    reverse("apmc-prices"),
                    {
                        "state_id": 29,
                        "district_id": 562,
                        "commodity_id": 1,
                        "market_id": 115,
                    },
                )

        self.assertEqual(response.status_code, 502)
        self.assertIn("error", response.data)
        self.assertNotIn("prices", response.data)
        self.assertNotIn(FALLBACK_APMC_PRICES, response.data.values())

    @patch(
        "market_prices.views.fetch_agmarknet_prices",
        side_effect=Timeout("CEDA is unavailable"),
    )
    def test_legacy_request_still_uses_hubli_fallback(self, fetch_prices):
        response = self.client.get(reverse("apmc-prices"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["source"], "CEDA AGMARKNET")
        self.assertEqual(response.data["prices"], FALLBACK_APMC_PRICES)
        self.assertTrue(response.data["fallback"])
        self.assertTrue(response.data["message"])
        self.assertEqual(fetch_prices.call_count, 1)
