from django.core.cache import cache

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status

from requests.exceptions import RequestException

from .ceda_service import fetch_agmarknet_prices
from .fallback_prices import FALLBACK_APMC_PRICES


class APMCPriceView(APIView):
    permission_classes = [AllowAny]

    COMMODITIES = {
        1: "Wheat",
        5: "Jowar",
        30: "Ragi",
        49: "Tur / Arhar",
        121: "Foxtail Millet",
    }

    def get(self, request):
        from_date = request.query_params.get("from_date", "2025-03-01")
        to_date = request.query_params.get("to_date", "2025-06-01")

        cache_key = f"apmc_prices_{from_date}_{to_date}"

        # Check whether prices are already cached
        cached_data = cache.get(cache_key)

        if cached_data is not None:
            return Response(
                {
                    "source": "CEDA AGMARKNET",
                    "prices": cached_data["prices"],
                    "cached": True,
                    "fallback": cached_data["fallback"],
                    "message": cached_data.get("message", ""),
                }
            )
        all_prices = []

        try:
            # Fetch prices for each supported commodity
            for commodity_id, name in self.COMMODITIES.items():
                records = fetch_agmarknet_prices(
                    commodity_id=commodity_id,
                    from_date=from_date,
                    to_date=to_date,
                )

                for record in records:
                    all_prices.append(
                        {
                            "commodity": name,
                            "commodity_id": commodity_id,
                            "market": "Hubli (Amaragol)",
                            "market_id": 116,
                            "date": record["date"],
                            "min_price": record["min_price"],
                            "max_price": record["max_price"],
                            "modal_price": record["modal_price"],
                            "unit": "quintal",
                            "source": "CEDA AGMARKNET",
                        }
                    )

            # Cache successful CEDA results for six hours
            cache.set(
                cache_key,
                {
                    "prices": all_prices,
                    "fallback": False,
                    "message": "",
                },
                60 * 60 * 6,
            )
            return Response(
                {
                    "source": "CEDA AGMARKNET",
                    "prices": all_prices,
                    "cached": False,
                    "fallback": False,
                }
            )

        except RequestException:
            # Use previously verified historical records
            fallback_data = {
                "prices": FALLBACK_APMC_PRICES,
                "fallback": True,
                "message": (
                    "CEDA is temporarily unavailable. "
                    "Showing previously verified historical prices."
                ),
            }

            cache.set(
                cache_key,
                fallback_data,
                60 * 60,
            )

            return Response(
                {
                    "source": "CEDA AGMARKNET",
                    "prices": fallback_data["prices"],
                    "cached": False,
                    "fallback": True,
                    "message": fallback_data["message"],
                }
            )
        except (ValueError, KeyError) as error:
            return Response(
                {"error": str(error)},
                status=status.HTTP_502_BAD_GATEWAY,
            )
