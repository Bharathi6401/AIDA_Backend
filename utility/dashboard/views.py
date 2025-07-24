from rest_framework import generics
from .models import Data, Timing
from .serializers import DataSerializer
from datetime import time
from django.utils import timezone

class DataListView(generics.ListAPIView):
    serializer_class = DataSerializer

    def get_queryset(self):
        queryset = Data.objects.select_related(
            'machine', 'actual_device_name', 'parameter'
        ).all()

        # machine_id = self.request.query_params.get("machine_id")
        # if machine_id:
        #     queryset = queryset.filter(machine__machine_id=machine_id)

        # # Get the latest Timing entry
        # timing_qs = Timing.objects.all()
        # if machine_id:
        #     timing_qs = timing_qs.filter(machine__machine_id=machine_id)

        # latest_timing = timing_qs.order_by('-timing_id').first()

        # if latest_timing:
        #     from_minutes = (latest_timing.from_time // 100) * 60 + (latest_timing.from_time % 100)
        #     to_minutes = (latest_timing.to_time // 100) * 60 + (latest_timing.to_time % 100)

        #     def time_to_minutes(dt):
        #         return dt.hour * 60 + dt.minute

        #     queryset = [
        #         data for data in queryset
        #         if from_minutes <= time_to_minutes(data.reading_time) <= to_minutes
        #     ]

        return sorted(queryset, key=lambda x: x.reading_time, reverse=True)[:100]
    