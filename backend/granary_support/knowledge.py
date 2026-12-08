UNKNOWN_RESPONSE = (
    "I'm not fully sure about that. Please choose one of the help topics "
    "or contact the website administrator."
)

ADMIN_NAVIGATION_RESPONSE = (
    "Use the site's main navigation for general website pages. "
    "I can't provide administrative information."
)


def _topic(label, intro, steps, note=None):
    answer = {"intro": intro, "steps": steps}
    if note:
        answer["note"] = note
    return {"label": label, "answer": answer}


SUPPORT_KNOWLEDGE = {
    "customer": {
        "registration-login": _topic(
            "Registration and login",
            "You can create a customer account from the registration page, or sign in with an existing account.",
            [
                "Open Register and choose Customer / Buyer. Enter your name, username, email, password, mobile number, and the requested location details.",
                "Select Create your account. After registration, open Login.",
                "On Login, choose Login as Customer, then enter your username and password. The selected role must match your account.",
            ],
            "The login form asks for your username, not your email address. To reset a password, choose Forgot password? on Login, enter your registered mobile number, verify the 6-digit OTP, then set a new password.",
        ),
        "browse-search": _topic(
            "Browsing and searching products",
            "The Marketplace lets you browse products and narrow the list with its available filters.",
            [
                "Open Marketplace and use the Search field to look for a product.",
                "Choose a category, enter a district, or select a price sort order to filter the results.",
                "Open a product card to see its details. Use Add to Cart when the product is available.",
            ],
            "Only products marked available and with stock can be added from the marketplace.",
        ),
        "cart-checkout": _topic(
            "Cart and checkout",
            "Your cart lets you review selected products before placing an order.",
            [
                "Open Cart from the site header. Use the quantity controls to adjust an item or choose Remove.",
                "Select Proceed to Checkout. You need to sign in as a customer before checkout.",
                "On Checkout, enter the delivery details and choose a payment method before confirming the order.",
            ],
            "Some delivery fields may be filled from your saved profile; check them before placing the order.",
        ),
        "payments": _topic(
            "COD and UPI/Razorpay payments",
            "Checkout offers Cash on Delivery (COD) and UPI / Online Payment through Razorpay.",
            [
                "Choose Cash on Delivery (COD) to pay in cash when the produce is delivered.",
                "Choose UPI / Online Payment to open Razorpay checkout and complete the online payment there.",
                "If an online payment is pending or failed, check My Orders. Retry Payment is shown only for eligible orders.",
            ],
            "Payment verification can remain pending. Check the order's payment status before retrying; the assistant cannot make or verify payments.",
        ),
        "orders": _topic(
            "Order tracking and cancellation",
            "Customer Dashboard → My Orders shows order and item progress, delivery details, and payment status.",
            [
                "Sign in as a customer and open Customer Dashboard from the account menu.",
                "Find the order in My Orders and review its status and payment information.",
                "Cancel Order is offered for pending orders. Select it only if you want to cancel that order.",
            ],
            "Cancellation is not available after an order has been processed, or while payment is confirmed or in progress. If cancellation is rejected, check the displayed status and contact the website administrator for help.",
        ),
        "reviews": _topic(
            "Customer reviews",
            "You can review a farmer who supplied items in one of your completed orders.",
            [
                "Open Customer Dashboard → My Orders and find a completed order.",
                "In its farmer review section, choose Write Review.",
                "Select a required 1–5 star overall rating. The quality, freshness, packaging, and communication ratings and the comment are optional.",
                "Choose Submit review. The same farmer can be reviewed once for that order.",
            ],
        ),
        "farmer-directory": _topic(
            "Finding public farmer profiles",
            "The Farmer Profile Hub lets you find farmer profiles that are public on the website.",
            [
                "Open Farmers from the site navigation.",
                "Search by a farmer's name, farm name, village, or district.",
                "Use the district, farming type, or crop filters to narrow the results, then open a profile.",
                "A public profile can show farmer details, available products, and customer reviews.",
            ],
            "Only profiles made public by the farmer appear in the hub. The assistant does not access private profile information.",
        ),
    },
    "farmer": {
        "farmer-profile": _topic(
            "Farmer registration and profile",
            "Farmer accounts are created on the registration page and managed from Farmer Dashboard.",
            [
                "Open Register and choose Farmer / Seller. Fill in the account and location fields, plus the required farm name, farming type, crops grown, and farm size.",
                "Create the account, then use Login and choose Login as Farmer.",
                "In Farmer Dashboard, open Profile or My Farm Profile to review and manage the profile information available there.",
            ],
            "The registration form requires a farm size greater than zero acres. Keep your login role set to Farmer when signing in. To reset a password, choose Forgot password? on Login, enter your registered mobile number, verify the 6-digit OTP, then set a new password.",
        ),
        "verification": _topic(
            "Farmer verification and document submission",
            "The Verification Status section shows your review status and lets you submit verification documents.",
            [
                "Sign in as a farmer and open Farmer Dashboard → Verification Status.",
                "Choose a PDF, JPG, PNG, or WEBP file that is not empty and is 10 MB or smaller.",
                "Submit the document. The section lists submitted files and displays the status updates recorded by the administrator.",
            ],
            "Possible displayed statuses include Pending, Approved, Rejected, More Information Required, and Suspended. Public farm-profile visibility is a separate setting.",
        ),
        "products": _topic(
            "Adding and managing products",
            "My Products in Farmer Dashboard is where you manage your marketplace listings.",
            [
                "Choose My Products and complete Add New Product with a name, category, price, quantity, and selling unit.",
                "You can also add a description or image, and set whether the product is available for customers.",
                "Use Edit Product and Save Changes to update a listing. Availability can be changed separately; Delete Product removes a listing after confirmation.",
            ],
            "The supported categories are Pulses, Millets, and Cereals. Units include kg, quintal, tonne, and piece.",
        ),
        "farmer-orders": _topic(
            "Receiving and managing orders",
            "My Orders in Farmer Dashboard lists incoming orders and the status of the items supplied by you.",
            [
                "Open Farmer Dashboard → My Orders and review the order and item details.",
                "For a pending item, choose Accept or Reject.",
                "After accepting an item, use the completion action when it is complete. The dashboard refreshes the order information after an update.",
            ],
            "An item can be accepted or rejected only while pending, and only an accepted item can be marked completed. The server blocks rejection while payment is confirmed or in progress.",
        ),
        "price-comparison": _topic(
            "APMC and supermarket price comparison",
            "Price Comparison compares a selected marketplace product with available farmer, APMC / Mandi, and supermarket price records.",
            [
                "Open Price Comparison from the site navigation and select or search for a marketplace product.",
                "For APMC / Mandi data, choose a state, district, commodity, and market where available.",
                "Review the farmer listing and supermarket retail records in the comparison panels.",
            ],
            "APMC records can be historical, and supermarket records show source and freshness information. A comparison may be unavailable when no supported commodity or matched retail listing exists.",
        ),
        "price-advisor": _topic(
            "Smart Fair Price Advisor",
            "The Smart Fair Price Advisor estimates a suggested price from your entered costs and may include an APMC benchmark.",
            [
                "Open Farmer Dashboard → Fair Price Advisor and choose Load My Products.",
                "Select a product and enter production, harvesting, packaging, transport, and desired profit amounts in rupees per kg.",
                "Choose Calculate Fair Price to see the suggested range and any available market benchmark.",
            ],
            "Some products have no matching APMC commodity. Market records may be historical, and the suggested range does not guarantee a sale at that price.",
        ),
    },
}

PAGE_CONTEXT_LABELS = {
    "website": "Website",
    "marketplace": "Marketplace",
    "product-details": "Product details",
    "farmer-directory": "Farmer Profile Hub",
    "public-farmer-profile": "Public Farmer Profile",
    "login": "Login",
    "registration": "Registration",
    "forgot-password": "Password reset",
    "customer-dashboard": "Customer Dashboard",
    "farmer-dashboard": "Farmer Dashboard",
    "admin-dashboard": "Admin Dashboard",
    "cart": "Cart",
    "checkout": "Checkout",
    "price-comparison": "Price Comparison",
    "harvest-planner": "Harvest Demand Planner",
}
