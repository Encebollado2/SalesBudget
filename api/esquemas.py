from decimal import Decimal

from rest_framework import serializers
from .serializers import EscenarioEntradaSerializer


class EscenarioCreacionSchema(EscenarioEntradaSerializer):
    revision_entradas = None


class HistoricoSchema(serializers.Serializer):
    periodo_inicio = serializers.DateField()
    unidades = serializers.IntegerField(min_value=0)


class HistoricosEntradaSchema(serializers.Serializer):
    revision_entradas = serializers.IntegerField(min_value=0)
    historicos = HistoricoSchema(many=True)


class LineaProductoSchema(serializers.Serializer):
    nombre = serializers.CharField()
    orden = serializers.IntegerField(min_value=1)

    participacion = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=Decimal("0.00"),
        max_value=Decimal("100.00"),
        required=False,
        help_text="Participación manual de la línea."
    )

    unidades_vendidas = serializers.IntegerField(
        min_value=0,
        required=False,
        help_text="Unidades para calcular la participación automática."
    )

    precio = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.01")
    )


class LineasEntradaSchema(serializers.Serializer):
    revision_entradas = serializers.IntegerField(min_value=0)
    lineas = LineaProductoSchema(many=True)


class CalculoEntradaSchema(serializers.Serializer):
    revision_entradas = serializers.IntegerField(min_value=0)