from django.urls import path

from .views import HealthView, PlanView

urlpatterns = [
    path("health", HealthView.as_view()),
    path("plan", PlanView.as_view()),
]
