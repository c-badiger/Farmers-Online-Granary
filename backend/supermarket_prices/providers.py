from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Iterable, Mapping, Protocol

from .models import SupermarketPrice


class ProviderStatus(str, Enum):
    OPERATIONAL = "operational"
    MANUAL_ONLY = "manual_only"
    TEMPORARILY_UNAVAILABLE = "temporarily_unavailable"
    DISABLED = "disabled"


@dataclass(frozen=True)
class ProviderDefinition:
    slug: str
    name: str
    status: ProviderStatus
    status_reason: str
    evidence_urls: tuple[str, ...]


class RetailPriceAdapter(Protocol):
    source_name: str
    source_url: str

    def fetch_products(
        self,
        *,
        product_name: str | None,
        pincode: str | None,
    ) -> Iterable[Mapping[str, object]]:
        ...


@dataclass(frozen=True)
class NormalizedRetailProduct:
    product_name: str
    brand: str
    pack_size: Decimal
    pack_unit: str
    pack_price: Decimal


PROVIDERS = {
    "dmart": ProviderDefinition(
        slug="dmart",
        name="DMart",
        status=ProviderStatus.MANUAL_ONLY,
        status_reason=(
            "No documented free price feed or explicit automated collection "
            "permission was verified. The published robots.txt disallows "
            "the /pdp/ path; publicly available pages are not authorization."
        ),
        evidence_urls=(
            "https://www.dmart.in/robots.txt",
            "https://www.dmart.in/terms-and-conditions",
        ),
    ),
    "reliance_smart": ProviderDefinition(
        slug="reliance_smart",
        name="Reliance Smart",
        status=ProviderStatus.MANUAL_ONLY,
        status_reason=(
            "No documented free price feed or explicit automated collection "
            "permission was verified. Reliance Retail's terms address "
            "platform use and intellectual property but do not grant "
            "automated price collection."
        ),
        evidence_urls=(
            "https://www.relianceretail.com/terms-and-conditions.html",
            "https://www.relianceretail.com/robots.txt",
            "https://www.reliancesmart.in/robots.txt",
        ),
    ),
    "bigbasket": ProviderDefinition(
        slug="bigbasket",
        name="BigBasket",
        status=ProviderStatus.MANUAL_ONLY,
        status_reason=(
            "No documented free price feed or explicit automated collection "
            "permission was verified. The published robots.txt disallows "
            "product detail routes; its allowance of other routes does not "
            "authorize extraction or republication."
        ),
        evidence_urls=(
            "https://www.bigbasket.com/robots.txt",
            "https://www.bigbasket.com/terms-and-conditions/",
        ),
    ),
    "jiomart": ProviderDefinition(
        slug="jiomart",
        name="JioMart",
        status=ProviderStatus.MANUAL_ONLY,
        status_reason=(
            "No documented free price feed or explicit automated collection "
            "permission was verified. The published robots.txt disallows "
            "/api/ and /ext/ routes; those routes will not be used."
        ),
        evidence_urls=(
            "https://www.jiomart.com/robots.txt",
            "https://www.jiomart.com/page/terms-and-conditions",
        ),
    ),
}

# Provider definitions are not adapters. Add an adapter only after its source
# and automated use have been verified and documented.
ADAPTERS: dict[str, RetailPriceAdapter] = {}


def normalize_product_payload(payload: Mapping) -> NormalizedRetailProduct:
    if not isinstance(payload, Mapping):
        raise ValueError("Product data must be a mapping.")

    product_name = payload.get("product_name")
    if not isinstance(product_name, str) or not product_name.strip():
        raise ValueError("A product name is required.")
    product_name = product_name.strip()
    if len(product_name) > 150:
        raise ValueError("Product name cannot exceed 150 characters.")

    brand = payload.get("brand", "")
    if not isinstance(brand, str):
        raise ValueError("Brand must be text.")
    brand = brand.strip()
    if len(brand) > 150:
        raise ValueError("Brand cannot exceed 150 characters.")

    try:
        pack_size = Decimal(str(payload["pack_size"]))
        pack_price = Decimal(str(payload["pack_price"]))
    except (KeyError, InvalidOperation, TypeError, ValueError) as error:
        raise ValueError(
            "Pack size and pack price must be valid decimal values."
        ) from error

    if not pack_size.is_finite() or pack_size <= 0:
        raise ValueError("Pack size must be a positive finite value.")
    if not pack_price.is_finite() or pack_price <= 0:
        raise ValueError("Pack price must be a positive finite value.")

    pack_unit = payload.get("pack_unit")
    if not isinstance(pack_unit, str):
        raise ValueError("Pack unit must be text.")
    pack_unit = pack_unit.strip().lower()
    if pack_unit not in SupermarketPrice.PackUnit.values:
        raise ValueError("Pack unit is unsupported.")

    return NormalizedRetailProduct(
        product_name=product_name,
        brand=brand,
        pack_size=pack_size,
        pack_unit=pack_unit,
        pack_price=pack_price,
    )


def serialize_provider(provider: ProviderDefinition) -> dict:
    return {
        "id": provider.slug,
        "name": provider.name,
        "status": provider.status.value,
        "status_reason": provider.status_reason,
        "evidence_urls": list(provider.evidence_urls),
    }
