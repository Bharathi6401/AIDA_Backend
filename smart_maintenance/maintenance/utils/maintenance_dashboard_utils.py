from collections import defaultdict
from datetime import timedelta
from django.db.models import Avg, ExpressionWrapper, DurationField, F
from django.db.models.functions import TruncMonth
from maintenance.models import *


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

from django.db import connection
from calendar import month_name

def get_mttr_map(service_name, year, plant_id):
    """
    Returns MTTR as:  { 8: "96:29:48" }
    This matches your view logic: breakdown_mttr_map.get(m)
    """

    query = """
        WITH calc AS (
            SELECT 
                EXTRACT(EPOCH FROM (tb.completed_at - tb.assigned_at)) AS downtime_seconds,
                DATE_TRUNC('month', tb.assigned_at) AS month
            FROM task_board tb
            JOIN model_master mm ON tb.asset_master_id = mm.id
            JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
            WHERE mm.model_plant = %s
              AND mt.service_name ILIKE %s
              AND tb.status = 3
              AND tb.assigned_at IS NOT NULL
              AND tb.completed_at IS NOT NULL
              AND tb.completed_at > tb.assigned_at
              AND EXTRACT(YEAR FROM tb.assigned_at) = %s
        )
        SELECT 
            month,
            TO_CHAR(
                (SUM(downtime_seconds) / COUNT(*)) * INTERVAL '1 second',
                'HH24:MI:SS'
            ) AS mttr_time
        FROM calc
        GROUP BY month
        ORDER BY month;
    """

    with connection.cursor() as cursor:
        cursor.execute(query, [plant_id, service_name, year])
        rows = cursor.fetchall()

    # Convert to dict { month_number: "HH:MM:SS" }
    result = {}

    for month, mttr_time in rows:
        result[month.month] = mttr_time

    return result



def get_mtbf_map(year, plant_id):
    failures = (
        TaskBoard.objects.filter(
            maintanence_type__service_name__iexact="Breakdown",
            asset_master__model_plant=plant_id,
            assigned_at__isnull=False,
            assigned_at__year=year
        )
        .annotate(month=TruncMonth('assigned_at'))
        .order_by('asset_master__id', 'assigned_at')
        .values('month', 'asset_master__id', 'assigned_at')
    )

    monthly_tasks = defaultdict(list)
    for task in failures:
        monthly_tasks[task["month"].month].append(task)

    mtbf_map = {}

    for month, tasks in monthly_tasks.items():
        uptimes = []

        for i in range(1, len(tasks)):
            prev = tasks[i - 1]
            curr = tasks[i]

            if prev["asset_master__id"] != curr["asset_master__id"]:
                continue

            prev_fail = ensure_aware(prev["assigned_at"])
            curr_fail = ensure_aware(curr["assigned_at"])

            if prev_fail and curr_fail:
                uptime = curr_fail - prev_fail
                if uptime.total_seconds() > 0:
                    uptimes.append(uptime)

        if uptimes:
            total_uptime = sum(uptimes, timedelta())
            number_of_failures = len(uptimes) + 1
            mtbf_val = total_uptime / number_of_failures
            mtbf_map[month] = format_duration(mtbf_val)
        else:
            mtbf_map[month] = "00:00:00"

    return mtbf_map






