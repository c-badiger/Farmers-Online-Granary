from django.core.cache import cache

from rest_framework import serializers, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny

from requests.exceptions import RequestException

from .ceda_service import (
    CEDAConfigurationError,
    CEDAUpstreamError,
    fetch_agmarknet_geographies,
    fetch_agmarknet_markets,
    fetch_agmarknet_prices,
)
from .fallback_prices import FALLBACK_APMC_PRICES


GEOGRAPHIES_CACHE_KEY = "ceda_agmarknet_geographies_v2"
GEOGRAPHIES_CACHE_TTL = 60 * 60 * 24
MARKETS_CACHE_TTL = 60 * 60 * 6
MARKET_INDICATOR = "price"
MARKETS_CACHE_KEY_VERSION = "v2"


class PositiveIDField(serializers.IntegerField):
    default_error_messages = {
        "required": "This ID is required.",
        "invalid": "Enter a valid positive integer ID.",
        "min_value": "ID must be a positive integer.",
    }

    def __init__(self, **kwargs):
        super().__init__(min_value=1, **kwargs)


class MarketLookupQuerySerializer(serializers.Serializer):
    state_id = PositiveIDField()
    district_id = PositiveIDField()
    commodity_id = PositiveIDField()


class APMCSelectedPriceQuerySerializer(serializers.Serializer):
    state_id = PositiveIDField()
    district_id = PositiveIDField()
    commodity_id = PositiveIDField()
    market_id = PositiveIDField()


def _normalize_geographies(geographies):
    normalized = []
    states_by_id = {}
    districts_by_state = {}

    for record in geographies:
        if not isinstance(record, dict):
            raise ValueError("CEDA returned an invalid geography record.")

        state_id = record.get("census_state_id")
        state_name = record.get("census_state_name")
        district_id = record.get("census_district_id")
        district_name = record.get("census_district_name")
        if (
            type(state_id) is not int
            or state_id <= 0
            or not isinstance(state_name, str)
            or type(district_id) is not int
            or district_id <= 0
            or not isinstance(district_name, str)
        ):
            raise ValueError("CEDA returned an invalid geography record.")

        state = states_by_id.get(state_id)
        if state is None:
            state = {
                "state_id": state_id,
                "state_name": state_name,
                "districts": [],
            }
            states_by_id[state_id] = state
            districts_by_state[state_id] = {}
            normalized.append(state)
        elif state["state_name"] != state_name:
            raise ValueError("CEDA returned conflicting state names.")

        districts = districts_by_state[state_id]
        existing_district_name = districts.get(district_id)
        if existing_district_name is not None:
            if existing_district_name != district_name:
                raise ValueError("CEDA returned conflicting district names.")
            continue

        districts[district_id] = district_name
        state["districts"].append(
            {
                "district_id": district_id,
                "district_name": district_name,
            }
        )

    return normalized


def _normalize_markets(markets):
    normalized = []
    for market in markets:
        if not isinstance(market, dict):
            raise ValueError("CEDA returned an invalid market record.")

        market_id = market.get("market_id")
        market_name = market.get("market_name")
        state_id = market.get("census_state_id")
        district_id = market.get("census_district_id")
        if (
            type(market_id) is not int
            or market_id <= 0
            or not isinstance(market_name, str)
            or type(state_id) is not int
            or state_id <= 0
            or type(district_id) is not int
            or district_id <= 0
        ):
            raise ValueError("CEDA returned an invalid market record.")
        normalized.append(
            {
                "market_id": market_id,
                "market_name": market_name,
                "state_id": state_id,
                "district_id": district_id,
            }
        )

    return normalized


def _get_market_for_selection(state_id, district_id, commodity_id, market_id):
    cache_key = (
        f"ceda_agmarknet_markets_{MARKETS_CACHE_KEY_VERSION}_"
        f"{state_id}_{district_id}_{commodity_id}_{MARKET_INDICATOR}"
    )
    markets = cache.get(cache_key)
    if markets is None:
        markets = _normalize_markets(
            fetch_agmarknet_markets(
                state_id=state_id,
                district_id=district_id,
                commodity_id=commodity_id,
                indicator=MARKET_INDICATOR,
            )
        )
        cache.set(cache_key, markets, MARKETS_CACHE_TTL)

    return next(
        (market for market in markets if market["market_id"] == market_id),
        None,
    )


