
# SalesBudget

Sistema web y móvil para la elaboración de presupuestos de ventas mediante el método de mínimos cuadrados.

## Información académica

- Institución: ESPOCH
- Proyecto multidisciplinario: Computación y Contabilidad y Auditoría
- Equipo: Grupo 1
- Metodología: Scrum

## Integrantes

- Brayan Guncay Guerrero - Scrum Master y desarrollador.
- Axel Morales Landázuri - Desarrollador.
- Mayory Taijint Patiño - Desarrolladora.

## Tecnologías

- Python 3.12
- Django 5.2
- Django REST Framework
- PostgreSQL 17
- Bootstrap (planificado)
- Android con Kotlin y Retrofit (planificado)
- Git y GitHub

## Estructura del proyecto

- config/: Configuración general de Django.
- empresas/: Gestión de empresas y líneas de productos.
- presupuestos/: Gestión de escenarios y ventas históricas.
- motor/: Motor de cálculo de mínimos cuadrados.

## Instalación en Windows

### 1. Clonar el repositorio

```powershell
git clone https://github.com/Encebollado2/SalesBudget.git
cd SalesBudget
git switch develop
```

### 2. Crear y activar el entorno virtual

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Instalar dependencias

```powershell
python -m pip install -r requirements.txt
```

### 4. Configurar PostgreSQL

Desde PostgreSQL, utilizando el usuario administrador:

```sql
CREATE ROLE salesbudget_user WITH LOGIN;
\password salesbudget_user
CREATE DATABASE salesbudget OWNER salesbudget_user;
```

### 5. Configurar variables de entorno

```powershell
Copy-Item .env.example .env
```

Generar una clave secreta:

```powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Editar el archivo .env con la clave generada y la contraseña local de PostgreSQL.

### 6. Ejecutar migraciones

```powershell
python manage.py migrate
```

### 7. Crear superusuario

```powershell
python manage.py createsuperuser
```

### 8. Iniciar el servidor

```powershell
python manage.py runserver
```

- Aplicación: http://127.0.0.1:8000/
- Administración: http://127.0.0.1:8000/admin/

## Flujo de trabajo Git

- main: Código estable.
- develop: Integración del desarrollo.
- feature/*: Desarrollo de funcionalidades.

Los cambios de cada funcionalidad deberán integrarse mediante Pull Requests hacia develop.

## Seguridad

No subir archivos .env, contraseñas, claves secretas ni entornos virtuales al repositorio.

## Estado del proyecto

En desarrollo.
