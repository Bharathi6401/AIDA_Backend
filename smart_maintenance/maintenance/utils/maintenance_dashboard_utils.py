from collections import defaultdict
from datetime import timedelta
from django.db.models import Avg, ExpressionWrapper, DurationField, F
from django.db.models.functions import TruncMonth
from maintenance.models import *
from django.db import connection
import datetime
import logging
from django.utils import timezone
from django.db.models.functions import TruncMonth
logger = logging.getLogger(__name__)




def format_duration(td):
    """Convert timedelta to HH:MM:SS format."""
    if isinstance(td, timedelta):
        total_seconds = int(td.total_seconds())
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return "00:00:00"


def ensure_aware(dt):
    """
    Convert naive datetimes to UTC-aware. If dt is already aware, return as-is.
    If dt is None, return None.
    """
    if dt is None:
        return None
    # django.utils.timezone.is_naive handles both naive/aware detection
    if timezone.is_naive(dt):
        # assume naive timestamps are in UTC (change if they're in a different tz)
        return timezone.make_aware(dt, datetime.timezone.utc)
    return dt
    

#----------old----------

# def get_mttr_map(service_name, year):
#     qs = (
#         TaskBoard.objects.filter(
#             maintanence_type__service_name__iexact=service_name,
#             started_at__isnull=False,
#             completed_at__isnull=False,
#             completed_at__year=year
#         )
#         .annotate(
#             month=TruncMonth('completed_at'),
#             repair_duration=ExpressionWrapper(
#                 F('completed_at') - F('started_at'),
#                 output_field=DurationField()
#             )
#         )
#         .values('month')
#         .annotate(mttr=Avg('repair_duration'))
#         .order_by('month')
#     )
#     return {
#         item['month'].month: format_duration(item['mttr'])
#         for item in qs
#     }



# def get_mtbf_map(year):
#     breakdown_tasks = (
#         TaskBoard.objects.filter(
#             maintanence_type__service_name__iexact="breakdown",
#             started_at__isnull=False,
#             completed_at__isnull=False,
#             completed_at__year=year
#         )
#         .annotate(month=TruncMonth('completed_at'))
#         .order_by('asset_master__id', 'started_at')
#         .values('month', 'asset_master__id', 'started_at', 'completed_at')
#     )

#     # small debug: log count / sample (avoid logging huge querysets in prod)
#     try:
#         sample = list(breakdown_tasks[:5])
#         logger.debug("breakdown_tasks sample: %s", sample)
#     except Exception:
#         logger.debug("Couldn't materialize breakdown_tasks sample")

#     monthly_tasks = defaultdict(list)
#     for task in breakdown_tasks:
#         month_dt = task.get('month')
#         if month_dt is None:
#             # defensive: skip tasks missing truncated month
#             logger.debug("Skipping task without month: %s", task)
#             continue
#         monthly_tasks[month_dt.month].append(task)

#     mtbf_map = {}
#     for month, tasks in monthly_tasks.items():
#         uptimes = []
#         for i in range(1, len(tasks)):
#             prev = tasks[i - 1]
#             curr = tasks[i]
#             # only compare tasks for the same asset
#             if prev['asset_master__id'] != curr['asset_master__id']:
#                 continue

#             start = ensure_aware(curr.get('started_at'))
#             end = ensure_aware(prev.get('completed_at'))

#             if start is None or end is None:
#                 logger.debug("Skipping pair with None datetime: prev=%s curr=%s", prev, curr)
#                 continue

#             try:
#                 uptime = start - end
#             except Exception as exc:
#                 # log and skip any unexpected subtraction error
#                 logger.exception(
#                     "Failed to compute uptime for prev=%s curr=%s: %s", prev, curr, exc
#                 )
#                 continue

#             # keep only positive uptimes
#             if uptime.total_seconds() > 0:
#                 uptimes.append(uptime)
#             else:
#                 logger.debug("Non-positive uptime skipped: %s (prev=%s curr=%s)", uptime, prev, curr)

#         if uptimes:
#             avg_uptime = sum(uptimes, timedelta()) / len(uptimes)
#             mtbf_map[month] = format_duration(avg_uptime)
#         else:
#             mtbf_map[month] = "00:00:00"
#     return mtbf_map


#----------Neww----------



# def get_mtbf_map(year, plant_id):
#     failures = (
#         TaskBoard.objects.filter(
#             maintanence_type__service_name__iexact="Breakdown",
#             asset_master__model_plant=plant_id,
#             assigned_at__isnull=False,
#             assigned_at__year=year
#         )
#         .annotate(month=TruncMonth('assigned_at'))
#         .order_by('asset_master__id', 'assigned_at')
#         .values('month', 'asset_master__id', 'assigned_at')
#     )

#     monthly_tasks = defaultdict(list)
#     for task in failures:
#         monthly_tasks[task["month"].month].append(task)

#     mtbf_map = {}

#     for month, tasks in monthly_tasks.items():
#         uptimes = []

#         for i in range(1, len(tasks)):
#             prev = tasks[i - 1]
#             curr = tasks[i]

