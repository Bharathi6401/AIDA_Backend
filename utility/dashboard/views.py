















# from rest_framework import generics
# from .models import Data, Timing, Machine, Device, ActualDeviceName, Parameter
# from .serializers import DataSerializer
# from datetime import datetime, timedelta, time
# from django.utils import timezone

# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework import status
# from django.utils.dateparse import parse_datetime

# class DataListView(generics.ListAPIView):
#     serializer_class = DataSerializer

#     """def get_queryset(self):
#         queryset = Data.objects.select_related(
#             'machine', 'actual_device_name', 'parameter'
#         ).all()

#         machine_id = self.request.query_params.get("machine_id")
#         if machine_id:
#             queryset = queryset.filter(machine__machine_id=machine_id)

#         # Fetch latest timing
#         timing_qs = Timing.objects.all()
#         if machine_id:
#             timing_qs = timing_qs.filter(machine__machine_id=machine_id)

#         latest_timing = timing_qs.order_by('-timing_id').first()

#         if latest_timing:
#             now = timezone.now()
#             today = now.date()

#             # Convert integer hours to datetime objects
#             from_datetime = datetime.combine(today, time(hour=latest_timing.from_time))
#             to_datetime = datetime.combine(today, time(hour=latest_timing.to_time))

#             # If same hour (e.g., 7 to 7), assume it's next day
#             if latest_timing.to_time <= latest_timing.from_time:
#                 to_datetime += timedelta(days=1)

#             # Filter reading_time in the full datetime range
#             queryset = queryset.filter(
#                 reading_time__gte=from_datetime,
#                 reading_time__lt=to_datetime
#             )

#         return queryset.order_by('-reading_time')[:100]"""

#     def get_queryset(self):
#         queryset = Data.objects.select_related(
#             'machine', 'actual_device_name__device', 'parameter'
#         ).all()

#         machine_id = self.request.query_params.get("machine_id")
#         if machine_id:
#             queryset = queryset.filter(machine__machine_id=machine_id)

#         timing_qs = Timing.objects.all()
#         if machine_id:
#             timing_qs = timing_qs.filter(machine__machine_id=machine_id)

#         latest_timing = timing_qs.order_by('-timing_id').first()

#         if latest_timing:
#             now = timezone.now()
#             today = now.date()
#             from_datetime = datetime.combine(today, time(hour=latest_timing.from_time))
#             to_datetime = datetime.combine(today, time(hour=latest_timing.to_time))
#             if latest_timing.to_time <= latest_timing.from_time:
#                 to_datetime += timedelta(days=1)

#             queryset = queryset.filter(
#                 reading_time__gte=from_datetime,
#                 reading_time__lt=to_datetime
#             )

#         return queryset.order_by('-reading_time')

#     def list(self, request, *args, **kwargs):
#         queryset = self.get_queryset()
#         serialized_data = self.get_serializer(queryset, many=True).data

#         # Build a mapping of actual_device_name_id to latest planned/actual jobs
#         plc_job_data = {}

#         for item in serialized_data:
#             device_id = item['actual_device_name']
#             if device_id not in plc_job_data:
#                 device_obj = queryset.filter(actual_device_name_id=device_id).first()
#                 if device_obj and device_obj.actual_device_name.device.device_type.upper() == "PLC":
#                     planned = Data.objects.filter(
#                         actual_device_name=device_obj.actual_device_name,
#                         parameter__parameter_name="planned jobs"
#                     ).order_by('-reading_time').first()

#                     actual = Data.objects.filter(
#                         actual_device_name=device_obj.actual_device_name,
#                         parameter__parameter_name="actual jobs"
#                     ).order_by('-reading_time').first()

#                     plc_job_data[device_id] = {
#                         "planned_jobs": planned.value if planned else None,
#                         "actual_jobs": actual.value if actual else None
#                     }

#         # Inject planned_jobs and actual_jobs if applicable
#         for item in serialized_data:
#             jobs = plc_job_data.get(item['actual_device_name'], {})
#             item["planned_jobs"] = jobs.get("planned_jobs")
#             item["actual_jobs"] = jobs.get("actual_jobs")

#         return Response(serialized_data)



# class InsertDataFromIoT(APIView):
#     def post(self, request):
#         data = request.data

#         try:
#             machine, _ = Machine.objects.get_or_create(machine_name=data["machine_name"])

#             device, _ = Device.objects.get_or_create(
#                 device_name=data["device_name"],
#                 defaults={"device_type": data.get("device_type", "Unknown")}
#             )

#             actual_device_name, _ = ActualDeviceName.objects.get_or_create(
#                 machine=machine,
#                 device=device,
#                 actual_device_name=data["actual_device_name"]
#             )

#             parameter, _ = Parameter.objects.get_or_create(parameter_name=data["parameter_name"])

#             reading_time = parse_datetime(data["reading_time"])
#             if not reading_time:
#                 return Response({"error": "Invalid reading_time format"}, status=status.HTTP_400_BAD_REQUEST)

#             Data.objects.create(
#                 machine=machine,
#                 actual_device_name=actual_device_name,
#                 parameter=parameter,
#                 value=data["value"],
#                 reading_time=reading_time
#             )

#             return Response({"message": "Data inserted successfully"}, status=status.HTTP_201_CREATED)

#         except KeyError as e:
#             return Response({"error": f"Missing field: {e}"}, status=status.HTTP_400_BAD_REQUEST)
#         except Exception as e:
#             return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
