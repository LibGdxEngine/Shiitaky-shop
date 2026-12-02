from rest_framework_simplejwt.exceptions import AuthenticationFailed, InvalidToken

from apps.accounts.authentication import VersionedJWTAuthentication


class OptionalJWTAuthentication(VersionedJWTAuthentication):
    """
    JWT when it is valid, anonymous otherwise: an expired or revoked token must never block a
    guest-style order or review. Session auth is left out on purpose, so there is no CSRF check.
    """

    def authenticate(self, request):
        try:
            return super().authenticate(request)
        except (InvalidToken, AuthenticationFailed):
            return None


try:
    from drf_spectacular.extensions import OpenApiAuthenticationExtension

    class OptionalJWTScheme(OpenApiAuthenticationExtension):
        target_class = 'product.store.authentication.OptionalJWTAuthentication'
        # A distinct name: spectacular refuses two classes under one component.
        name = 'optionalJwtAuth'

        def get_security_definition(self, auto_schema):
            return {'type': 'http', 'scheme': 'bearer', 'bearerFormat': 'JWT'}
except ImportError:  # pragma: no cover
    pass
