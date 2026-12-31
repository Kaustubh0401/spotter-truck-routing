from datetime import datetime, timezone

from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .services import PlannerError, build_plan


class PlanRequest(serializers.Serializer):
    origin = serializers.CharField(max_length=200)
    destination = serializers.CharField(max_length=200)
    departure = serializers.DateTimeField()
    load_lb = serializers.FloatField(min_value=0, max_value=200_000)
    spacing_mi = serializers.ChoiceField(choices=[10, 25, 50], default=25)


class HealthView(APIView):
    def get(self, request):
        return Response({"status": "ok"})


class PlanView(APIView):
    def post(self, request):
        serializer = PlanRequest(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Check the form fields and try again.", "fields": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )
        data = serializer.validated_data
        departure: datetime = data["departure"]
        if departure.tzinfo is None:
            departure = departure.replace(tzinfo=timezone.utc)
        try:
            plan = build_plan(
                origin_name=data["origin"],
                destination_name=data["destination"],
                departure=departure,
                load_lb=data["load_lb"],
                spacing_mi=float(data["spacing_mi"]),
            )
        except PlannerError as exc:
            return Response({"error": str(exc)}, status=exc.status)
        return Response(plan)
