
from rest_framework import serializers


class HistoricoSerializer(serializers.Serializer):

    periodo_inicio = serializers.DateField()

    unidades = serializers.IntegerField(
        min_value=0,
        max_value=9223372036854775807
    )


class CalculoSerializer(serializers.Serializer):

    historicos = HistoricoSerializer(
        many=True,
        min_length=5
    )

    tipo_periodo = serializers.ChoiceField(
        choices=[
            "semanal",
            "mensual",
            "trimestral",
            "anual"
        ]
    )

    horizonte = serializers.IntegerField(
        min_value=1,
        max_value=12
    )
