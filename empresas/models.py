from django.conf import settings
from django.db import models
from django.db.models.functions import Lower, Trim


class Empresa(models.Model):
    class Moneda(models.TextChoices):
        USD = "USD", "USD — Dólar estadounidense"

    nombre = models.CharField("nombre", max_length=150)
    unidad_medida = models.CharField("unidad de medida", max_length=50)
    moneda = models.CharField(
        "moneda", max_length=3, choices=Moneda.choices, default=Moneda.USD
    )

    class Meta:
        ordering = ["nombre", "pk"]
        verbose_name = "empresa"
        verbose_name_plural = "empresas"
        constraints = [
            models.UniqueConstraint(
                Lower(Trim("nombre")),
                name="empresa_nombre_unico_normalizado",
                violation_error_message="Ya existe una empresa con ese nombre.",
            ),
            models.CheckConstraint(
                condition=models.Q(moneda="USD"),
                name="empresa_moneda_usd",
            ),
        ]

    def clean(self):
        super().clean()
        self.nombre = self.nombre.strip()
        self.unidad_medida = self.unidad_medida.strip()

    def save(self, *args, **kwargs):
        self.nombre = self.nombre.strip()
        self.unidad_medida = self.unidad_medida.strip()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre


class UsuarioEmpresa(models.Model):
    """Empresas que puede consultar cada usuario (relación N:M)."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="empresas_asignadas",
        verbose_name="usuario",
    )
    empresa = models.ForeignKey(
        Empresa,
        on_delete=models.CASCADE,
        related_name="usuarios_asignados",
        verbose_name="empresa",
    )

    class Meta:
        ordering = ["usuario__username", "empresa__nombre"]
        verbose_name = "empresa asignada"
        verbose_name_plural = "empresas asignadas"
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "empresa"],
                name="usuario_empresa_unico",
                violation_error_message="El usuario ya tiene asignada esa empresa.",
            ),
        ]

    def __str__(self):
        return f"{self.usuario} → {self.empresa}"
