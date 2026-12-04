import base64
import hashlib
import json
import os
import time

from jose import jwe

TEST_JWT_KEY = "test-jwe-encryption-key"


def auth_headers(user):
    payload = {
        "is_active": True,
        "email": user.email,
        "uuid": str(user.uuid),
        "user_type": user.user_type,
        "exp": int(time.time()) + 3600,
    }
    encrypted_token = jwe.encrypt(
        json.dumps(payload).encode("utf-8"),
        hashlib.sha256(os.environ["JWT_KEY"].encode()).digest(),
        encryption="A256GCM",
    )
    token = base64.urlsafe_b64encode(encrypted_token).decode("utf-8")
    return {"Authorization": f"JWT {token}"}
