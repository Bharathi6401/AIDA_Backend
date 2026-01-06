from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

class KaiZenHealthCheckAPIView(APIView):
    
    def get(self, request):
        return Response(
            {
                "status": "ok",
                "service": "Hello KaiZen Service",
            },
            status=status.HTTP_200_OK
        )
