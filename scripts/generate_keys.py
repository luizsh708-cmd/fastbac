"""Gera segredos criptográficos para configuração local."""

import base64
import secrets


def main() -> None:
    encryption_key = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")
    print(f"JWT_SECRET_KEY={secrets.token_urlsafe(48)}")
    print(f"FIELD_ENCRYPTION_KEY={encryption_key}")
    print(f"HMAC_PEPPER={secrets.token_urlsafe(48)}")


if __name__ == "__main__":
    main()
