from datetime import datetime
from django.utils import timezone
from django.http import JsonResponse
from rest_framework.views import APIView
from utility.response import *
from django.db import connection
import pytz

class VisionManagementAPIView(APIView):
    def post(self, request):
        
        try:
            tz = pytz.timezone("Asia/Kolkata")
            now = timezone.now().astimezone(tz)
            today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

            with connection.cursor() as cursor:
                cursor.execute("SET TIMEZONE TO 'Asia/Kolkata';")
                
                # Fetch all today's rows ordered by time
                cursor.execute("""
                    SELECT time, total_count, current_count
                    FROM public.vision
                    WHERE time >= %s AND time <= %s
                    ORDER BY time ASC;
                """, [today_start, now])
                rows = cursor.fetchall()

            hourly_data = []
            prev_hour_last_total = 0
            current_hour = None
            hour_last_total = 0
            hour_counts = []

            for row in rows:
                timestamp, total_count, current_count = row
                # Ensure timestamp is aware datetime
                if isinstance(timestamp, str):
                    timestamp = datetime.fromisoformat(timestamp)
                if timezone.is_naive(timestamp):
                    timestamp = timestamp.replace(tzinfo=tz)

                
                hour_start = timestamp.replace(minute=0, second=0, microsecond=0)
                
                if current_hour != hour_start:
                    # Save previous hour's data
                    if current_hour is not None:
                        total_increment = max(hour_last_total - prev_hour_last_total, 0)
                        hourly_data.append({
                            "hour": f"{current_hour.strftime('%H:%M')}",
                            "total_current_count": total_increment,
                            "avg_current_count": round(sum(hour_counts)/len(hour_counts),2) if hour_counts else 0,
                            "peak_current_count": max(hour_counts) if hour_counts else 0
                        })
                        prev_hour_last_total = hour_last_total
                    
                    current_hour = hour_start
                    hour_counts = []

                hour_last_total = total_count
                hour_counts.append(current_count)

            # Add last hour
            if current_hour is not None:
                total_increment = max(hour_last_total - prev_hour_last_total, 0)
                hourly_data.append({
                    "hour": f"{current_hour.strftime('%H:%M')}",
                    "total_current_count": total_increment,
                    "avg_current_count": round(sum(hour_counts)/len(hour_counts),2) if hour_counts else 0,
                    "peak_current_count": max(hour_counts) if hour_counts else 0
                })

            # Latest live count at current time (nearest previous)
            current_live_count = 0
            live_time = None
            total_capacity = 0
            for row in reversed(rows):
                timestamp, total_count, current_count = row
                print(row,'row--')
                if isinstance(timestamp, str):
                    timestamp = datetime.fromisoformat(timestamp)
                timestamp = timestamp.replace(tzinfo=tz)
                print(timestamp,'timestamp')
                if timestamp <= now:
                    current_live_count = current_count
                    total_capacity = total_count
                    print(current_live_count,'current_live_count')
                    live_time = timestamp.strftime("%H:%M")
                    break

            response_data = {
                "current_live_count": current_live_count,
                "live_time": live_time,
                "total_capacity": total_capacity,
                "hourly_data": hourly_data
            }
            return ApiResponse.success('true','type_2',response_data)
        
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

# class VisionManagementAPIView(APIView):
#     def post(self, request):
#         tz = pytz.timezone("Asia/Kolkata")
#         now = timezone.now().astimezone(tz)
#         today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

#         with connection.cursor() as cursor:
#             cursor.execute("SET TIMEZONE TO 'Asia/Kolkata';")
            
#             # Hourly aggregation
#             cursor.execute("""
#                 SELECT 
#                     date_trunc('hour', time) AS hour,
#                     SUM(current_count) AS total_current_count,
#                     AVG(current_count) AS avg_count,
#                     MAX(current_count) AS peak_count
#                 FROM public.vision
#                 WHERE time >= %s AND time <= %s
#                 GROUP BY date_trunc('hour', time)
#                 ORDER BY hour ASC;
#             """, [today_start, now])
#             rows = cursor.fetchall()

#             # Latest live count and its timestamp
#             cursor.execute("""
#                 SELECT current_count, time
#                 FROM public.vision
#                 WHERE time <= %s
#                 ORDER BY time DESC
#                 LIMIT 1;
#             """, [now])
#             latest_row = cursor.fetchone()
#             if latest_row:
#                 current_live_count = latest_row[0]
#                 live_time = latest_row[1].astimezone(tz).strftime("%H:%M")
#             else:
#                 current_live_count = 0
#                 live_time = None

#         hourly_data = []
#         for row in rows:
#             hour_start = row[0]
#             hourly_data.append({
#                 "hour": f"{hour_start.strftime('%H:%M')}",
#                 "total_current_count": float(row[1]) if row[1] is not None else 0.0,
#                 "avg_current_count": float(row[2]) if row[2] is not None else 0.0,
#                 "peak_current_count": float(row[3]) if row[3] is not None else 0.0
#             })

#         return JsonResponse({
#             "current_live_count": current_live_count,
#             "live_time": live_time,
#             "hourly_data": hourly_data
#         }, safe=False)



# class VisionManagementAPIView(APIView):
#     def post(self, request):
#         tz = pytz.timezone("Asia/Kolkata")
#         now = timezone.now().astimezone(tz)
#         today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
#         today_end = today_start + timedelta(days=1)

#         with connection.cursor() as cursor:
#             cursor.execute("SET TIMEZONE TO 'Asia/Kolkata';")
#             cursor.execute("""
#                 WITH hours AS (
#                     SELECT generate_series(%s::timestamp, %s::timestamp, interval '1 hour') AS hour
#                 )
#                 SELECT
#                     h.hour,
#                     COALESCE(SUM(v.current_count), 0) AS total_current_count,
#                     COALESCE(AVG(v.current_count), 0) AS avg_count,
#                     COALESCE(MAX(v.current_count), 0) AS peak_count
#                 FROM hours h
#                 LEFT JOIN public.vision v
#                     ON date_trunc('hour', v.time) = h.hour
#                 GROUP BY h.hour
#                 ORDER BY h.hour ASC;
#             """, [today_start, today_end])

#             rows = cursor.fetchall()

#         data = []
#         for row in rows:
#             hour_start = row[0]
#             hour_end = hour_start + timedelta(hours=1)
#             data.append({
#                 "hour": f"{hour_start.strftime('%H:%M')}–{hour_end.strftime('%H:%M')}",
#                 "total_current_count": float(row[1]),
#                 "avg_current_count": float(row[2]),
#                 "peak_current_count": float(row[3])
#             })

#         return JsonResponse({"hourly_data": data}, safe=False)


