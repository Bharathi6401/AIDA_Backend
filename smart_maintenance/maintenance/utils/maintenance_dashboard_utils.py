from collections import defaultdict
from datetime import timedelta
from django.db.models import Avg, ExpressionWrapper, DurationField, F
from django.db.models.functions import TruncMonth
from maintenance.models import *

def format_duration(td):
    """Convert timedelta to HH:MM:SS format."""
    if isinstance(td, timedelta):
        total_seconds = int(td.total_seconds())
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return "00:00:00"

def get_mttr_map(service_name, year):
    qs = (
        TaskBoard.objects.filter(
            maintanence_type__service_name__iexact=service_name,
            started_at__isnull=False,
            completed_at__isnull=False,
            completed_at__year=year
        )
        .annotate(
            month=TruncMonth('completed_at'),
            repair_duration=ExpressionWrapper(
                F('completed_at') - F('started_at'),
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

def get_mtbf_map(year):
    breakdown_tasks = (
        TaskBoard.objects.filter(
            maintanence_type__service_name__iexact="breakdown",
            started_at__isnull=False,
            completed_at__isnull=False,
            completed_at__year=year
        )
        .annotate(month=TruncMonth('completed_at'))
        .order_by('asset_master__id', 'started_at')
        .values('month', 'asset_master__id', 'started_at', 'completed_at')
    )

    monthly_tasks = defaultdict(list)
    for task in breakdown_tasks:
        monthly_tasks[task['month'].month].append(task)

    mtbf_map = {}
    for month, tasks in monthly_tasks.items():
        uptimes = []
        for i in range(1, len(tasks)):
            prev = tasks[i - 1]
            curr = tasks[i]
            if prev['asset_master__id'] == curr['asset_master__id']:
                uptime = curr['started_at'] - prev['completed_at']
                if uptime.total_seconds() > 0:
                    uptimes.append(uptime)
        if uptimes:
            avg_uptime = sum(uptimes, timedelta()) / len(uptimes)
            mtbf_map[month] = format_duration(avg_uptime)
        else:
            mtbf_map[month] = "00:00:00"
    return mtbf_map