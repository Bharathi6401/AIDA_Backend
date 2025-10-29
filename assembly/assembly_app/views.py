from django.shortcuts import render
from rest_framework.views import APIView
from django.http import JsonResponse
import json
from django.conf import settings
from django.views import View


class HealthCheck(APIView):
    def get(self, request):
        return JsonResponse({"status": "ok"})