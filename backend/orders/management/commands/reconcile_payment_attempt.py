from django.core.management.base import BaseCommand, CommandError

from orders.models import PaymentAttempt
from orders.payment_services import (
    PaymentNotEligible,
    PaymentReconciliationRequired,
    RazorpayProviderError,
    confirm_provider_order_absent,
    reconcile_razorpay_order_by_id,
    reconcile_razorpay_order_creation,
)


class Command(BaseCommand):
    help = (
        "Reconcile a payment attempt by its Razorpay receipt. For an empty lookup, "
        "manual absence confirmation requires checking Razorpay Dashboard and "
        "allowing the provider's order-creation processing window to settle."
    )

    def add_arguments(self, parser):
        parser.add_argument("attempt_id", type=int)
        reconciliation_group = parser.add_mutually_exclusive_group()
        reconciliation_group.add_argument(
            "--confirm-provider-order-absent",
            action="store_true",
            help="Manually confirm that the provider order is absent after a no-match lookup.",
        )
        reconciliation_group.add_argument(
            "--provider-order-id",
            help="Manually match a provider order after checking its details in the dashboard.",
        )
        parser.add_argument(
            "--reason",
            default="",
            help="Required audit note for manual reconciliation.",
        )

    def handle(self, *args, **options):
        try:
            attempt = PaymentAttempt.objects.get(pk=options["attempt_id"])
        except PaymentAttempt.DoesNotExist as exc:
            raise CommandError("Payment attempt was not found.") from exc

        if options["confirm_provider_order_absent"]:
            try:
                attempt = confirm_provider_order_absent(
                    attempt.pk,
                    options["reason"],
                )
            except PaymentNotEligible as exc:
                raise CommandError(str(exc)) from exc
            self.stdout.write(
                self.style.SUCCESS(
                    f"Attempt {attempt.pk} marked failed after manual absence confirmation."
                )
            )
            return

        if options["provider_order_id"]:
            try:
                attempt = reconcile_razorpay_order_by_id(
                    attempt.pk,
                    options["provider_order_id"],
                    options["reason"],
                )
            except (
                PaymentNotEligible,
                PaymentReconciliationRequired,
                RazorpayProviderError,
            ) as exc:
                raise CommandError(str(exc)) from exc
            self.stdout.write(
                self.style.SUCCESS(
                    f"Attempt {attempt.pk} reconciled as {attempt.status}."
                )
            )
            return

        try:
            attempt = reconcile_razorpay_order_creation(attempt)
        except (
            PaymentNotEligible,
            PaymentReconciliationRequired,
            RazorpayProviderError,
        ) as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"Attempt {attempt.pk} reconciled as {attempt.status}."
            )
        )
