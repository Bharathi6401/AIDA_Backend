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



#------------ Old-----


# def get_mttr_map(service_name, year,plant_id):
#     qs = (
#         TaskBoard.objects.filter(
#             maintanence_type__service_name__iexact=service_name,
#             asset_master_id__model_plant=plant_id,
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


# def get_mtbf_map(year,plant_id):
#     breakdown_tasks = (
#         TaskBoard.objects.filter(
#             maintanence_type__service_name__iexact="Breakdown",
#             asset_master__model_plant=plant_id,

#             started_at__isnull=False,
#             completed_at__isnull=False,
#             completed_at__year=year
#         )
#         .annotate(month=TruncMonth('completed_at'))
#         .order_by('asset_master__id', 'started_at')
#         .values('month', 'asset_master__id', 'started_at', 'completed_at')
#     )

#     print('11ggggggggg',breakdown_tasks,'breakdown_tasks----')

#     # small debug: log count / sample (avoid logging huge querysets in prod)
#     try:
#         sample = list(breakdown_tasks[:5])
#         logger.debug("breakdown_tasks sample11: %s", sample)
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

#     print(monthly_tasks,'monthly_tasks---')    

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
#                 print(uptime,'uptime-----')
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





#------------ new-----


# def get_mttr_map(service_name, year, plant_id):
#     qs = (
#         TaskBoard.objects.filter(
#             maintanence_type__service_name__iexact=service_name,
#             asset_master__model_plant=plant_id,
#             is_active=True,                         # ensure valid tasks
#             assigned_at__isnull=False,
#             completed_at__isnull=False,
#             assigned_at__year=year                  # use failure year, not completion year
#         )
#         .annotate(
#             month=TruncMonth('assigned_at'),        # FIXED: month of FAILURE, not completion
#             repair_duration=ExpressionWrapper(
#                 F('completed_at') - F('assigned_at'),
#                 output_field=DurationField()
#             )
#         )
#         .values('month')
#         .annotate(mttr=Avg('repair_duration'))
#         .order_by('month')
#     )

#     # Convert timedelta to HH:MM:SS
#     return {
#         item['month'].month: format_duration(item['mttr'])
#         for item in qs
#     }



# def get_mtbf_map(year, plant_id):
#     # Step 1 — Load only breakdown failures assigned this year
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

#     # Step 2 — Group failures by month
#     monthly_tasks = defaultdict(list)
#     for task in failures:
#         month = task["month"].month
#         monthly_tasks[month].append(task)

#     mtbf_map = {}

#     # Step 3 — Compute MTBF per month
#     for month, tasks in monthly_tasks.items():
#         uptimes = []

#         # Compute uptime intervals
#         for i in range(1, len(tasks)):
#             prev = tasks[i - 1]
#             curr = tasks[i]

#             # Only uptime for SAME MACHINE
#             if prev["asset_master__id"] != curr["asset_master__id"]:
#                 continue

#             prev_fail = ensure_aware(prev["assigned_at"])
#             curr_fail = ensure_aware(curr["assigned_at"])

#             if not prev_fail or not curr_fail:
#                 continue

#             uptime = curr_fail - prev_fail

#             if uptime.total_seconds() > 0:
#                 uptimes.append(uptime)

#         # Step 4 — Apply MTBF formula
#         if uptimes:
#             total_operating_time = sum(uptimes, timedelta())

#             # number_of_failures = uptime_intervals + 1  
#             # Example: 3 failures = 2 intervals
#             number_of_failures = len(uptimes) + 1

#             mtbf_value = total_operating_time / number_of_failures
#             mtbf_map[month] = format_duration(mtbf_value)
#         else:
#             mtbf_map[month] = "00:00:00"

#     return mtbf_map



def get_mttr_map(service_name, year, plant_id):
    qs = (
        TaskBoard.objects.filter(
            maintanence_type__service_name__iexact=service_name,
            asset_master__model_plant=plant_id,
            is_active=True,
            status=3,
            assigned_at__isnull=False,
            completed_at__isnull=False,
            assigned_at__year=year
        )
        .annotate(
            month=TruncMonth('assigned_at'),
            repair_duration=ExpressionWrapper(
                F('completed_at') - F('assigned_at'),
                output_field=DurationField()
            )
        )
        .values('month')
        .annotate(mttr=Avg('repair_duration'))
        .order_by('month')
    )

    return {
        item['month'].month: format_duration(item['mttr'])
        for item in qs
    }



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