class APMCGeographiesView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        cached_data = cache.get(GEOGRAPHIES_CACHE_KEY)
        if cached_data is not None:
            return Response(
                {
                    "geographies": cached_data,
                    "cached": True,
                    **(
                        {"message": "No geography data is currently available."}
                        if not cached_data
                        else {}
                    ),
                }
            )

        try:
            geographies = _normalize_geographies(
                fetch_agmarknet_geographies()
            )
        except CEDAConfigurationError:
            return Response(
                {"error": "CEDA credentials are not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except RequestException:
            return Response(
                {"error": "CEDA geography lookup failed."},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except CEDAUpstreamError:
            return Response(
                {"error": "CEDA geography request was unsuccessful."},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except ValueError as error:
            return Response(
                {"error": f"CEDA returned invalid geography data: {error}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        cache.set(
            GEOGRAPHIES_CACHE_KEY,
            geographies,
            GEOGRAPHIES_CACHE_TTL,
        )
        return Response(
            {
                "geographies": geographies,
                "cached": False,
                **(
                    {"message": "No geography data is currently available."}
                    if not geographies
                    else {}
                ),
            }
        )


class APMCMarketsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        query_serializer = MarketLookupQuerySerializer(
            data=request.query_params
        )
        query_serializer.is_valid(raise_exception=True)
        query = query_serializer.validated_data
        state_id = query["state_id"]
        district_id = query["district_id"]
        commodity_id = query["commodity_id"]
        cache_key = (
            f"ceda_agmarknet_markets_{MARKETS_CACHE_KEY_VERSION}_"
            f"{state_id}_{district_id}_"
            f"{commodity_id}_{MARKET_INDICATOR}"
        )

        cached_data = cache.get(cache_key)
        if cached_data is not None:
            return Response(
                {
                    "markets": cached_data,
                    "cached": True,
                    **(
                        {"message": "No markets are available for this selection."}
                        if not cached_data
                        else {}
                    ),
                }
            )

        try:
            markets = _normalize_markets(
                fetch_agmarknet_markets(
                    state_id=state_id,
                    district_id=district_id,
                    commodity_id=commodity_id,
                    indicator=MARKET_INDICATOR,
                )
            )
        except CEDAConfigurationError:
            return Response(
                {"error": "CEDA credentials are not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except RequestException:
            return Response(
                {"error": "CEDA market lookup failed."},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except CEDAUpstreamError:
            return Response(
                {"error": "CEDA market request was unsuccessful."},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except ValueError as error:
            return Response(
                {"error": f"CEDA returned invalid market data: {error}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        cache.set(cache_key, markets, MARKETS_CACHE_TTL)
        return Response(
            {
                "markets": markets,
                "cached": False,
                **(
                    {"message": "No markets are available for this selection."}
                    if not markets
                    else {}
                ),
            }
        )


class APMCPriceView(APIView):
    permission_classes = [AllowAny]

    COMMODITIES = {
        1: "Wheat",
        3: "Rice",
        5: "Jowar",
        30: "Ragi",
        49: "Tur / Arhar",
        121: "Foxtail Millet",
    }

    def get(self, request):
        from_date = request.query_params.get("from_date", "2025-03-01")
        to_date = request.query_params.get("to_date", "2025-06-01")

        selection_fields = (
            "state_id",
            "district_id",
            "commodity_id",
            "market_id",
        )
        provided_fields = [
            field
            for field in selection_fields
            if field in request.query_params
        ]
        if provided_fields:
            if len(provided_fields) != len(selection_fields):
                return Response(
                    {
                        "error": (
                            "Provide state_id, district_id, commodity_id, "
                            "and market_id together."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            query_serializer = APMCSelectedPriceQuerySerializer(
                data=request.query_params
            )
            if not query_serializer.is_valid():
                return Response(
                    {
                        "error": (
                            "All APMC selection IDs must be positive integers."
                        ),
                        "details": query_serializer.errors,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            selection = query_serializer.validated_data
            state_id = selection["state_id"]
            district_id = selection["district_id"]
            commodity_id = selection["commodity_id"]
            market_id = selection["market_id"]
            commodity_name = self.COMMODITIES.get(commodity_id)
            if commodity_name is None:
                return Response(
                    {
                        "error": (
                            "The selected commodity is not supported by "
                            "the APMC price service."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            cache_key = (
                f"apmc_prices_dynamic_v1_{from_date}_{to_date}_"
                f"{state_id}_{district_id}_{commodity_id}_{market_id}"
            )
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

            try:
                market = _get_market_for_selection(
                    state_id=state_id,
                    district_id=district_id,
                    commodity_id=commodity_id,
                    market_id=market_id,
                )
                if market is None:
                    return Response(
                        {
                            "error": (
                                "The selected market is not available for "
                                "the selected state, district, and commodity."
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                records = fetch_agmarknet_prices(
                    commodity_id=commodity_id,
                    state_id=state_id,
                    district_id=district_id,
                    market_id=market_id,
                    from_date=from_date,
                    to_date=to_date,
                )
                if not isinstance(records, list) or any(
                    not isinstance(record, dict) for record in records
                ):
                    raise ValueError(
                        "CEDA returned an invalid price record list."
                    )

                prices = [
                    {
                        "commodity": commodity_name,
                        "commodity_id": commodity_id,
                        "market": market["market_name"],
                        "market_id": market_id,
                        "date": record["date"],
                        "min_price": record["min_price"],
                        "max_price": record["max_price"],
                        "modal_price": record["modal_price"],
                        "unit": "quintal",
                        "source": "CEDA AGMARKNET",
                    }
                    for record in records
                ]
                cache.set(
                    cache_key,
                    {
                        "prices": prices,
                        "fallback": False,
                        "message": "",
                    },
                    60 * 60 * 6,
                )
                return Response(
                    {
                        "source": "CEDA AGMARKNET",
                        "prices": prices,
                        "cached": False,
                        "fallback": False,
                    }
                )
            except CEDAConfigurationError:
                return Response(
                    {"error": "CEDA credentials are not configured."},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            except RequestException:
                return Response(
                    {"error": "CEDA market price lookup failed."},
                    status=status.HTTP_502_BAD_GATEWAY,
                )
            except (ValueError, KeyError) as error:
                return Response(
                    {
                        "error": (
                            "CEDA returned invalid market price data: "
                            f"{error}"
                        )
                    },
                    status=status.HTTP_502_BAD_GATEWAY,
                )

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
