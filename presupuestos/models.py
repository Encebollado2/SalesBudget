from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models import F
from django.db.models.functions import Lower, Trim
from django.utils import timezone

from empresas.models import Empresa


class Escenario(models.Model):
    """Un presupuesto de ventas de una empresa (HU-03)."""

    # Los valores coinciden con los que acepta el motor de mínimos cuadrados.
    class TipoPeriodo(models.TextChoices):
        SEMANAL = "semanal", "Semanal"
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
    # Aumenta cada vez que cambian los datos de entrada (históricos, líneas,
    # porcentajes, precios, horizonte o tipo de período). Un cálculo guardado
    # con una revisión distinta se considera desactualizado.
    revision_entradas = models.PositiveIntegerField(
        "revisión de las entradas", default=1, editable=False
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
                condition=models.Q(tipo_periodo__in=["semanal", "mensual", "trimestral", "anual"]),
                name="escenario_tipo_periodo_valido",
            ),
        ]

    def clean(self):
        super().clean()
        self.nombre = self.nombre.strip()

    def save(self, *args, **kwargs):
        self.nombre = self.nombre.strip()
        if self.pk:
            anterior = (
                Escenario.objects.filter(pk=self.pk)
                .values("tipo_periodo", "horizonte", "revision_entradas")
                .first()
            )
            if anterior and (
                anterior["tipo_periodo"] != self.tipo_periodo
                or anterior["horizonte"] != self.horizonte
            ):
                self.revision_entradas = anterior["revision_entradas"] + 1
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.empresa} — {self.nombre}"

    def marcar_entradas_modificadas(self):
        """Incrementa revision_entradas sin tocar los demás campos."""
        Escenario.objects.filter(pk=self.pk).update(
            revision_entradas=F("revision_entradas") + 1,
            actualizado=timezone.now(),
        )
        self.refresh_from_db(fields=["revision_entradas", "actualizado"])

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
        """Crea una copia independiente: configuración, ventas históricas y
        líneas de producto. La copia no comparte filas con el original."""
        with transaction.atomic():
            copia = Escenario.objects.create(
                empresa=self.empresa,
                nombre=self._nombre_para_copia(),
                tipo_periodo=self.tipo_periodo,
                horizonte=self.horizonte,
            )
            VentaHistorica.objects.bulk_create([
                VentaHistorica(
                    escenario=copia,
                    periodo_inicio=venta.periodo_inicio,
                    unidades=venta.unidades,
                )
                for venta in self.ventas.all()
            ])
            LineaProducto.objects.bulk_create([
                LineaProducto(
                    escenario=copia,
                    nombre=linea.nombre,
                    orden=linea.orden,
                    participacion=linea.participacion,
                    unidades_vendidas=linea.unidades_vendidas,
                    precio=linea.precio,
                )
                for linea in self.lineas.all()
            ])
        return copia


def error_inicio_periodo(fecha, tipo_periodo):
    """Mismas reglas que motor/services/periodos.py para la fecha de inicio."""
    if tipo_periodo == Escenario.TipoPeriodo.SEMANAL:
        return None if fecha.weekday() == 0 else "El período semanal debe iniciar un lunes."
    if fecha.day != 1:
        return "El período debe iniciar el primer día del mes."
    if tipo_periodo == Escenario.TipoPeriodo.TRIMESTRAL and fecha.month not in (1, 4, 7, 10):
        return "El trimestre debe iniciar en enero, abril, julio u octubre."
    if tipo_periodo == Escenario.TipoPeriodo.ANUAL and fecha.month != 1:
        return "El período anual debe iniciar en enero."
    return None


