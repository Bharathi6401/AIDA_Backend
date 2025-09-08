from django.utils import timezone
from datetime import datetime, time
from django.http import JsonResponse
from rest_framework.views import APIView
from dashboard.utils.energry_dashboard_utils import *


class TodaysConsumption(APIView):
    """
    API to calculate today's energy consumption using raw SQL.
    """

    def get(self, request):
        today = timezone.localdate()
        start = datetime.combine(today, time.min)
        end = datetime.combine(today, time.max)

        before_today_value = get_last_reading_before(start)
        today_latest_value = get_latest_reading_between(start, end)

        consumption = max(0, today_latest_value - before_today_value)

        return JsonResponse({
            "date": str(today),
            "consumption_kwh": round(consumption, 2)
        })

class MonthlyConsumption(APIView):
    """
    API to calculate this month's energy consumption using raw SQL.
    """

    def get(self, request):
        now = timezone.now()
        start_of_month = timezone.make_aware(datetime(now.year, now.month, 1))

        month_consumption = get_monthly_consumption(start_of_month)

        return JsonResponse({
            "month": now.strftime("%Y-%m"),
            "consumption_kwh": round(month_consumption, 2)
        })
