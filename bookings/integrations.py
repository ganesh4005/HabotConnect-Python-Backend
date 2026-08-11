import logging
import os
import requests

logger = logging.getLogger(__name__)


def verify_payment_event(payload):
    """
    Demonstration of a third-party mock integration.
    The real gateway URL is supplied through PAYMENT_GATEWAY_URL.
    """
    url = os.getenv("PAYMENT_GATEWAY_URL")
    timeout = int(os.getenv("PAYMENT_GATEWAY_TIMEOUT", "5"))

    if not url:
        logger.info("Mock payment verification skipped: no gateway URL configured.")
        return True

    try:
        response = requests.post(url, json=payload, timeout=timeout)
        response.raise_for_status()
        return True
    except requests.RequestException:
        logger.exception("Payment gateway verification failed.")
        return False
