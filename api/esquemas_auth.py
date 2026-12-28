from drf_spectacular.extensions import OpenApiAuthenticationExtension


class SalesBudgetTokenScheme(OpenApiAuthenticationExtension):
    target_class = "api.authentication.TokenConExpiracionAuthentication"
    name = "salesBudgetToken"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "header",
            "name": "Authorization",
            "description": "Ingrese Token seguido de un espacio y su token."
        }