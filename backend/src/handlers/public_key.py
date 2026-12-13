"""PublicKeyFn: GET /public-key. Publishes the KMS public key as PEM so anyone
can check our signatures offline with openssl. Cached per container."""
import base64
import textwrap

from common.http import api, ok
from common.signing import ALG, KMS_KEY_ID, kms

_cached = None


def get_public_key(event):
    global _cached
    if _cached is None:
        r = kms().get_public_key(KeyId=KMS_KEY_ID)
        b64 = base64.b64encode(r["PublicKey"]).decode("ascii")
        pem = "-----BEGIN PUBLIC KEY-----\n" + "\n".join(textwrap.wrap(b64, 64)) + "\n-----END PUBLIC KEY-----\n"
        _cached = {"keyAlias": KMS_KEY_ID, "keySpec": r.get("KeySpec", "ECC_NIST_P256"),
                   "algorithm": ALG, "pem": pem}
    return ok(_cached)


handler = api({"GET /public-key": get_public_key})
