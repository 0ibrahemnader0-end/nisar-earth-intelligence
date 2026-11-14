import logging
import os
from typing import Literal
from fastapi import HTTPException, status
import asf_search as asf
import earthaccess

from ..core.config import get_settings
from ..core.logging import mask_sensitive_data

logger = logging.getLogger("app.data.auth")


class EarthdataAuth:
    """Manages NASA Earthdata and ASF DAAC authentication."""

    def __init__(self) -> None:
        self._authenticated: bool = False
        self._auth_error: str | None = None
        self._session: asf.ASFSession | None = None

    @property
    def status(self) -> Literal["ok", "missing", "failed"]:
        """Return authentication status."""
        if self._authenticated:
            return "ok"
        settings = get_settings()
        has_credentials = bool(
            settings.EARTHDATA_TOKEN
            or (settings.EARTHDATA_USERNAME and settings.EARTHDATA_PASSWORD)
        )
        if not has_credentials:
            return "missing"
        if self._auth_error is not None:
            return "failed"
        return "missing"

    def authenticate(self) -> bool:
        """Attempt authentication using environment or configured credentials."""
        settings = get_settings()

        # Check if credentials exist
        has_token = bool(settings.EARTHDATA_TOKEN and settings.EARTHDATA_TOKEN.strip())
        has_user_pass = bool(
            settings.EARTHDATA_USERNAME
            and settings.EARTHDATA_USERNAME.strip()
            and settings.EARTHDATA_PASSWORD
            and settings.EARTHDATA_PASSWORD.strip()
        )

        if not has_token and not has_user_pass:
            self._authenticated = False
            self._auth_error = "Earthdata credentials are not configured"
            logger.warning("Earthdata credentials not provided in environment or .env")
            return False

        try:
            # 1. Try token-based auth first if token is available
            if has_token:
                os.environ["EARTHDATA_TOKEN"] = settings.EARTHDATA_TOKEN.strip()
                try:
                    auth = earthaccess.login(strategy="environment")
                    if auth and auth.authenticated:
                        self._authenticated = True
                        self._auth_error = None
                        logger.info("Successfully authenticated with Earthdata via token")
                        return True
                except Exception as token_err:
                    logger.warning(
                        f"Token authentication attempt failed: {mask_sensitive_data(str(token_err))}"
                    )

            # 2. Try username/password if token failed or was not provided
            if has_user_pass:
                os.environ["EARTHDATA_USERNAME"] = settings.EARTHDATA_USERNAME.strip()
                os.environ["EARTHDATA_PASSWORD"] = settings.EARTHDATA_PASSWORD.strip()
                auth = earthaccess.login(strategy="environment")
                if auth and auth.authenticated:
                    self._authenticated = True
                    self._auth_error = None
                    logger.info("Successfully authenticated with Earthdata via username/password")
                    return True
                else:
                    self._authenticated = False
                    self._auth_error = "Earthdata authentication rejected credentials"
                    return False

            self._authenticated = False
            self._auth_error = "Authentication failed"
            return False

        except Exception as exc:
            self._authenticated = False
            sanitized_err = mask_sensitive_data(str(exc))
            self._auth_error = sanitized_err
            logger.error(f"Earthdata authentication error: {sanitized_err}")
            return False

    def ensure_authenticated(self) -> None:
        """Verify authentication or raise an HTTP exception."""
        if not self._authenticated:
            # Attempt lazy authentication if not attempted yet
            self.authenticate()

        if not self._authenticated:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "error": "Earthdata authentication required",
                    "code": "AUTH_FAILED",
                    "detail_en": f"Earthdata authentication is not available: {self._auth_error or 'Credentials missing'}",
                    "detail_ar": f"المصادقة مع Earthdata غير متاحة: {self._auth_error or 'بيانات الاعتماد مفقودة'}",
                },
            )

    def get_session(self) -> asf.ASFSession:
        """Return an authenticated or pre-configured asf_search session."""
        if self._session is not None:
            return self._session

        settings = get_settings()
        session = asf.ASFSession()

        try:
            if settings.EARTHDATA_TOKEN and hasattr(session, "auth_with_token"):
                session.auth_with_token(settings.EARTHDATA_TOKEN.strip())
            elif settings.EARTHDATA_USERNAME and settings.EARTHDATA_PASSWORD:
                session.auth_with_creds(
                    settings.EARTHDATA_USERNAME.strip(),
                    settings.EARTHDATA_PASSWORD.strip(),
                )
        except Exception as exc:
            logger.warning(
                f"Failed setting ASF session credentials: {mask_sensitive_data(str(exc))}"
            )

        self._session = session
        return self._session


# Singleton instance
earthdata_auth = EarthdataAuth()
