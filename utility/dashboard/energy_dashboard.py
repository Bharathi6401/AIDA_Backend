from django.utils import timezone
from datetime import datetime, time, timedelta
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


class ShiftwiseConsumption(APIView):
    """
    API to calculate today's, monthly, and shift-wise consumption using raw SQL on shift_mst table.
    """

    def get(self, request):
        now = timezone.now()
        today = now.date()
        start_of_month = today.replace(day=1)

        # Total today
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT COALESCE(SUM(energy), 0)
                FROM shift_mst
                WHERE DATE(created_at) = %s
            """, [today])
            today_consumption = cursor.fetchone()[0]

        # Total month
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT COALESCE(SUM(energy), 0)
                FROM shift_mst
                WHERE DATE(created_at) >= %s
            """, [start_of_month])
            month_consumption = cursor.fetchone()[0]

        # Find all shifts (distinct shift_name)
        with connection.cursor() as cursor:
            cursor.execute("SELECT DISTINCT shift_name FROM shift_mst")
            all_shifts = [row[0] for row in cursor.fetchall()]

        # Initialize shiftwise with all shifts = 0
        shiftwise = {f"shift_{s.lower().replace(' ', '_')}": 0 for s in all_shifts}

        # Get today’s shift values
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT shift_name, COALESCE(SUM(energy), 0) as total
                FROM shift_mst
                WHERE DATE(created_at) = %s
                GROUP BY shift_name
            """, [today])
            today_shifts = cursor.fetchall()

        for shift_name, total in today_shifts:
            shiftwise[f"shift_{shift_name.lower().replace(' ', '_')}"] = total or 0

        return JsonResponse({
            "today_consumption": today_consumption,
            "month_consumption": month_consumption,
            "shiftwise": shiftwise
        })


class DailyConsumptionAPIView(APIView):
    """
    API to return last N days of daily energy consumption using raw SQL.
    """

    def get(self, request):
        # Get number of days from query params, default = 7
        days = int(request.GET.get('days', 7))
        start_date = timezone.now() - timedelta(days=days)

        daily_consumption = get_daily_consumption(start_date)

        # Format response
        data = [
            {"date": d['date'].isoformat(), "energy": round(d['total'], 2)}
            for d in daily_consumption
        ]

        return JsonResponse({"daily_data": data})
    
class DailyEnergyTableAPIView(APIView):
    """
    API to return daily energy readings with month total and cumulative energy using raw SQL.
    """

    def get(self, request):
        start_date = timezone.now() - timedelta(days=30)
        daily_table = get_daily_energy_table(start_date)

        # Format response
        rows = [
            {
                'date': row['date'].isoformat(),
                'energy_kwh': round(row['daily_total'], 2),
                'month_total_kwh': round(row['month_total'], 2),
                'cumulative_kwh': round(row['cumulative_total'], 2),
            }
            for row in daily_table
        ]

        return JsonResponse({'rows': rows})
    
class ShiftwiseEnergyTableAPIView(APIView):
    """
    API to return shiftwise energy with cumulative totals using raw SQL.
    """

    def get(self, request):
        shift_table = get_shiftwise_energy_table()

        rows = [
            {
                "shift_id": row['id'],
                "date": row['date'].isoformat(),
                "shift": row['shift_name'],
                "start_time": str(row['start_time']),
                "end_time": str(row['end_time']),
                "energy_kwh": round(row['energy'], 2),
                "cumulative_kwh": round(row['cumulative'], 2),
            }
            for row in shift_table
        ]

        return JsonResponse({"rows": rows})
