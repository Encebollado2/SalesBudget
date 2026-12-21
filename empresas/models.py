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
