from datetime import timedelta

from django.utils import timezone
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed


TOKEN_DURACION = timedelta(hours=24)


def token_expirado(token):
    return timezone.now() >= token.created + TOKEN_DURACION


class TokenConExpiracionAuthentication(TokenAuthentication):

    def authenticate_credentials(self, key):
        usuario, token = super().authenticate_credentials(key)

        if token_expirado(token):
            raise AuthenticationFailed(
                "El token ha expirado. Inicie sesión nuevamente."
            )

        return usuario, token