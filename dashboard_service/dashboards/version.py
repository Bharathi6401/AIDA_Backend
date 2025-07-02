from django.http import JsonResponse
from rest_framework.views import APIView
from dashboards.version_utils import get_machine_pdf_versions


class MachinePDFVersionView(APIView):
    def get(self, request):
        try:
            data = get_machine_pdf_versions()
            return JsonResponse(data, safe=False, status=200)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