#             if prev["asset_master__id"] != curr["asset_master__id"]:
#                 continue

#             prev_fail = ensure_aware(prev["assigned_at"])
#             curr_fail = ensure_aware(curr["assigned_at"])

#             if prev_fail and curr_fail:
#                 uptime = curr_fail - prev_fail
#                 if uptime.total_seconds() > 0:
#                     uptimes.append(uptime)

#         if uptimes:
#             total_uptime = sum(uptimes, timedelta())
#             number_of_failures = len(uptimes) + 1
#             mtbf_val = total_uptime / number_of_failures
#             mtbf_map[month] = format_duration(mtbf_val)
#         else:
#             mtbf_map[month] = "00:00:00"

#     return mtbf_map



from collections import defaultdict
from datetime import timedelta
from django.db.models import F
from django.db.models.functions import TruncMonth
from django.utils.timezone import make_aware
from collections import defaultdict
from datetime import timedelta
from django.utils.timezone import make_aware
from django.db.models.functions import TruncMonth



def ensure_aware(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return make_aware(dt)
    return dt

# def get_mtbf_map(year, plant_id):

#     failures = (
#         TaskBoard.objects.filter(
#             maintanence_type__service_name__iexact="Breakdown",
#             asset_master__model_plant=plant_id,
#             assigned_at__isnull=False,
#             completed_at__isnull=False,
#             assigned_at__year=year
#         )
#         .order_by('asset_master__id', 'assigned_at')
#         .values(
#             'asset_master__id',
#             'assigned_at',
#             'completed_at'
#         )
#     )

#     # group by machine
#     machines = defaultdict(list)
#     for row in failures:
#         machines[row["asset_master__id"]].append(row)

#     monthly_mtbf = defaultdict(list)

#     for machine_id, tasks in machines.items():

#         for i in range(1, len(tasks)):
#             prev = tasks[i-1]
#             curr = tasks[i]

#             # compute uptime
#             prev_completed = ensure_aware(prev["completed_at"])
#             curr_assigned = ensure_aware(curr["assigned_at"])

#             uptime = curr_assigned - prev_completed

#             if uptime.total_seconds() > 0:

#                 # assign to month of PREVIOUS assigned_at
#                 month = ensure_aware(prev["assigned_at"]).month
#                 monthly_mtbf[month].append(uptime)

#     # final map
#     result = {}
#     for month in range(1, 12+1):
#         if month in monthly_mtbf and monthly_mtbf[month]:
#             avg_uptime = sum(monthly_mtbf[month], timedelta()) / len(monthly_mtbf[month])
#             result[month] = format_duration(avg_uptime)
#         else:
#             result[month] = "00:00:00"

#     return result



def get_mtbf_map(year, plant_id):

    failures = (
        TaskBoard.objects.filter(
            maintanence_type__service_name__iexact="Breakdown",
            asset_master__model_plant=plant_id,
            assigned_at__isnull=False,
            completed_at__isnull=False,
            assigned_at__year=year
        )
        .order_by('asset_master__id', 'assigned_at')
        .values(
            'asset_master__id',
            'assigned_at',
            'completed_at'
        )
    )

    # group by machine
    machines = defaultdict(list)
    for row in failures:
        machines[row["asset_master__id"]].append(row)

    monthly_mtbf = defaultdict(list)

    for machine_id, tasks in machines.items():

        for i in range(1, len(tasks)):
            prev = tasks[i-1]
            curr = tasks[i]

            # compute uptime
            prev_completed = ensure_aware(prev["completed_at"])
            curr_assigned = ensure_aware(curr["assigned_at"])

            uptime = curr_assigned - prev_completed

            if uptime.total_seconds() > 0:

                # assign to month of PREVIOUS assigned_at
                month = ensure_aware(prev["assigned_at"]).month
                monthly_mtbf[month].append(uptime)

    # final map
    result = {}
    for month in range(1, 12+1):
        if month in monthly_mtbf and monthly_mtbf[month]:
            avg_uptime = sum(monthly_mtbf[month], timedelta()) / len(monthly_mtbf[month])
            result[month] = format_duration(avg_uptime)
        else:
            result[month] = "00:00:00"

    return result


from django.db import connection

def get_mttr_map(service_name, year, plant_id):

    mttr_query = """
        WITH calc AS (
            SELECT
                EXTRACT(EPOCH FROM (tb.completed_at - tb.started_at)) AS downtime_seconds,
                DATE_TRUNC('month', tb.started_at) AS month
            FROM task_board tb
            JOIN model_master mm ON tb.asset_master_id = mm.id
            JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
            WHERE mm.model_plant = %s
              AND mt.service_name ILIKE %s
              AND tb.status = 3
              AND tb.completed_at IS NOT NULL
              AND tb.started_at IS NOT NULL
              AND tb.completed_at > tb.started_at
              AND EXTRACT(YEAR FROM tb.started_at) = %s
        )
        SELECT
            month,
            TO_CHAR(
                (SUM(downtime_seconds) / COUNT(*)) * INTERVAL '1 second',
                'HH24:MI:SS'
            )::text AS mttr_time
        FROM calc
        GROUP BY month
        ORDER BY month;
    """

    with connection.cursor() as cursor:
        cursor.execute(mttr_query, [plant_id, service_name, year])
        mttr_rows = cursor.fetchall()

    # Build month → "HH:MM:SS"
    result = {}
    for month, mttr_time in mttr_rows:
        result[month.month] = mttr_time

    return result



# def get_mttr_map(service_name, year, plant_id):

#     mttr_query = """
#         WITH calc AS (
#             SELECT
#                 EXTRACT(EPOCH FROM (tb.completed_at - tb.assigned_at)) AS downtime_seconds,
#                 DATE_TRUNC('month', tb.assigned_at) AS month
#             FROM task_board tb
#             JOIN model_master mm ON tb.asset_master_id = mm.id
#             JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
#             WHERE mm.model_plant = %s
#               AND mt.service_name ILIKE %s
#               AND tb.status = 3
#               AND tb.completed_at IS NOT NULL
#               AND tb.assigned_at IS NOT NULL
#               AND EXTRACT(YEAR FROM tb.assigned_at) = %s
#         )
#         SELECT
#             month,
#             TO_CHAR(
#                 (SUM(downtime_seconds) / COUNT(*)) * INTERVAL '1 second',
#                 'HH24:MI:SS'
#             )::text AS mttr_time
#         FROM calc
#         GROUP BY month
#         ORDER BY month;
#     """

#     with connection.cursor() as cursor:
#         cursor.execute(mttr_query, [plant_id, service_name, year])
#         mttr_rows = cursor.fetchall()

#     # Convert SQL rows → { month_number: "HH:MM:SS" }
#     result = {}
#     for month, mttr_time in mttr_rows:
#         result[month.month] = mttr_time

#     return result
 


# from django.db import connection

# def get_mttr_map(service_name, year, plant_id):

#     # 1️⃣ DEBUG QUERY — exact timestamps (IST)
#     debug_query = """
#         SELECT
#             tb.task_id,

#             -- assigned_at: timestamptz auto-converted to IST by PostgreSQL
#             to_char(
#                 tb.assigned_at,
#                 'YYYY-MM-DD HH24:MI:SS.US'
#             )::text AS assigned_exact,

#             -- completed_at: also timestamptz, auto IST
#             to_char(
#                 tb.completed_at,
#                 'YYYY-MM-DD HH24:MI:SS.US'
#             )::text AS completed_exact,

#             -- Correct downtime (timestamptz - timestamptz)
#             EXTRACT(
#                 EPOCH FROM (tb.completed_at - tb.assigned_at)
#             ) AS downtime_seconds

#         FROM task_board tb
#         JOIN model_master mm ON tb.asset_master_id = mm.id
#         JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id

#         WHERE mm.model_plant = %s
#           AND mt.service_name ILIKE %s
#           AND tb.status = 3
#           AND tb.completed_at IS NOT NULL
#           AND tb.assigned_at IS NOT NULL
#           AND EXTRACT(YEAR FROM tb.assigned_at) = %s

#         ORDER BY tb.assigned_at;
#     """

#     with connection.cursor() as cursor:
#         cursor.execute(debug_query, [plant_id, service_name, year])
#         debug_rows = cursor.fetchall()

#     print("\n=========== DEBUG — EXACT IST ===========")
#     for tid, a, c, secs in debug_rows:
#         print(f"Task {tid}")
#         print(f" Assigned IST  : {a}")
#         print(f" Completed IST : {c}")
#         print(f" Downtime (s)  : {secs}")
#         print("-------------------------------------")
#     print("========================================\n")

#     # 2️⃣ MTTR QUERY (monthly)
#     mttr_query = """
#         WITH calc AS (
#             SELECT
#                 EXTRACT(EPOCH FROM (tb.completed_at - tb.assigned_at)) AS downtime_seconds,
#                 DATE_TRUNC('month', tb.assigned_at) AS month
#             FROM task_board tb
#             JOIN model_master mm ON tb.asset_master_id = mm.id
#             JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
#             WHERE mm.model_plant = %s
#               AND mt.service_name ILIKE %s
#               AND tb.status = 3
#               AND tb.completed_at IS NOT NULL
#               AND tb.assigned_at IS NOT NULL
#               AND EXTRACT(YEAR FROM tb.assigned_at) = %s
#         )
#         SELECT
#             month,
#             TO_CHAR(
#                 (SUM(downtime_seconds) / COUNT(*)) * INTERVAL '1 second',
#                 'HH24:MI:SS'
#             )::text AS mttr_time
#         FROM calc
#         GROUP BY month
#         ORDER BY month;
#     """

#     with connection.cursor() as cursor:
#         cursor.execute(mttr_query, [plant_id, service_name, year])
#         mttr_rows = cursor.fetchall()

#     # Always return dict
#     result = {}
#     for month, mttr in mttr_rows:
#         result[month.month] = mttr

#     return result