class EntradaDeEscenario(models.Model):
    """Base para los datos de entrada: al guardar o borrar, el escenario
    queda con una nueva revision_entradas."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        with transaction.atomic():
            super().save(*args, **kwargs)
            self.escenario.marcar_entradas_modificadas()

    def delete(self, *args, **kwargs):
        escenario = self.escenario
        with transaction.atomic():
            resultado = super().delete(*args, **kwargs)
            escenario.marcar_entradas_modificadas()
        return resultado


class VentaHistorica(EntradaDeEscenario):
    """Unidades vendidas en un período pasado (HU-04). X no se guarda:
    es el orden cronológico de los períodos."""

    escenario = models.ForeignKey(
        Escenario,
        on_delete=models.CASCADE,
        related_name="ventas",
        verbose_name="escenario",
    )
    periodo_inicio = models.DateField("inicio del período")
    unidades = models.PositiveBigIntegerField("unidades vendidas")

    class Meta:
        ordering = ["escenario", "periodo_inicio"]
        verbose_name = "venta histórica"
        verbose_name_plural = "ventas históricas"
        constraints = [
            models.UniqueConstraint(
                fields=["escenario", "periodo_inicio"],
                name="venta_periodo_unico_por_escenario",
                violation_error_message="Ya existe una venta registrada para ese período.",
            ),
        ]

    def clean(self):
        super().clean()
        try:
            tipo = self.escenario.tipo_periodo
        except Escenario.DoesNotExist:
            return
        if self.periodo_inicio:
            error = error_inicio_periodo(self.periodo_inicio, tipo)
            if error:
                raise ValidationError({"periodo_inicio": error})

    def __str__(self):
        return f"{self.escenario} · {self.periodo_inicio:%Y-%m-%d}: {self.unidades}"


class LineaProducto(EntradaDeEscenario):
    """Línea de producto del escenario con su participación y precio (HU-06).
    La suma de participaciones debe ser 100,00 % antes de calcular."""

    escenario = models.ForeignKey(
        Escenario,
        on_delete=models.CASCADE,
        related_name="lineas",
        verbose_name="escenario",
    )
    nombre = models.CharField("nombre", max_length=100)
    orden = models.PositiveIntegerField("orden")
    participacion = models.DecimalField(
        "participación (%)",
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))],
    )
    unidades_vendidas = models.PositiveBigIntegerField(
        "unidades vendidas (opcional)", null=True, blank=True
    )
    precio = models.DecimalField(
        "precio de lista",
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    class Meta:
        ordering = ["escenario", "orden"]
        verbose_name = "línea de producto"
        verbose_name_plural = "líneas de producto"
        constraints = [
            models.UniqueConstraint(
                fields=["escenario", "orden"],
                name="linea_orden_unico_por_escenario",
                violation_error_message="Ya existe una línea con ese orden en el escenario.",
            ),
            models.UniqueConstraint(
                "escenario",
                Lower(Trim("nombre")),
                name="linea_nombre_unico_por_escenario",
                violation_error_message="Ya existe una línea con ese nombre en el escenario.",
            ),
            models.CheckConstraint(
                condition=models.Q(participacion__gte=0, participacion__lte=100),
                name="linea_participacion_0_a_100",
            ),
            models.CheckConstraint(
                condition=models.Q(precio__gt=0),
                name="linea_precio_positivo",
            ),
        ]

    def clean(self):
        super().clean()
        self.nombre = self.nombre.strip()

    def save(self, *args, **kwargs):
        self.nombre = self.nombre.strip()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.escenario} · {self.orden}. {self.nombre}"


# ---------------------------------------------------------------------------
# Resultados del cálculo (Sprint 2, parte 2)
# Cada cálculo es una copia fija: no se modifica si luego cambian las entradas.
# ---------------------------------------------------------------------------


class Calculo(models.Model):
    """Resultado guardado de aplicar mínimos cuadrados a un escenario (HU-05)."""

    escenario = models.ForeignKey(
        Escenario,
        on_delete=models.CASCADE,
        related_name="calculos",
        verbose_name="escenario",
    )
    fecha = models.DateTimeField("fecha del cálculo", auto_now_add=True)
    # Revisión de las entradas usada. Si el escenario ya tiene otra, el
    # cálculo queda desactualizado (ver la propiedad vigente).
    revision_entradas = models.PositiveIntegerField("revisión de las entradas")
    metodo = models.CharField("método", max_length=30)
    version_motor = models.CharField("versión del motor", max_length=20)
    tipo_periodo = models.CharField(
        "tipo de período", max_length=10, choices=Escenario.TipoPeriodo.choices
    )
    horizonte = models.PositiveSmallIntegerField("períodos proyectados")
    n = models.PositiveIntegerField("n (períodos históricos)")
    suma_x = models.PositiveBigIntegerField("ΣX")
    suma_y = models.DecimalField("ΣY", max_digits=40, decimal_places=0)
    suma_x2 = models.DecimalField("ΣX²", max_digits=40, decimal_places=0)
    suma_y2 = models.DecimalField("ΣY²", max_digits=40, decimal_places=0)
    suma_xy = models.DecimalField("ΣXY", max_digits=40, decimal_places=0)
    a = models.DecimalField("a (intercepto)", max_digits=34, decimal_places=10)
    b = models.DecimalField("b (pendiente)", max_digits=34, decimal_places=10)
    r2 = models.DecimalField("R²", max_digits=11, decimal_places=10, null=True, blank=True)
    total_proyectado = models.PositiveBigIntegerField("total de unidades proyectadas")
    tabla_historica = models.JSONField("tabla de mínimos cuadrados")
    entradas = models.JSONField("copia de los históricos y la configuración")

    class Meta:
        ordering = ["-fecha", "-pk"]
        verbose_name = "cálculo"
        verbose_name_plural = "cálculos"

    @property
    def vigente(self):
        """True si las entradas del escenario no cambiaron desde este cálculo."""
        return self.revision_entradas == self.escenario.revision_entradas

    def __str__(self):
        return f"Cálculo {self.pk} · {self.escenario} (revisión {self.revision_entradas})"


class PeriodoProyectado(models.Model):
    """Un período futuro proyectado con Y = a + bX."""

    calculo = models.ForeignKey(
        Calculo,
        on_delete=models.CASCADE,
        related_name="periodos",
        verbose_name="cálculo",
    )
    x = models.PositiveIntegerField("X")
    periodo_inicio = models.DateField("inicio del período")
    valor_proyectado = models.DecimalField(
        "valor proyectado (sin redondear)", max_digits=34, decimal_places=10
    )
    unidades = models.PositiveBigIntegerField("unidades proyectadas")

    class Meta:
        ordering = ["calculo", "x"]
        verbose_name = "período proyectado"
        verbose_name_plural = "períodos proyectados"
        constraints = [
            models.UniqueConstraint(fields=["calculo", "x"], name="periodo_x_unico_por_calculo"),
        ]

    def __str__(self):
        return f"{self.periodo_inicio:%Y-%m-%d} (X={self.x}): {self.unidades}"


class LineaCalculo(models.Model):
    """Copia de una línea de producto tal como estaba al calcular."""

    calculo = models.ForeignKey(
        Calculo,
        on_delete=models.CASCADE,
        related_name="lineas",
        verbose_name="cálculo",
    )
    nombre = models.CharField("nombre", max_length=100)
    orden = models.PositiveIntegerField("orden")
    participacion = models.DecimalField("participación (%)", max_digits=5, decimal_places=2)
    precio = models.DecimalField("precio de lista", max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["calculo", "orden"]
        verbose_name = "línea del cálculo"
        verbose_name_plural = "líneas del cálculo"
        constraints = [
            models.UniqueConstraint(fields=["calculo", "orden"], name="linea_calculo_orden_unico"),
        ]

    def __str__(self):
        return f"{self.orden}. {self.nombre}"


class Distribucion(models.Model):
    """Unidades y ventas brutas de una línea en un período proyectado."""

    periodo_proyectado = models.ForeignKey(
        PeriodoProyectado,
        on_delete=models.CASCADE,
        related_name="distribuciones",
        verbose_name="período proyectado",
    )
    linea_calculo = models.ForeignKey(
        LineaCalculo,
        on_delete=models.CASCADE,
        related_name="distribuciones",
        verbose_name="línea del cálculo",
    )
    unidades = models.PositiveBigIntegerField("unidades")
    ventas_brutas = models.DecimalField("ventas brutas", max_digits=14, decimal_places=2)

    class Meta:
        ordering = ["periodo_proyectado", "linea_calculo"]
        verbose_name = "distribución"
        verbose_name_plural = "distribuciones"
        constraints = [
            models.UniqueConstraint(
                fields=["periodo_proyectado", "linea_calculo"],
                name="distribucion_unica_por_periodo_y_linea",
            ),
        ]

    def __str__(self):
        return f"{self.periodo_proyectado} · {self.linea_calculo}: {self.unidades}"
