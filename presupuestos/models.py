from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower, Trim

from empresas.models import Empresa


class Escenario(models.Model):
    """Un presupuesto de ventas de una empresa (HU-03)."""

    # Los valores coinciden con los que acepta el motor de mínimos cuadrados.
    class TipoPeriodo(models.TextChoices):
        MENSUAL = "mensual", "Mensual"
        TRIMESTRAL = "trimestral", "Trimestral"
        ANUAL = "anual", "Anual"

    HORIZONTE_MINIMO = 1
    HORIZONTE_MAXIMO = 12  # Provisional hasta que el PO confirme (pregunta 4).
    HORIZONTE_INICIAL = 3

    empresa = models.ForeignKey(
        Empresa,
        on_delete=models.CASCADE,
        related_name="escenarios",
        verbose_name="empresa",
    )
    nombre = models.CharField("nombre del escenario", max_length=150)
    tipo_periodo = models.CharField(
        "tipo de período",
        max_length=10,
        choices=TipoPeriodo.choices,
        default=TipoPeriodo.MENSUAL,
    )
    horizonte = models.PositiveSmallIntegerField(
        "períodos a proyectar",
        default=HORIZONTE_INICIAL,
        validators=[
            MinValueValidator(HORIZONTE_MINIMO),
            MaxValueValidator(HORIZONTE_MAXIMO),
        ],
    )
    creado = models.DateTimeField("creado", auto_now_add=True)
    actualizado = models.DateTimeField("actualizado", auto_now=True)

    class Meta:
        ordering = ["empresa__nombre", "nombre", "pk"]
        verbose_name = "escenario"
        verbose_name_plural = "escenarios"
        constraints = [
            models.UniqueConstraint(
                "empresa",
                Lower(Trim("nombre")),
                name="escenario_nombre_unico_por_empresa",
                violation_error_message="Ya existe un escenario con ese nombre en esta empresa.",
            ),
            models.CheckConstraint(
                condition=models.Q(horizonte__gte=1, horizonte__lte=12),
                name="escenario_horizonte_1_a_12",
            ),
            models.CheckConstraint(
                condition=models.Q(tipo_periodo__in=["mensual", "trimestral", "anual"]),
                name="escenario_tipo_periodo_valido",
            ),
        ]

    def clean(self):
        super().clean()
        self.nombre = self.nombre.strip()

    def save(self, *args, **kwargs):
        self.nombre = self.nombre.strip()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.empresa} — {self.nombre}"

    def _nombre_para_copia(self):
        existentes = {
            nombre.strip().lower()
            for nombre in Escenario.objects.filter(empresa=self.empresa).values_list(
                "nombre", flat=True
            )
        }
        numero = 1
        while True:
            sufijo = " (copia)" if numero == 1 else f" (copia {numero})"
            base = self.nombre[: 150 - len(sufijo)]
            candidato = f"{base}{sufijo}"
            if candidato.lower() not in existentes:
                return candidato
            numero += 1

    def duplicar(self):
        """Crea una copia independiente del escenario (PA-03.3).

        Por ahora copia la configuración. Cuando existan las ventas históricas
        (HU-04) y las líneas de producto (HU-06) se copiarán aquí también,
        según lo que responda el PO a la pregunta 10.
        """
        return Escenario.objects.create(
            empresa=self.empresa,
            nombre=self._nombre_para_copia(),
            tipo_periodo=self.tipo_periodo,
            horizonte=self.horizonte,
        )
