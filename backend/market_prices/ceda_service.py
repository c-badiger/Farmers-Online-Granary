import os
import requests

CEDA_BASE_URL = "https://api.ceda.ashoka.edu.in/v1/agmarknet"


class CEDAConfigurationError(ValueError):
    pass


class CEDAResponseError(ValueError):
    pass


class CEDAUpstreamError(CEDAResponseError):
    pass


def get_ceda_headers():
    api_key = os.environ.get("CEDA_API_KEY")

    if not api_key:
        raise CEDAConfigurationError("CEDA_API_KEY is not configured.")

    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def _read_collection(response, endpoint_name):
    response.raise_for_status()

    result = response.json()
    if not isinstance(result, dict):
        raise CEDAResponseError(
            f"CEDA {endpoint_name} response must be an object."
        )

    output = result.get("output")
    if not isinstance(output, dict):
        raise CEDAResponseError(
            f"CEDA {endpoint_name} response must contain an output object."
        )
    if output.get("type") != "success":
        raise CEDAUpstreamError(
            f"CEDA {endpoint_name} request was unsuccessful."
        )

    records = output.get("data")
    if not isinstance(records, list):
        raise CEDAResponseError(
            f"CEDA {endpoint_name} response must contain "
            f"an output.data array."
        )

    return records


def fetch_agmarknet_geographies():
    response = requests.get(
        f"{CEDA_BASE_URL}/geographies",
        headers=get_ceda_headers(),
        timeout=30,
    )
    return _read_collection(response, "geographies")


def fetch_agmarknet_markets(
    state_id,
    district_id,
    commodity_id,
    indicator="price",
):
    response = requests.post(
        f"{CEDA_BASE_URL}/markets",
        headers=get_ceda_headers(),
        json={
            "commodity_id": commodity_id,
            "state_id": state_id,
            "district_id": district_id,
            "indicator": indicator,
        },
        timeout=30,
    )
    return _read_collection(response, "markets")


def fetch_agmarknet_prices(
    commodity_id,
    state_id=29,
    district_id=562,
    market_id=116,
    from_date="2025-03-01",
    to_date="2025-06-01",
):
    api_key = os.environ.get("CEDA_API_KEY")
    headers = get_ceda_headers()
    if not api_key:
        raise ValueError("CEDA_API_KEY is not configured.")

    url = f"{CEDA_BASE_URL}/prices"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "commodity_id": commodity_id,
        "state_id": state_id,
        "district_id": [district_id],
        "market_id": [market_id],
        "from_date": from_date,
        "to_date": to_date,
    }

    response = requests.post(
        url,
        headers=headers,
        json=payload,
        timeout=30,
    )

    response.raise_for_status()

    result = response.json()

    if result.get("output", {}).get("type") != "success":
        raise ValueError("CEDA API returned an unsuccessful response.")

    return result.get("output", {}).get("data", [])