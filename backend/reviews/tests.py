from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import UserProfile
from orders.models import Order, OrderItem
from products.models import Product
from reviews.models import FarmerReview, ReviewModerationAudit, ReviewReport


class FarmerReviewApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = self.create_profile(
            "review-customer",
            "customer",
            "1111111111",
        )
        self.other_customer = self.create_profile(
            "other-customer",
            "customer",
            "2222222222",
        )
        self.farmer = self.create_profile(
            "review-farmer",
            "farmer",
            "3333333333",
            is_public_profile=True,
        )
        self.other_farmer = self.create_profile(
            "other-farmer",
            "farmer",
            "4444444444",
        )
        self.admin = get_user_model().objects.create_user(
            username="review-admin",
            password="test-password",
            is_staff=True,
        )
        self.product = self.create_product(self.farmer, "Ragi")
        self.other_product = self.create_product(self.other_farmer, "Wheat")
        self.order = Order.objects.create(
            buyer=self.customer,
            status="completed",
        )
        self.create_order_item(self.order, self.product, self.farmer)
        self.create_order_item(self.order, self.other_product, self.other_farmer)

    def create_profile(self, username, role, mobile, **profile_fields):
        user = get_user_model().objects.create_user(
            username=username,
            password="test-password",
            first_name=username.title(),
        )
        return UserProfile.objects.create(
            user=user,
            role=role,
            mobile=mobile,
            **profile_fields,
        )

    def create_product(self, farmer, name):
        return Product.objects.create(
            seller=farmer,
            name=name,
            category="millets",
            price="100.00",
            quantity="10.00",
            unit="kg",
        )

    def create_order_item(self, order, product, farmer):
        return OrderItem.objects.create(
            order=order,
            product=product,
            seller=farmer,
            quantity="1.00",
            unit_price="100.00",
            status="completed",
        )

    def review_payload(self, order=None, farmer=None, **ratings):
        return {
            "order": (order or self.order).pk,
            "farmer": (farmer or self.farmer).pk,
            "overall_rating": ratings.get("overall_rating", 5),
            "quality_rating": ratings.get("quality_rating", 4),
            "freshness_rating": ratings.get("freshness_rating", 5),
            "packaging_rating": ratings.get("packaging_rating", 4),
            "communication_rating": ratings.get("communication_rating", 5),
            "comment": ratings.get("comment", "Fresh produce and kind service."),
        }

    def submit_review(self, customer=None, order=None, farmer=None, **ratings):
        self.client.force_authenticate((customer or self.customer).user)
        return self.client.post(
            reverse("farmer-review-create"),
            self.review_payload(order, farmer, **ratings),
            format="json",
        )

    def test_only_customer_owned_completed_order_participants_can_be_reviewed(self):
        pending_order = Order.objects.create(
            buyer=self.customer,
            status="accepted",
        )
        self.create_order_item(pending_order, self.product, self.farmer)
        response = self.submit_review(order=pending_order)
        self.assertEqual(response.status_code, 400)

        cancelled_order = Order.objects.create(
            buyer=self.customer,
            status="cancelled",
        )
        self.create_order_item(cancelled_order, self.product, self.farmer)
        response = self.submit_review(order=cancelled_order)
        self.assertEqual(response.status_code, 400)

        response = self.submit_review(
            customer=self.other_customer,
            order=self.order,
        )
        self.assertEqual(response.status_code, 400)

        unrelated_farmer = self.create_profile(
            "unrelated-farmer",
            "farmer",
            "5555555555",
        )
        response = self.submit_review(farmer=unrelated_farmer)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(FarmerReview.objects.exists())

    def test_customer_can_review_each_farmer_once_in_multi_farmer_order(self):
        response = self.submit_review()
        self.assertEqual(response.status_code, 201)
        second_response = self.submit_review(farmer=self.other_farmer)
        self.assertEqual(second_response.status_code, 201)
        duplicate_response = self.submit_review()
        self.assertEqual(duplicate_response.status_code, 400)
        self.assertEqual(FarmerReview.objects.count(), 2)
        self.assertEqual(
            FarmerReview.objects.get(farmer=self.farmer).customer,
            self.customer,
        )

    def test_completed_order_api_provides_deduplicated_review_targets(self):
        second_product = self.create_product(self.farmer, "Second Ragi")
        self.create_order_item(self.order, second_product, self.farmer)

        self.client.force_authenticate(self.customer.user)
        orders_response = self.client.get(reverse("customer-orders"))

        self.assertEqual(orders_response.status_code, 200)
        order_payload = next(
            order
            for order in orders_response.data
            if order["id"] == self.order.pk
        )
        self.assertEqual(order_payload["status"], "completed")
        self.assertEqual(len(order_payload["items"]), 3)
        self.assertEqual(
            OrderItem._meta.get_field("seller").remote_field.model,
            UserProfile,
        )
        self.assertEqual(
            FarmerReview._meta.get_field("farmer").remote_field.model,
            UserProfile,
        )
        for item in order_payload["items"]:
            self.assertIsInstance(item["seller_profile_id"], int)
            self.assertIsInstance(item["farmer_name"], str)

        review_targets = {
            item["seller_profile_id"]: item["farmer_name"]
            for item in order_payload["items"]
        }
        self.assertEqual(
            {item["seller_profile_id"] for item in order_payload["items"]},
            {self.farmer.pk, self.other_farmer.pk},
        )
        self.assertEqual(len(review_targets), 2)
        self.assertEqual(review_targets[self.farmer.pk], self.farmer.user.first_name)
        for farmer_id in review_targets:
            response = self.client.post(
                reverse("farmer-review-create"),
                {
                    "order": order_payload["id"],
                    "farmer": farmer_id,
                    "overall_rating": 5,
                },
                format="json",
            )
            self.assertEqual(response.status_code, 201)

        self.assertEqual(FarmerReview.objects.count(), len(review_targets))

    def test_only_overall_rating_is_required(self):
        self.client.force_authenticate(self.customer.user)
        response = self.client.post(
            reverse("farmer-review-create"),
            {
                "order": self.order.pk,
                "farmer": self.farmer.pk,
                "overall_rating": 5,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        review = FarmerReview.objects.get()
        self.assertEqual(review.overall_rating, 5)
        self.assertIsNone(review.quality_rating)
        self.assertIsNone(review.freshness_rating)
        self.assertIsNone(review.packaging_rating)
        self.assertIsNone(review.communication_rating)

    def test_completed_order_review_accepts_seller_with_stale_item_status(self):
        item = self.order.items.get(seller=self.farmer)
        item.status = "accepted"
        item.save(update_fields=["status"])

        response = self.submit_review()

        self.assertEqual(response.status_code, 201)

    def test_customer_cannot_edit_or_delete_a_submitted_review(self):
        response = self.submit_review()
        self.assertEqual(response.status_code, 201)

        patch_response = self.client.patch(
            reverse("farmer-review-create"),
            {"overall_rating": 1},
            format="json",
        )
        delete_response = self.client.delete(reverse("farmer-review-create"))
        self.assertEqual(patch_response.status_code, 405)
        self.assertEqual(delete_response.status_code, 405)
        self.assertEqual(
            FarmerReview.objects.get().overall_rating,
            5,
        )

    def test_public_averages_and_reviews_exclude_hidden_reviews(self):
        self.client.force_authenticate(self.customer.user)
        response = self.client.post(
            reverse("farmer-review-create"),
            self.review_payload(),
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        review = FarmerReview.objects.get()
        second_order = Order.objects.create(
            buyer=self.customer,
            status="completed",
        )
        self.create_order_item(second_order, self.product, self.farmer)
        self.client.post(
            reverse("farmer-review-create"),
            self.review_payload(
                second_order,
                self.farmer,
                overall_rating=1,
                comment="Needs moderation",
            ),
            format="json",
        )
        hidden_review = FarmerReview.objects.get(overall_rating=1)

        self.client.force_authenticate(self.admin)
        response = self.client.post(
            reverse(
                "admin-review-moderate",
                kwargs={"pk": hidden_review.pk},
            ),
            {"is_visible": False, "reason": "Reported abusive content."},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ReviewModerationAudit.objects.count(), 1)

        self.client.force_authenticate(None)
        response = self.client.get(
            reverse(
                "public-farmer-reviews",
                kwargs={"farmer_id": self.farmer.pk},
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total_reviews"], 1)
        self.assertEqual(response.data["averages"]["overall"], 5)
        self.assertEqual(response.data["rating_distribution"]["5"], 1)
        self.assertEqual(len(response.data["reviews"]), 1)
        public_review = response.data["reviews"][0]
        self.assertEqual(public_review["reviewer_label"], "Verified customer")
        self.assertTrue(public_review["verified_purchase"])
        self.assertNotIn("customer", public_review)
        self.assertNotIn("order", public_review)

        self.farmer.is_public_profile = False
        self.farmer.save(update_fields=["is_public_profile"])
        hidden_profile_response = self.client.get(
            reverse(
                "public-farmer-reviews",
                kwargs={"farmer_id": self.farmer.pk},
            )
        )
        self.assertEqual(hidden_profile_response.status_code, 404)
        review.refresh_from_db()
        self.assertTrue(review.is_visible)

    def test_farmer_summary_contains_visible_aggregates_only(self):
        self.submit_review()
        self.client.force_authenticate(self.farmer.user)
        response = self.client.get(reverse("farmer-review-dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total_reviews"], 1)
        self.assertEqual(response.data["averages"]["quality"], 4)
        self.assertEqual(response.data["rating_distribution"]["5"], 1)

        self.client.force_authenticate(self.customer.user)
        forbidden = self.client.get(reverse("farmer-review-dashboard"))
        self.assertEqual(forbidden.status_code, 403)

    def test_reviews_can_be_reported_and_only_admin_can_moderate(self):
        response = self.submit_review()
        review_id = response.data["id"]
        report_url = reverse("farmer-review-report", kwargs={"pk": review_id})

        self.client.force_authenticate(self.other_customer.user)
        report_response = self.client.post(
            report_url,
            {"review": review_id, "reason": "This review appears abusive."},
            format="json",
        )
        self.assertEqual(report_response.status_code, 201)
        self.assertEqual(ReviewReport.objects.count(), 1)
        duplicate = self.client.post(
            report_url,
            {"review": review_id, "reason": "Repeated report."},
            format="json",
        )
        self.assertEqual(duplicate.status_code, 400)

        self.client.force_authenticate(self.farmer.user)
        forbidden = self.client.post(
            reverse("admin-review-moderate", kwargs={"pk": review_id}),
            {"is_visible": False, "reason": "Hide it."},
            format="json",
        )
        self.assertEqual(forbidden.status_code, 403)

        self.client.force_authenticate(self.admin)
        reports = self.client.get(reverse("admin-review-reports"))
        self.assertEqual(reports.status_code, 200)
        self.assertEqual(len(reports.data), 1)
        response = self.client.post(
            reverse("admin-review-moderate", kwargs={"pk": review_id}),
            {"is_visible": False, "reason": "Admin reviewed report."},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            ReviewReport.objects.get().status,
            ReviewReport.Status.RESOLVED,
        )
        history = self.client.get(reverse("admin-review-moderation-history"))
        self.assertEqual(history.status_code, 200)
        self.assertEqual(len(history.data), 1)
