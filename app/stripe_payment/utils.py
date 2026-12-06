import stripe, os

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

def retrieve_payment_info(session_id):
    """Retrieve all payment information associated with the given checkout session ID."""
    try:
        # Retrieve the checkout session
        session = stripe.checkout.Session.retrieve(session_id)

        # Extract basic session details
        payment_status = session.payment_status
        amount_total = session.amount_total // 100  # Amount in cents, so divide by 100

        # Extract the customer ID from the session
        customer_id = session.customer

        # Retrieve the customer details
        customer = stripe.Customer.retrieve(customer_id) if customer_id else None

        # Package all the info into a dictionary to return
        payment_info = {
            "session_id": session_id,
            "payment_status": payment_status,
            "amount_total": amount_total,
            "customer_id": customer.metadata["user_id"] if customer else None,
            "package": customer.metadata["package"] if customer else None
        }

        return payment_info

    except stripe.error.StripeError as e:
        # Handle any Stripe API errors
        return {"error": str(e)}
