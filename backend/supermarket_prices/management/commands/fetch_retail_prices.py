from django.core.management.base import BaseCommand, CommandError

from supermarket_prices.fetching import initiate_fetch
from supermarket_prices.providers import PROVIDERS
from supermarket_prices.serializers import RetailPriceFetchSerializer


class Command(BaseCommand):
    help = "Request a retail price fetch from a verified provider."

    def add_arguments(self, parser):
        parser.add_argument(
            "--provider",
            required=True,
            choices=tuple(PROVIDERS),
            help="Provider key (for example: dmart, bigbasket, jiomart).",
        )
        parser.add_argument(
            "--product-name",
            dest="product_name",
            help="Optional product-name filter.",
        )
        parser.add_argument(
            "--pincode",
            help="Optional six-digit service-area filter.",
        )

    def handle(self, *args, **options):
        request_data = {
            key: options[key]
            for key in ("provider", "product_name", "pincode")
            if options.get(key) is not None
        }
        serializer = RetailPriceFetchSerializer(data=request_data)
        if not serializer.is_valid():
            raise CommandError(str(serializer.errors))

        result = initiate_fetch(
            serializer.validated_data.pop("provider"),
            serializer.validated_data,
        )
        raise CommandError(
            f"Fetch run {result['fetch_run_id']} failed for "
            f"{result['provider']}: {result['message']}"
        )
