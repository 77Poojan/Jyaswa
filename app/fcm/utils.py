import base64
import hashlib
import os

from jose import jwe


def decrypt_fcm_token(encrypted_token: str) -> str:
    fcm_secret = os.environ.get("FCM_KEY")
    if not fcm_secret:
        raise RuntimeError("FCM_KEY is not configured.")

    secret_key = hashlib.sha256(fcm_secret.encode("utf-8")).digest()
    decoded_token = base64.urlsafe_b64decode(encrypted_token.encode("ascii"))
    decrypted_payload = jwe.decrypt(decoded_token, secret_key)
    return decrypted_payload.decode("utf-8")
