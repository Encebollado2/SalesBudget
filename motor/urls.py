from django.urls import path
from .views import CalcularProyeccionView

app_name = "motor"

urlpatterns = [
    path("calcular/", CalcularProyeccionView.as_view(), name="calcular"),
]
