from django.db import transaction
from django.utils import timezone

from .models import Supermarket, SupermarketPriceFetchRun
from .providers import ADAPTERS, PROVIDERS, ProviderStatus


@transaction.atomic
def initiate_fetch(provider_slug, filters):
    provider = PROVIDERS[provider_slug]
    adapter = ADAPTERS.get(provider_slug)
    if provider.status == ProviderStatus.OPERATIONAL and adapter is not None:
        error_summary = (
            "An operational adapter is registered, but fetch execution "
            "is not available in this release."
        )
    elif provider.status == ProviderStatus.TEMPORARILY_UNAVAILABLE:
        error_summary = "The provider is temporarily unavailable."
    elif provider.status == ProviderStatus.DISABLED:
        error_summary = "The provider integration is disabled."
    elif provider.status == ProviderStatus.OPERATIONAL:
        error_summary = "No adapter is registered for this provider."
    else:
        error_summary = (
            "No verified, authorized automatic source is available; "
            "enter prices manually."
        )

    supermarket = Supermarket.objects.filter(
        name__iexact=provider.name,
    ).first()
    if supermarket is None:
        return {
            "provider": provider.slug,
            "provider_status": provider.status.value,
            "fetch_run_id": None,
            "status": SupermarketPriceFetchRun.Status.FAILED,
            "message": (
                f"{error_summary} No matching supermarket record exists, "
                "so no fetch run was recorded."
            ),
        }

    fetch_run = SupermarketPriceFetchRun.objects.create(
        supermarket=supermarket,
        status=SupermarketPriceFetchRun.Status.RUNNING,
        source_metadata={
            "provider": provider.slug,
            "provider_status": provider.status.value,
            "filters": filters,
        },
    )
    fetch_run.status = SupermarketPriceFetchRun.Status.FAILED
    fetch_run.completed_at = timezone.now()
    fetch_run.error_summary = error_summary
    fetch_run.save(
        update_fields=["status", "completed_at", "error_summary"],
    )

    return {
        "provider": provider.slug,
        "provider_status": provider.status.value,
        "fetch_run_id": fetch_run.pk,
        "status": fetch_run.status,
        "message": error_summary,
    }
