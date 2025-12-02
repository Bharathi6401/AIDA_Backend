from rest_framework.views import APIView
from django.http import JsonResponse
from django.db import connection
from assembly.response import *
from .utils.vehicle_filter_util import *


class VehicleFilter(APIView):
    def post(self,request):
        try:
            data=request.data
            status=data.get("Status",[])
            vehicle_type=data.get("Vehicletype",[])
            vehicle=data.get("Vehicle",[])
            model_id=data.get("Model_id",[])
            department=data.get("Department",[])
            plant=data.get("Plant",[])
            main_assembly=data.get("Mainassembly",[])
            

            status_ids = [s if isinstance(s, bool) else s.get("id") for s in status] if status else [] 
            vehicle_type_ids = [v["id"] for v in vehicle_type] if vehicle_type else []
            vehicle_ids = [m["id"] for m in vehicle] if vehicle else []
            model_id_ids = [n["id"] for n in model_id] if model_id else []
            department_ids = [d["id"] for d in department] if department else []
            plant_ids=[p["id"] for p in plant] if plant else[]
            main_assembly_ids=[ma["id"] for ma in main_assembly] if main_assembly else[]
            

            result=get_vehicle_filter_data(status_ids,vehicle_type_ids,vehicle_ids,model_id_ids,department_ids,plant_ids,main_assembly_ids)
            return ApiResponse.success("true","Filtered Vehicles",result)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))