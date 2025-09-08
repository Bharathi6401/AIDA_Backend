from django.utils import timezone
from datetime import datetime, time
from django.db import connection
from django.http import JsonResponse
from rest_framework.views import APIView

class TodaysConsumption(APIView):
    """
    Calculate today's energy consumption using raw SQL on asset_reading table.
    """
    def get(self, request):
        today = timezone.localdate()
        start = datetime.combine(today, time.min)
        end = datetime.combine(today, time.max)

        # Last reading before today
        sql_before_today = """
            SELECT value
            FROM asset_reading
            WHERE timestamp < %s
            ORDER BY timestamp DESC, id DESC
            LIMIT 1
        """

        # Latest reading today
        sql_today_latest = """
            SELECT value
            FROM asset_reading
            WHERE timestamp >= %s AND timestamp <= %s
            ORDER BY timestamp DESC, id DESC
            LIMIT 1
        """

        with connection.cursor() as cursor:
            cursor.execute(sql_before_today, [start])
            before_today_row = cursor.fetchone()
            before_today_value = before_today_row[0] if before_today_row else 0.0

            cursor.execute(sql_today_latest, [start, end])
            today_latest_row = cursor.fetchone()
            today_latest_value = today_latest_row[0] if today_latest_row else 0.0

        # Calculate today's consumption
        consumption = max(0, today_latest_value - before_today_value)

        return JsonResponse({
            "date": str(today),
            "consumption_kwh": round(consumption, 2)
        })
