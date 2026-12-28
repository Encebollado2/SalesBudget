from rest_framework import serializers

from empresas.models import Empresa
from presupuestos.models import Escenario


class LoginSerializer(serializers.Serializer):

    username = serializers.CharField(max_length=150)

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False
    )


class EmpresaSerializer(serializers.ModelSerializer):

    class Meta:
        model = Empresa

        fields = (
            "id",
            "nombre",
            "unidad_medida",
            "moneda",
        )

        read_only_fields = fields


class EscenarioSerializer(serializers.ModelSerializer):

    empresa_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = Escenario

        fields = (
            "id",
            "empresa_id",
            "nombre",
            "tipo_periodo",
            "horizonte",
            "revision_entradas",
        )

        read_only_fields = fields


class EscenarioEntradaSerializer(serializers.Serializer):

    nombre = serializers.CharField(
        max_length=Escenario._meta.get_field(
            "nombre"
        ).max_length,
        trim_whitespace=True
    )

    tipo_periodo = serializers.ChoiceField(
        choices=Escenario._meta.get_field(
            "tipo_periodo"
        ).choices
    )

    horizonte = serializers.IntegerField(
        min_value=1,
        max_value=12,
        default=3
    )

    revision_entradas = serializers.IntegerField(
        min_value=0,
        required=False
    )

    def validate(self, attrs):

        campos_editables = {
            "nombre",
            "tipo_periodo",
            "horizonte",
        }

        permitidos = set(campos_editables)

        if self.partial:
            permitidos.add("revision_entradas")

        desconocidos = set(self.initial_data) - permitidos

        if desconocidos:
            raise serializers.ValidationError({
                campo: ["Campo no permitido."]
                for campo in desconocidos
            })

        if self.partial and not (
            set(attrs) & campos_editables
        ):
            raise serializers.ValidationError({
                "non_field_errors": [
                    "Debe enviar al menos un campo editable."
                ]
            })

        return attrs