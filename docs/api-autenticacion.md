# API REST de autenticación - SalesBudget

## Información general

- Sprint: 2
- Responsable: Brayan Guncay
- Tecnología: Django REST Framework
- Autenticación: Token Authentication
- Duración del token: 24 horas
- Estado: Implementado y verificado

## URL base de desarrollo

http://127.0.0.1:8000/api/

## 1. Iniciar sesión

Método: POST
Endpoint: /api/auth/login/
Content-Type: application/json

### Cuerpo de la solicitud

```json
{
    "username": "usuario",
    "password": "contraseña"
}
```

### Respuesta exitosa

HTTP 200 OK

```json
{
    "exito": true,
    "codigo": "LOGIN_EXITOSO",
    "mensaje": "Sesión iniciada correctamente.",
    "token": "TOKEN_DE_EJEMPLO",
    "expira": "FECHA_DE_EXPIRACION",
    "usuario": {
        "id": 1,
        "username": "usuario",
        "roles": ["analista"]
    }
}
```

## 2. Consultar perfil

Método: GET
Endpoint: /api/auth/me/

Encabezado requerido:

Authorization: Token TOKEN_DE_EJEMPLO

### Respuesta exitosa

HTTP 200 OK

```json
{
    "exito": true,
    "usuario": {
        "id": 1,
        "username": "usuario",
        "roles": ["analista"]
    }
}
```

## 3. Cerrar sesión

Método: POST
Endpoint: /api/auth/logout/

Encabezado requerido:

Authorization: Token TOKEN_DE_EJEMPLO

### Respuesta exitosa

HTTP 200 OK

```json
{
    "exito": true,
    "codigo": "LOGOUT_EXITOSO",
    "mensaje": "Sesión cerrada correctamente."
}
```

## 4. Códigos HTTP

| Código | Descripción |
|--------|-------------|
| 200 | Operación exitosa |
| 400 | Datos de entrada inválidos |
| 401 | Credenciales o token inválido, ausente o expirado |
| 429 | Límite de solicitudes de inicio de sesión superado |

## 5. Seguridad

- Contraseñas administradas mediante Django.
- Token individual por usuario.
- Reutilización del token mientras siga vigente.
- Expiración a las 24 horas desde su creación.
- Renovación del token expirado al iniciar sesión.
- Invalidación del token al cerrar sesión en todos los clientes.
- Protección de endpoints privados.
- Límite de 10 solicitudes de login por minuto.
- Uso obligatorio de HTTPS en producción.

## 6. Pruebas realizadas

- Pruebas manuales de login, perfil y logout.
- 10 pruebas automatizadas de autenticación aprobadas.
- 89 pruebas automatizadas totales aprobadas.
- Sin fallos de regresión detectados en la suite ejecutada.

## 7. Integraciones pendientes

- Asignación definitiva de roles.
- Autorización por empresa.
- Integración con frontend web y Android.
- Integración de las APIs de empresas, escenarios y cálculos.