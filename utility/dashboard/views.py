
from django.db import connection
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
import datetime
from .utility_monitor_rawsql import *
from datetime import date, timedelta

# class PlantReadingSummaryAPIView(APIView):

#     def get(self, request):
#         try:
#             now = timezone.now()

#             # Define time periods
#             today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
#             month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

#             # Last month range
#             last_month_end = month_start
#             if month_start.month == 1:
#                 last_month_start = month_start.replace(year=month_start.year - 1, month=12)
#             else:
#                 last_month_start = month_start.replace(month=month_start.month - 1)

#             # ✅ UPDATED SQL QUERY (clean categories)
#             sql_query = """
#             WITH plant_devices AS (
#                 SELECT DISTINCT
#                     pm.plant_id,
#                     pm.plant_name,
#                     dm.id AS device_id,
#                     dm.current_status_id
#                 FROM plant_mst pm
#                 LEFT JOIN device_mst dm 
#                     ON dm.area_id = pm.plant_id OR dm.line_id = pm.plant_id
#                 WHERE pm.is_active = TRUE
#             ),

#             system_readings AS (
#                 SELECT 
#                     pd.plant_id,

#                     -- TOTAL READINGS
#                     COUNT(CASE WHEN ap.unit IN ('kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh') THEN ar.id END) AS total_energy_readings,
#                     COUNT(CASE WHEN ap.unit IN ('CFM','psi','bar','Pa','kPa','°C','°F','rpm') THEN ar.id END) AS total_air_readings,
#                     COUNT(CASE WHEN ap.unit IN ('m³','m3','M³','M3','L','Liters','kL') THEN ar.id END) AS total_water_readings,
#                     COUNT(CASE WHEN ap.unit IN ('L','Liters','mL','ml','kL') THEN ar.id END) AS total_diesel_readings,
#                     COUNT(CASE WHEN ap.unit IN ('Nm³','Nm3','Sm³','Sm3','m³','m3') THEN ar.id END) AS total_gas_readings,
#                     COUNT(CASE WHEN ap.unit NOT IN (
#                         'kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh',
#                         'CFM','psi','bar','Pa','kPa','°C','°F','rpm',
#                         'm³','m3','M³','M3','L','Liters','mL','ml','kL',
#                         'Nm³','Nm3','Sm³','Sm3'
#                     ) THEN ar.id END) AS total_other_readings,

#                     -- TODAY'S READINGS
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh') THEN ar.id END) AS today_energy_readings,
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('CFM','psi','bar','Pa','kPa','°C','°F','rpm') THEN ar.id END) AS today_air_readings,
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('m³','m3','M³','M3','L','Liters','kL') THEN ar.id END) AS today_water_readings,
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('L','Liters','mL','ml','kL') THEN ar.id END) AS today_diesel_readings,
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('Nm³','Nm3','Sm³','Sm3','m³','m3') THEN ar.id END) AS today_gas_readings,
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit NOT IN (
#                         'kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh',
#                         'CFM','psi','bar','Pa','kPa','°C','°F','rpm',
#                         'm³','m3','M³','M3','L','Liters','mL','ml','kL',
#                         'Nm³','Nm3','Sm³','Sm3'
#                     ) THEN ar.id END) AS today_other_readings,

#                     -- THIS MONTH'S READINGS
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh') THEN ar.id END) AS month_energy_readings,
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('CFM','psi','bar','Pa','kPa','°C','°F','rpm') THEN ar.id END) AS month_air_readings,
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('m³','m3','M³','M3','L','Liters','kL') THEN ar.id END) AS month_water_readings,
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('L','Liters','mL','ml','kL') THEN ar.id END) AS month_diesel_readings,
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('Nm³','Nm3','Sm³','Sm3','m³','m3') THEN ar.id END) AS month_gas_readings,
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit NOT IN (
#                         'kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh',
#                         'CFM','psi','bar','Pa','kPa','°C','°F','rpm',
#                         'm³','m3','M³','M3','L','Liters','mL','ml','kL',
#                         'Nm³','Nm3','Sm³','Sm3'
#                     ) THEN ar.id END) AS month_other_readings,

#                     -- LAST MONTH'S READINGS
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ar.timestamp < %s AND ap.unit IN ('kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh') THEN ar.id END) AS last_month_energy_readings,
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ar.timestamp < %s AND ap.unit IN ('CFM','psi','bar','Pa','kPa','°C','°F','rpm') THEN ar.id END) AS last_month_air_readings,
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ar.timestamp < %s AND ap.unit IN ('m³','m3','M³','M3','L','Liters','kL') THEN ar.id END) AS last_month_water_readings,
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ar.timestamp < %s AND ap.unit IN ('L','Liters','mL','ml','kL') THEN ar.id END) AS last_month_diesel_readings,
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ar.timestamp < %s AND ap.unit IN ('Nm³','Nm3','Sm³','Sm3','m³','m3') THEN ar.id END) AS last_month_gas_readings,
#                     COUNT(CASE WHEN ar.timestamp >= %s AND ar.timestamp < %s AND ap.unit NOT IN (
#                         'kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh',
#                         'CFM','psi','bar','Pa','kPa','°C','°F','rpm',
#                         'm³','m3','M³','M3','L','Liters','mL','ml','kL',
#                         'Nm³','Nm3','Sm³','Sm3'
#                     ) THEN ar.id END) AS last_month_other_readings,

#                     MAX(ar.timestamp) AS last_reading_time

#                 FROM plant_devices pd
#                 LEFT JOIN device_parameter_mst dpm ON dpm.device_id = pd.device_id
#                 LEFT JOIN asset_parameter ap ON ap.id = dpm.parameter_id
#                 LEFT JOIN asset_reading ar ON ar.device_parameter_id = dpm.id
#                 GROUP BY pd.plant_id
#             ),

#             running_devices AS (
#                 SELECT 
#                     pd.plant_id,
#                     COUNT(pd.device_id) AS running_devices
#                 FROM plant_devices pd
#                 WHERE pd.current_status_id = 1
#                 GROUP BY pd.plant_id
#             )

#             SELECT 
#                 pm.plant_id,
#                 pm.plant_name,
#                 COALESCE(sr.total_energy_readings, 0) AS total_energy_readings,
#                 COALESCE(sr.total_air_readings, 0) AS total_air_readings,
#                 COALESCE(sr.total_water_readings, 0) AS total_water_readings,
#                 COALESCE(sr.total_diesel_readings, 0) AS total_diesel_readings,
#                 COALESCE(sr.total_gas_readings, 0) AS total_gas_readings,
#                 COALESCE(sr.total_other_readings, 0) AS total_other_readings,

#                 COALESCE(sr.today_energy_readings, 0) AS today_energy_readings,
#                 COALESCE(sr.today_air_readings, 0) AS today_air_readings,
#                 COALESCE(sr.today_water_readings, 0) AS today_water_readings,
#                 COALESCE(sr.today_diesel_readings, 0) AS today_diesel_readings,
#                 COALESCE(sr.today_gas_readings, 0) AS today_gas_readings,
#                 COALESCE(sr.today_other_readings, 0) AS today_other_readings,

#                 COALESCE(sr.month_energy_readings, 0) AS month_energy_readings,
#                 COALESCE(sr.month_air_readings, 0) AS month_air_readings,
#                 COALESCE(sr.month_water_readings, 0) AS month_water_readings,
#                 COALESCE(sr.month_diesel_readings, 0) AS month_diesel_readings,
#                 COALESCE(sr.month_gas_readings, 0) AS month_gas_readings,
#                 COALESCE(sr.month_other_readings, 0) AS month_other_readings,

#                 COALESCE(sr.last_month_energy_readings, 0) AS last_month_energy_readings,
#                 COALESCE(sr.last_month_air_readings, 0) AS last_month_air_readings,
#                 COALESCE(sr.last_month_water_readings, 0) AS last_month_water_readings,
#                 COALESCE(sr.last_month_diesel_readings, 0) AS last_month_diesel_readings,
#                 COALESCE(sr.last_month_gas_readings, 0) AS last_month_gas_readings,
#                 COALESCE(sr.last_month_other_readings, 0) AS last_month_other_readings,

#                 COALESCE(sr.last_reading_time, NULL) AS last_reading_time,
#                 COALESCE(rd.running_devices, 0) AS running_devices

#             FROM plant_mst pm
#             LEFT JOIN system_readings sr ON pm.plant_id = sr.plant_id
#             LEFT JOIN running_devices rd ON pm.plant_id = rd.plant_id
#             WHERE pm.is_active = TRUE
#             ORDER BY pm.plant_id;
#             """

#             # Parameters order (6 for today, 6 for month, 12 for last month)
#             params = (
#                 [today_start] * 6 +
#                 [month_start] * 6 +
#                 [last_month_start, last_month_end] * 6
#             )

#             with connection.cursor() as cursor:
#                 cursor.execute(sql_query, params)
#                 columns = [col[0] for col in cursor.description]
#                 results = [dict(zip(columns, row)) for row in cursor.fetchall()]

#             return Response({
#                 "status": "success",
#                 "timestamp": now.isoformat(),
#                 "plants": results
#             }, status=status.HTTP_200_OK)

#         except Exception as e:
#             import traceback
#             print("Error:", traceback.format_exc())
#             return Response({
#                 "status": "error",
#                 "message": str(e),
#                 "timestamp": timezone.now().isoformat()
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# class PlantMachineStatusFilterAPIView(APIView):
#     def post(self, request):
#         try:
#             plant_data = request.data.get("Plant", [])
#             plant_ids = [p.get("id") for p in plant_data if p.get("id")]

#             data = get_plant_status_summary(plant_ids)

#             return Response({
#                 "status": "success",
#                 **data
#             }, status=status.HTTP_200_OK)

#         except Exception as e:
#             return Response({
#                 "status": "error",
#                 "message": str(e)
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class PlantReadingSummaryAPIView(APIView):
    CATEGORY_IDS = [2, 4]

    def get(self, request, *args, **kwargs):
        query = """
            SELECT
                mm.id AS machine_id,
                mm.machine_name,
                mm.model_plant AS plant_id,
                pm.plant_name,
                ap.id AS parameter_id,
                ap.name AS parameter_name,
                ap.unit AS parameter_unit,
                ar.value,
                ar.timestamp
            FROM public.asset_reading ar
            JOIN public.device_parameter_mst dpm ON ar.device_parameter_id = dpm.id
            JOIN public.device_mst dm ON dpm.device_id = dm.id
            JOIN public.asset_parameter ap ON dpm.parameter_id = ap.id
            JOIN public.model_master mm ON dm.asset_id = mm.id
            JOIN public.plant_mst pm ON mm.model_plant = pm.plant_id
            WHERE mm.asset_category_id IN %s;
        """

        with connection.cursor() as cursor:
            cursor.execute(query, [tuple(self.CATEGORY_IDS)])
            rows = cursor.fetchall()
            cols = [col[0] for col in cursor.description]

        # Convert to dict rows
        readings = [dict(zip(cols, r)) for r in rows]

        # -------------------------
        # Running device count query
        # -------------------------
        RUNNING_STATUS_ID = 1 # Running status ID
        # status_query = """
        #     SELECT
        #         mm.machine_name,
        #         COUNT(*) AS running_device_count
        #     FROM public.device_mst dm
        #     JOIN public.model_master mm ON dm.asset_id = mm.id
        #     JOIN public.asset_status ast ON dm.current_status_id = ast.id
        #     WHERE mm.asset_category_id IN %s AND ast.id = 'running'
        #     GROUP BY mm.machine_name;
        # """
        status_query = """
            SELECT
                mm.machine_name,
                COUNT(*) AS running_device_count
            FROM public.device_mst dm
            JOIN public.model_master mm ON dm.asset_id = mm.id
            WHERE mm.asset_category_id IN %s AND dm.current_status_id = %s
            GROUP BY mm.machine_name;
        """
        with connection.cursor() as cursor:
            cursor.execute(status_query, [tuple(self.CATEGORY_IDS),RUNNING_STATUS_ID])
            running_status = {r[0]: r[1] for r in cursor.fetchall()}

        # -------------------------
        # Build response structure
        # -------------------------
        plants_data = {}

        from datetime import date
        today = date.today()
        first_day_this_month = today.replace(day=1)
        last_month = (first_day_this_month.replace(day=1) - timedelta(days=1))
        first_day_last_month = last_month.replace(day=1)

        for row in readings:
            plant_id = row["plant_id"]
            machine_id = row["machine_id"]
            parameter_id = row["parameter_id"]

            timestamp = row["timestamp"]
            value = row["value"]

            # -------------------------
            # Create plant entry
            # -------------------------
            if plant_id not in plants_data:
                plants_data[plant_id] = {
                    "plant_id": plant_id,
                    "plant_name": row["plant_name"],
                    "machines": {}
                }

            plant = plants_data[plant_id]

            # -------------------------
            # Create machine entry
            # -------------------------
            if machine_id not in plant["machines"]:
                plant["machines"][machine_id] = {
                    "machine_id": machine_id,
                    "machine_name": row["machine_name"],
                    "running_device_count": running_status.get(row["machine_name"], 0),
                    "machine_totals": {"today": 0, "this_month": 0, "last_month": 0},
                    "parameters": {}
                }

            machine = plant["machines"][machine_id]

            # -------------------------
            # Aggregate parameters
            # -------------------------
            if parameter_id not in machine["parameters"]:
                machine["parameters"][parameter_id] = {
                    "parameter_id": parameter_id,
                    "parameter_name": row["parameter_name"],
                    "unit": row["parameter_unit"],
                    "today": 0,
                    "this_month": 0,
                    "last_month": 0,
                }

            param = machine["parameters"][parameter_id]

            # -------------------------
            # Date-based aggregation
            # -------------------------
            if timestamp.date() == today:
                param["today"] += value
                machine["machine_totals"]["today"] += value

            if timestamp.date() >= first_day_this_month:
                param["this_month"] += value
                machine["machine_totals"]["this_month"] += value

            if first_day_last_month <= timestamp.date() <= last_month:
                param["last_month"] += value
                machine["machine_totals"]["last_month"] += value

        # -------------------------
        # Final response generation
        # -------------------------
        response_data = {
            "plants": [
                {
                    "plant_id": pid,
                    "plant_name": pdata["plant_name"],
                    "machines": [
                        {
                            "machine_id": m["machine_id"],
                            "machine_name": m["machine_name"],
                            "running_device_count": m["running_device_count"],
                            "machine_totals": m["machine_totals"],
                            "parameters": list(m["parameters"].values()),
                        }
                        for m in pdata["machines"].values()
                    ],
                }
                    for pid, pdata in sorted(plants_data.items(), key=lambda x: x[0])  # SORT BY plant_id

            ]
        }
        return Response(response_data)







class PlantMachineStatusFilterAPIView(APIView):
    CATEGORY_IDS = [2, 4]
    def post(self, request):
        try:
            plant_data = request.data.get("Plant", [])
            plant_ids = [p.get("id") for p in plant_data if p.get("id")]

            data = get_plant_status_summary(plant_ids=plant_ids, category_ids=self.CATEGORY_IDS)

            return Response({
                "status": "success",
                **data
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        

from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view
from rest_framework.views import APIView
from rest_framework.response import Response
import json 
from datetime import datetime, date
from utility.response import *
from .utility_monitor_rawsql import (
    get_all_companies,
    get_company_by_id,
    get_plant_by_id,
    get_plants_by_company,
    get_all_plants,
    get_transformer_assets,
    get_dg_assets,
    get_asset_energy_reading,
    get_daily_energy_consumption,
    get_monthly_energy_consumption,
    get_online_meters_count,
    get_dg_diesel_consumption,
    get_plant_diesel_summary,
    get_compressor_assets,
    get_gas_bank_assets,
    get_asset_parameter_values,
    get_asset_devices,
    get_device_parameters,
    get_parameter_latest_reading,
    get_plant_asset_count,
    get_company_plant_count,
    get_plant_machines_hierarchy,
    get_live_readings_summary,
    get_asset_id_to_device_parameter
)

# Categorization and status determination helpers
def _categorize_machine(machine_name):
    """Categorize machine based on name"""
    
    name_lower = machine_name.lower()
    
    if any(keyword in name_lower for keyword in ['transformer', 'eb', 'switchgear']):
        return 'electrical'
    elif any(keyword in name_lower for keyword in ['dg', 'generator', 'diesel']):
        return 'power_generation'
    elif any(keyword in name_lower for keyword in ['compressor', 'hp', 'lp']):
        return 'compressed_air'
    elif any(keyword in name_lower for keyword in ['energy', 'meter', 'kwh']):
        return 'metering'
    elif any(keyword in name_lower for keyword in ['dryer', 'moisture']):
        return 'air_treatment'
    elif any(keyword in name_lower for keyword in ['gas', 'bank', 'cylinder']):
        return 'gas_system'
    else:
        return 'utility'

# Determine machine status based on device statuses
def _determine_machine_status(machine_id):
    """Determine overall machine status based on device statuses"""
    
    devices = get_asset_devices(machine_id)
    if not devices:
        return 'unknown'
    
    statuses = [device['status_name'].lower() for device in devices]
    
    if any('running' in status or 'active' in status for status in statuses):
        return 'running'
    elif any('maintenance' in status for status in statuses):
        return 'maintenance'
    elif any('idle' in status for status in statuses):
        return 'idle'
    elif any('stopped' in status or 'fault' in status for status in statuses):
        return 'stopped'
    else:
        return 'unknown'
    
# Calculate age of reading in minutes
def _calculate_reading_age_minutes(timestamp):
    """Calculate age of reading in minutes"""
    
    if not timestamp:
        return 999999
    
    now = datetime.now()
    if isinstance(timestamp, str):
        timestamp = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
    
    age = now - timestamp.replace(tzinfo=None)
    return int(age.total_seconds() / 60)

# Get detailed energy meter tree with power flows
def _get_detailed_energy_tree(plant_id):
    """Get detailed energy meter tree with power flows"""
    
    transformer_assets = get_transformer_assets(plant_id)
    dg_assets = get_dg_assets(plant_id)
    transformers_detailed = []
    
    for asset in transformer_assets:
        power_value = get_asset_energy_reading(asset['id'])
        devices = get_asset_devices(asset['id'])
        
        transformer_detail = {
            'id': asset['id'],
            'name': asset['name'],
            'current_load_kw': power_value,
            'load_display': f"{power_value:.1f} kW",
            'status': asset['status_name'] or 'Running',
            'type': 'transformer',
            'devices_count': len(devices),
            'last_update': datetime.now().isoformat()
        }
        transformers_detailed.append(transformer_detail)
    
    dgs_detailed = []
    for asset in dg_assets:
        power_value = get_asset_energy_reading(asset['id'])
        devices = get_asset_devices(asset['id'])
        
        dg_detail = {
            'id': asset['id'],
            'name': asset['name'],
            'current_generation_kw': power_value,
            'load_display': f"{power_value:.1f} kW",
            'status': asset['status_name'] or 'Standby',
            'type': 'generator',
            'devices_count': len(devices),
            'last_update': datetime.now().isoformat()
        }
        dgs_detailed.append(dg_detail)
    
    return {
        'title': 'Enhanced Energy Meter Tree',
        'total_transformers': len(transformers_detailed),
        'total_generators': len(dgs_detailed),
        'total_grid_load_kw': sum(t['current_load_kw'] for t in transformers_detailed),
        'total_generation_kw': sum(d['current_generation_kw'] for d in dgs_detailed),
        'transformers': transformers_detailed,
        'generators': dgs_detailed
    }
    
# Enhanced Plant Dashboard with full hierarchy
def get_enhanced_plant_dashboard(plant_id):
    """
    Generate comprehensive plant dashboard with detailed hierarchy
    Plant → Machine → Device → Parameters → Data
    """
    
    # Get plant information
    plant = get_plant_by_id(plant_id)
    if not plant:
        return {"error": "Plant not found"}
    
    # Get complete machine hierarchy
    hierarchy_data = get_plant_machines_hierarchy(plant_id)
    live_summary = get_live_readings_summary(plant_id)
    
    # Structure the enhanced response
    machines_detailed = {}
    
    for row in hierarchy_data:
        machine_id = row['machine_id']
        device_id = row['device_id']
        parameter_id = row['parameter_id']
        
        # Initialize machine if not exists
        if machine_id not in machines_detailed:
            machines_detailed[machine_id] = {
                'id': machine_id,
                'name': row['machine_name'],
                'oem': row['oem'],
                'category': _categorize_machine(row['machine_name']),
                'status': _determine_machine_status(machine_id),
                'devices': {},
                'summary': {
                    'total_devices': 0,
                    'active_devices': 0,
                    'total_parameters': 0,
                    'parameters_with_data': 0,
                    'last_reading_time': None
                }
            }
        
        # Initialize device if not exists and device_id is not None
        if device_id and device_id not in machines_detailed[machine_id]['devices']:
            device_status = row['device_status'] or 'Unknown'
            machines_detailed[machine_id]['devices'][device_id] = {
                'id': device_id,
                'name': row['device_name'],
                'tag': row['device_tag'],
                'status': device_status,
                'is_active': device_status.lower() in ['running', 'active', 'online'],
                'parameters': {},
                'summary': {
                    'total_parameters': 0,
                    'parameters_with_recent_data': 0,
                    'last_reading_time': None,
                    'data_quality': 'unknown'
                }
            }
            machines_detailed[machine_id]['summary']['total_devices'] += 1
            if device_status.lower() in ['running', 'active', 'online']:
                machines_detailed[machine_id]['summary']['active_devices'] += 1
        
        # Add parameter if exists
        if device_id and parameter_id and row['device_parameter_id']:
            param_data = {
                'id': parameter_id,
                'name': row['parameter_name'],
                'code': row['parameter_code'],
                'unit': row['parameter_unit'],
                'device_parameter_id': row['device_parameter_id'],
                'latest_reading': None,
                'data_status': 'no_data',
                'trend_info': None
            }
            # Get latest reading for this parameter
            latest_reading = get_parameter_latest_reading(row['device_parameter_id'])
            if latest_reading:
                param_data['latest_reading'] = {
                    'value': latest_reading['value'],
                    'raw_value': latest_reading['raw_value'],
                    'timestamp': latest_reading['timestamp'],
                    'formatted_value': f"{latest_reading['value']} {row['parameter_unit'] or ''}".strip(),
                    'age_minutes': _calculate_reading_age_minutes(latest_reading['timestamp'])
                }
                
                # Determine data status
                age_minutes = param_data['latest_reading']['age_minutes']
                if age_minutes <= 5:
                    param_data['data_status'] = 'live'
                elif age_minutes <= 60:
                    param_data['data_status'] = 'recent'
                elif age_minutes <= 1440:  # 24 hours
                    param_data['data_status'] = 'stale'
                else:
                    param_data['data_status'] = 'old'
                
                # Update device summary
                if param_data['data_status'] in ['live', 'recent']:
                    machines_detailed[machine_id]['devices'][device_id]['summary']['parameters_with_recent_data'] += 1
                
                # Update last reading time
                if not machines_detailed[machine_id]['devices'][device_id]['summary']['last_reading_time'] or \
                   latest_reading['timestamp'] > machines_detailed[machine_id]['devices'][device_id]['summary']['last_reading_time']:
                    machines_detailed[machine_id]['devices'][device_id]['summary']['last_reading_time'] = latest_reading['timestamp']
            
            machines_detailed[machine_id]['devices'][device_id]['parameters'][parameter_id] = param_data
            machines_detailed[machine_id]['devices'][device_id]['summary']['total_parameters'] += 1
            machines_detailed[machine_id]['summary']['total_parameters'] += 1
            
            if param_data['data_status'] in ['live', 'recent']:
                machines_detailed[machine_id]['summary']['parameters_with_data'] += 1
    
    # Calculate data quality for devices
    for machine in machines_detailed.values():
        for device in machine['devices'].values():
            total_params = device['summary']['total_parameters']
            recent_params = device['summary']['parameters_with_recent_data']
            
            if total_params == 0:
                device['summary']['data_quality'] = 'no_parameters'
            elif recent_params == 0:
                device['summary']['data_quality'] = 'no_recent_data'
            elif recent_params / total_params >= 0.8:
                device['summary']['data_quality'] = 'excellent'
            elif recent_params / total_params >= 0.6:
                device['summary']['data_quality'] = 'good'
            elif recent_params / total_params >= 0.3:
                device['summary']['data_quality'] = 'fair'
            else:
                device['summary']['data_quality'] = 'poor'
    
    # Convert nested dicts to lists for final response
    structured_machines = []
    for machine in machines_detailed.values():
        machine_copy = machine.copy()
        machine_copy['devices'] = []
        
        for device in machine['devices'].values():
            device_copy = device.copy()
            device_copy['parameters'] = list(device['parameters'].values())
            machine_copy['devices'].append(device_copy)
        
        structured_machines.append(machine_copy)
    
    # Get additional dashboard data
    today = date.today()
    month_start = today.replace(day=1)
    
    energy_data = {
        'daily_consumption': get_daily_energy_consumption(plant_id, today),
        'monthly_consumption': get_monthly_energy_consumption(plant_id, month_start),
        'online_meters': get_online_meters_count(plant_id),
        'energy_meter_tree': _get_detailed_energy_tree(plant_id)
    }
    
    diesel_data = {
        'daily_consumption': get_plant_diesel_summary(plant_id, today),
        'dg_breakdown': get_dg_diesel_consumption(plant_id, today)
    }
    
    # Final enhanced response
    enhanced_response = {
        'type': 'enhanced_single_plant',
        'plant_info': {
            'id': plant['id'],
            'name': plant['name'],
            # 'company': plant['company_name'],
            # 'company_id': plant['company_id'],
            'total_machines': len(structured_machines),
            'total_devices': sum(m['summary']['total_devices'] for m in structured_machines),
            'active_devices': sum(m['summary']['active_devices'] for m in structured_machines),
            'total_parameters': sum(m['summary']['total_parameters'] for m in structured_machines),
            'parameters_with_data': sum(m['summary']['parameters_with_data'] for m in structured_machines)
        },
        'live_summary': live_summary,
        'energy_system': energy_data,
        'diesel_system': diesel_data,
        'machines': structured_machines,
    }
    return enhanced_response

# Utility Dashboard ViewSet ::
class UtilityDashboardViewSet(viewsets.ViewSet):
    """
    Enhanced Utility Dashboard API following Plant → Machine → Device → Parameters → Data flow
    """
    
    #Todo::
    @action(detail=False, methods=['get'], url_path="company-list")
    def company_list(self, request):
        """Get all companies list"""
        
        try:
            data = get_all_companies()
            return ApiResponse.success('true','type_2',data)
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
    
    @action(detail=False, methods=['get'], url_path="plant-list")
    def plant_list(self, request):
        """Get all plants list"""
        
        try:
            data = get_all_plants()
            return ApiResponse.success('true','type_2',data)
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
    
    @action(detail=False, methods=['get'])
    def dashboard_data(self, request):
        """Get dashboard data with flexible filtering - Original format"""
        
        try:
            plant_id = request.query_params.get('plant_id')
            company_id = request.query_params.get('company_id')
            
            if plant_id:
                return self._get_single_plant_data(plant_id)
            
            elif company_id:#Todo::
                return self._get_company_plants_data(company_id)
            else:
                return self._get_all_plants_data()
                
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
    
    @action(detail=False, methods=['get'], url_path="enhanced-data")
    def enhanced_dashboard_data(self, request):
        """Get enhanced dashboard data with complete hierarchy - NEW ENHANCED ENDPOINT"""
        
        try:
            plant_id = request.query_params.get('plant_id')
            if not plant_id:
                return ApiResponse.validation_error('False', 'plant_id format is required')
            
            enhanced_data = get_enhanced_plant_dashboard(plant_id)
            
            if 'error' in enhanced_data:
                return ApiResponse.not_found_error('False',enhanced_data)
            
            return ApiResponse.success('true','type_2',enhanced_data)
        
        except Exception as e:
           return ApiResponse.exception_error('false',str(e))
    
    @action(detail=False, methods=['get'], url_path="plant-hierarchy")
    def plant_hierarchy(self, request):
        """Get complete Plant -> Machine -> Device -> Parameters hierarchy"""
        
        try:
            plant_id = request.query_params.get('plant_id')
            if not plant_id:
                return ApiResponse.validation_error('False', 'plant_id format is required')
               
            hierarchy_data = get_plant_machines_hierarchy(plant_id)
            live_summary = get_live_readings_summary(plant_id)
            
            # Structure the hierarchy data
            machines = {}
            for row in hierarchy_data:
                machine_id = row['machine_id']
                device_id = row['device_id']
                
                # Initialize machine if not exists
                if machine_id not in machines:
                    machines[machine_id] = {
                        'id': machine_id,
                        'name': row['machine_name'],
                        'oem': row['oem'],
                        'devices': {}
                    }
                
                # Initialize device if not exists and if device_id is not None
                if device_id and device_id not in machines[machine_id]['devices']:
                    machines[machine_id]['devices'][device_id] = {
                        'id': device_id,
                        'name': row['device_name'],
                        'tag': row['device_tag'],
                        'status': row['device_status'],
                        'parameters': {}
                    }
                
                # Add parameter if exists
                if device_id and row['parameter_id']:
                    param_id = row['parameter_id']
                    machines[machine_id]['devices'][device_id]['parameters'][param_id] = {
                        'id': param_id,
                        'name': row['parameter_name'],
                        'code': row['parameter_code'],
                        'unit': row['parameter_unit'],
                        'device_parameter_id': row['device_parameter_id']
                    }
            
            # Convert nested dicts to lists
            structured_machines = []
            for machine in machines.values():
                machine['devices'] = [
                    {**device, 'parameters': list(device['parameters'].values())}
                    for device in machine['devices'].values()
                ]
                structured_machines.append(machine)
            
            plant = get_plant_by_id(plant_id)
            response_data = {
                'plant_info': {
                    'id': plant['id'],
                    'name': plant['name'],
                    # 'company': plant['company_name'],
                    # 'company_id': plant['company_id']
                },
                'live_summary': live_summary,
                'machines': structured_machines
            }
            return ApiResponse.success('true','type_2',response_data)
        
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
    
    # single plant dashboard helpers ::
    def _get_single_plant_data(self, plant_id):
        """Get data for a single plant - Original format"""
        
        plant = get_plant_by_id(plant_id)
        if not plant:
            return ApiResponse.not_found_error('False','plant_id is not found')
          
        dashboard_response = {
            'type': 'single_plant',
            'plant_info': {
                'id': plant['id'],
                'name': plant['name'],
            },
            'data': {
                'energyMeterTree': self._get_energy_meter_tree(plant_id),
                'energy': self._get_energy_summary(plant_id),
                'dieselConsumption': self._get_diesel_consumption(plant_id),
                'dieselSystem': self._get_diesel_system(plant_id),
                'compressors': self._get_compressors_data(plant_id),
                'gasBanks': self._get_gas_banks_data(plant_id),
                'liveReadingsSummary': get_live_readings_summary(plant_id)
            }
        }
        return ApiResponse.success('true','type_2',dashboard_response)
        
    # company plants dashboard helpers ::
    def _get_company_plants_data(self, company_id):
        """Get data for all plants under a company with proper totals"""
        
        company = get_company_by_id(company_id)
        if not company:
            return ApiResponse.not_found_error('False','Company is not found')
          
        plants = get_plants_by_company(company_id)
        if not plants:
            # Return 200 with empty dataset and friendly message
            empty_totals = {
                'total_daily_energy': 0,
                'total_monthly_energy': 0,
                'total_online_meters': 0,
                'total_daily_diesel': 0,
                'total_assets': 0,
                'total_active_devices': 0,
                'total_monitored_parameters': 0
            }
            empty_response = {
                'type': 'company_plants',
                'company_info': {
                    'id': company['id'],
                    'name': company['name'],
                    'description': company.get('description', ''),
                    'plants_count': 0
                },
                'company_totals': empty_totals,
                'plants': []
            }
            return ApiResponse.success('No data available for this company','type_1',empty_response)
            
        plants_data = []
        company_totals = {
            'total_daily_energy': 0,
            'total_monthly_energy': 0,
            'total_online_meters': 0,
            'total_daily_diesel': 0,
            'total_assets': 0,
            'total_active_devices': 0,
            'total_monitored_parameters': 0
        }
        for plant in plants:
            plant_dashboard = {
                'plant_info': {
                    'id': plant['id'],
                    'name': plant['name'],
                    'address': plant['address']
                },
                'data': {
                    'energyMeterTree': self._get_energy_meter_tree(plant['id']),
                    'energy': self._get_energy_summary(plant['id']),
                    'dieselConsumption': self._get_diesel_consumption(plant['id']),
                    'dieselSystem': self._get_diesel_system(plant['id']),
                    'compressors': self._get_compressors_data(plant['id']),
                    'gasBanks': self._get_gas_banks_data(plant['id']),
                    'liveReadingsSummary': get_live_readings_summary(plant['id'])
                }
            }
            plants_data.append(plant_dashboard)
            
            # Accumulate company totals
            today = date.today()
            month_start = today.replace(day=1)
            live_summary = get_live_readings_summary(plant['id'])
            
            company_totals['total_assets'] += get_plant_asset_count(plant['id'])
            company_totals['total_daily_energy'] += get_daily_energy_consumption(plant['id'], today)
            company_totals['total_monthly_energy'] += get_monthly_energy_consumption(plant['id'], month_start)
            company_totals['total_online_meters'] += get_online_meters_count(plant['id'])
            company_totals['total_active_devices'] += live_summary['active_devices']
            company_totals['total_monitored_parameters'] += live_summary['monitored_parameters']
            
            # Calculate daily diesel consumption
            diesel_summary = get_plant_diesel_summary(plant['id'], today)
            company_totals['total_daily_diesel'] += diesel_summary['daily_consumption']
        
        dashboard_response = {
            'type': 'company_plants',
            'company_info': {
                'id': company['id'],
                'name': company['name'],
                'description': company.get('description', ''),
                'plants_count': len(plants_data)
            },
            'company_totals': company_totals,
            'plants': plants_data
        }
        return ApiResponse.success('true','type_2',dashboard_response)
        
    # all plants dashboard helpers ::
    def _get_all_plants_data(self):
        """Get data for all plants across all companies"""
        
        companies = get_all_companies()
        
        if not companies:
            # Return 200 with empty dataset and friendly message
            empty_globals = {
                'total_companies': 0,
                'total_plants': 0,
                'total_assets': 0,
                'total_daily_energy': 0,
                'total_monthly_energy': 0,
                'total_active_devices': 0,
                'total_monitored_parameters': 0
            }
            empty_response = {
                'type': 'all_plants',
                'global_totals': empty_globals,
                'companies': []
            }
            return ApiResponse.success('No data available','type_2',empty_response)
           
        companies_data = []
        global_totals = {
            'total_companies': 0,
            'total_plants': 0,
            'total_assets': 0,
            'total_daily_energy': 0,
            'total_monthly_energy': 0,
            'total_active_devices': 0,
            'total_monitored_parameters': 0
        }
        
        today = date.today()
        month_start = today.replace(day=1)
        
        for company in companies:
            company_plants = get_plants_by_company(company['id'])
            
            if not company_plants:
                continue
            
            plants_data = []
            company_totals = {
                'total_daily_energy': 0,
                'total_monthly_energy': 0,
                'total_assets': 0,
                'total_active_devices': 0,
                'total_monitored_parameters': 0
            }
            
            for plant in company_plants:
                plant_dashboard = {
                    'plant_info': {
                        'id': plant['id'],
                        'name': plant['name'],
                        'address': plant['address']
                    },
                    'data': {
                        'energyMeterTree': self._get_energy_meter_tree(plant['id']),
                        'energy': self._get_energy_summary(plant['id']),
                        'dieselConsumption': self._get_diesel_consumption(plant['id']),
                        'dieselSystem': self._get_diesel_system(plant['id']),
                        'compressors': self._get_compressors_data(plant['id']),
                        'gasBanks': self._get_gas_banks_data(plant['id']),
                        'liveReadingsSummary': get_live_readings_summary(plant['id'])
                    }
                }
                plants_data.append(plant_dashboard)
                
                # Accumulate totals
                asset_count = get_plant_asset_count(plant['id'])
                daily_energy = get_daily_energy_consumption(plant['id'], today)
                monthly_energy = get_monthly_energy_consumption(plant['id'], month_start)
                live_summary = get_live_readings_summary(plant['id'])
                
                company_totals['total_assets'] += asset_count
                company_totals['total_daily_energy'] += daily_energy
                company_totals['total_monthly_energy'] += monthly_energy
                company_totals['total_active_devices'] += live_summary['active_devices']
                company_totals['total_monitored_parameters'] += live_summary['monitored_parameters']
                
                global_totals['total_assets'] += asset_count
                global_totals['total_daily_energy'] += daily_energy
                global_totals['total_monthly_energy'] += monthly_energy
                global_totals['total_active_devices'] += live_summary['active_devices']
                global_totals['total_monitored_parameters'] += live_summary['monitored_parameters']
            
            company_data = {
                'company_info': {
                    'id': company['id'],
                    'name': company['name'],
                    'description': company.get('description', ''),
                    'plants_count': len(plants_data)
                },
                'company_totals': company_totals,
                'plants': plants_data
            }
            companies_data.append(company_data)
            
            global_totals['total_companies'] += 1
            global_totals['total_plants'] += len(plants_data)
        
        dashboard_response = {
            'type': 'all_plants',
            'global_totals': global_totals,
            'companies': companies_data
        }
        return ApiResponse.success('true','type_2',dashboard_response)
    
    # energy and utility system helpers ::
    def _get_energy_meter_tree(self, plant_id):
        """Get energy meter tree with proper load display"""
        transformer_assets = get_transformer_assets(plant_id)
        dg_assets = get_dg_assets(plant_id)
        
        transformers = []
        for asset in transformer_assets:
            # For transformers: show current power load (kW)
            power_value = get_asset_energy_reading(asset['id'])
            status = asset['status_name'] if asset['status_name'] else "Running"
            
            transformers.append({
                'id': asset['id'],
                'name': asset['name'],
                'load': f"{power_value:.0f} kW",
                'status': status,
                'type': 'transformer'
            })
        
        dgs = []
        for asset in dg_assets:
            # For DGs: show current generation (kW)
            power_value = get_asset_energy_reading(asset['id'])
            status = asset['status_name'] if asset['status_name'] else "Standby"
            
            dgs.append({
                'id': asset['id'],
                'name': asset['name'],
                'load': f"{power_value:.0f} kW",
                'status': status,
                'type': 'generator'
            })
        
        return {
            'title': 'Energy Meter Tree diagram',
            'transformers': transformers,
            'dgs': dgs
        }
    
    # Energy summary with calculations
    def _get_energy_summary(self, plant_id):
        """Get energy consumption summary with proper calculations"""
        today = date.today()
        month_start = today.replace(day=1)
        
        daily_energy = get_daily_energy_consumption(plant_id, today)
        monthly_energy = get_monthly_energy_consumption(plant_id, month_start)
        online_meters = get_online_meters_count(plant_id)
        
        # Calculate daily energy from current power readings if no consumption data
        if daily_energy == 0:
            transformer_assets = get_transformer_assets(plant_id)
            total_current_power = sum([get_asset_energy_reading(asset['id']) for asset in transformer_assets])
            # If no transformer power available, include DG power as well
            if total_current_power == 0:
                dg_assets = get_dg_assets(plant_id)
                total_current_power = sum([get_asset_energy_reading(asset['id']) for asset in dg_assets])
            # Estimate daily consumption: current_power * 24 hours * load_factor(0.6)
            daily_energy = total_current_power * 24 * 0.6
        
        return {
            'day': f"{daily_energy:.0f} kWh",
            'month': f"{monthly_energy:,.0f} kWh",
            'online': f"{online_meters}",
            'daily_value': daily_energy,
            'monthly_value': monthly_energy,
            'online_value': online_meters
        }
    
    # Diesel consumption with calculations
    def _get_diesel_consumption(self, plant_id):
        """Get DG diesel consumption with proper calculations"""
        today = date.today()
        dg_consumptions = get_dg_diesel_consumption(plant_id, today)
        
        consumption_data = {
            'dg1': '0.00L',
            'dg2': '0.00L', 
            'dg3': '0.00L',
            'rnd': '0.00L'
        }
        
        for dg in dg_consumptions:
            dg_name = dg['dg_name'].lower()
            consumption = dg['consumption']
            
            # Calculate consumption based on power generation if not directly available
            if consumption <= 0:
                # Get DG power output
                dg_assets = get_dg_assets(plant_id)
                for asset in dg_assets:
                    if dg_name in asset['name'].lower():
                        power_kw = get_asset_energy_reading(asset['id'])
                        # Diesel consumption rate: ~0.25 L/kWh for typical DG
                        consumption = power_kw * 0.25
                        break
            
            if 'dg1' in dg_name or dg['dg_name'].endswith('1'):
                consumption_data['dg1'] = f"{consumption:.2f}L"
            elif 'dg2' in dg_name or dg['dg_name'].endswith('2'):
                consumption_data['dg2'] = f"{consumption:.2f}L"
            elif 'dg3' in dg_name or dg['dg_name'].endswith('3'):
                consumption_data['dg3'] = f"{consumption:.2f}L"
            elif any(keyword in dg_name for keyword in ['r&d', 'rnd', 'research']):
                consumption_data['rnd'] = f"{consumption:.2f}L"
        
        return consumption_data
    
    # deisel system summary
    def _get_diesel_system(self, plant_id):
        """Get diesel system summary"""
        today = date.today()
        diesel_summary = get_plant_diesel_summary(plant_id, today)
        
        return {
            'dailyConsumption': f"{diesel_summary['daily_consumption']:.2f}L",
            'inletTotalCons': f"{diesel_summary['inlet_consumption']:.2f}L", 
            'outletTotalCons': f"{diesel_summary['outlet_consumption']:.2f}L",
            'daily_value': diesel_summary['daily_consumption'],
            'inlet_value': diesel_summary['inlet_consumption'],
            'outlet_value': diesel_summary['outlet_consumption']
        }
    
    # Compressors and Dryers with enhanced calculations
    def _get_compressors_data(self, plant_id):
        """Get compressor and dryer data with enhanced calculations"""
        compressor_assets = get_compressor_assets(plant_id)
        
        compressors_data = []
        seen_asset_ids = set()
        seen_asset_names = set()
        
        for asset in compressor_assets:
            # Deduplicate by unique asset id to avoid repeated entries
            asset_id = asset.get('id')
            asset_name_key = (asset.get('name') or '').strip().lower()
            if asset_id in seen_asset_ids or asset_name_key in seen_asset_names:
                continue
            seen_asset_ids.add(asset_id)
            if asset_name_key:
                seen_asset_names.add(asset_name_key)
            asset_data = {
                'id': asset['id'],
                'name': asset['name'],
                'status': asset['status_name'] if asset['status_name'] else 'Running',
                'type': 'hp_compressor' if 'hp' in asset['name'].lower() or 'high' in asset['name'].lower() 
                        else 'lp_compressor' if 'lp' in asset['name'].lower() or 'low' in asset['name'].lower()
                        else 'dryer' if 'dryer' in asset['name'].lower()
                        else 'compressor'
            }
            
            # Get parameter values for the asset
            parameter_values = get_asset_parameter_values(asset['id'])
            
            if asset_data['type'] in ['hp_compressor', 'lp_compressor', 'compressor']:
                self._add_compressor_parameters(parameter_values, asset_data)
                self._calculate_compressor_performance(parameter_values, asset_data)
            elif asset_data['type'] == 'dryer':
                self._add_dryer_parameters(parameter_values, asset_data)
                self._calculate_dryer_performance(parameter_values, asset_data)
            
            compressors_data.append(asset_data)
        
        return compressors_data
    
    # Gas Banks with enhanced calculations
    def _get_gas_banks_data(self, plant_id):
        """Get gas bank data - New function for gas systems"""
        gas_bank_assets = get_gas_bank_assets(plant_id)
        
        gas_banks_data = []
        seen_asset_ids = set()
        
        for asset in gas_bank_assets:
            asset_id = asset.get('id')
            if asset_id in seen_asset_ids:
                continue
            seen_asset_ids.add(asset_id)

            asset_data = {
                'id': asset['id'],
                'name': asset['name'],
                'status': asset['status_name'] if asset['status_name'] else 'Operating',
                'type': 'gas_bank'
            }
            
            # Get parameter values for the asset
            parameter_values = get_asset_parameter_values(asset['id'])
            self._add_gas_bank_parameters(parameter_values, asset_data)
            self._calculate_gas_bank_performance(parameter_values, asset_data)
            
            gas_banks_data.append(asset_data)
        
        return gas_banks_data
    
    # add compressor parameters
    def _add_compressor_parameters(self, parameter_values, asset_data):
        """Add compressor-specific parameters"""
        param_dict = {self._normalize_param_key(param['parameter_name']): param 
                     for param in parameter_values}
        
        # Air Temperature
        temp_keys = ['air_temperature', 'temperature', 'temp', 'airtemp', 'air_temp']
        for key in temp_keys:
            if key in param_dict:
                asset_data['airTemp'] = f"{param_dict[key]['value']:.1f}°C"
                break
        
        # Running Hours  
        hours_keys = ['running_hours', 'runtime', 'hours', 'operating_hours', 'run_hours']
        for key in hours_keys:
            if key in param_dict:
                asset_data['runningHours'] = f"{param_dict[key]['value']:.1f} h"
                break
        
        # CFM (Cubic Feet per Minute)
        cfm_keys = ['cfm', 'flow_rate', 'air_flow', 'flow', 'airflow', 'air_flow_rate']
        for key in cfm_keys:
            if key in param_dict:
                asset_data['cfm'] = f"{param_dict[key]['value']:.0f} CFM"
                break
        
        # Air Pressure
        pressure_keys = ['air_pressure', 'pressure', 'bar_pressure', 'airpressure', 'outlet_pressure']
        for key in pressure_keys:
            if key in param_dict:
                unit = param_dict[key]['unit'] or 'bar'
                asset_data['airPressure'] = f"{param_dict[key]['value']:.1f} {unit}"
                break
        
        # Power consumption
        power_keys = ['power', 'power_consumption', 'kw', 'energy_consumption']
        for key in power_keys:
            if key in param_dict:
                unit = param_dict[key]['unit'] or 'kW'
                asset_data['powerConsumption'] = f"{param_dict[key]['value']:.2f} {unit}"
                break
    
    # add dryer parameters
    def _add_dryer_parameters(self, parameter_values, asset_data):
        """Add dryer-specific parameters"""
        param_dict = {self._normalize_param_key(param['parameter_name']): param 
                     for param in parameter_values}
        
        # Dew Point
        dew_keys = ['dew_point', 'dewpoint', 'dew', 'moisture', 'humidity']
        for key in dew_keys:
            if key in param_dict:
                asset_data['dewPoint'] = f"{param_dict[key]['value']:.1f}°C"
                break
        
        # Air Pressure Outlet
        outlet_keys = ['air_pressure_outlet', 'outlet_pressure', 'pressure_outlet', 
                      'airpressureoutlet', 'exit_pressure']
        for key in outlet_keys:
            if key in param_dict:
                unit = param_dict[key]['unit'] or 'bar'
                asset_data['airPressureOutlet'] = f"{param_dict[key]['value']:.1f} {unit}"
                break
        
        # Air Pressure Inlet  
        inlet_keys = ['air_pressure_inlet', 'inlet_pressure', 'pressure_inlet', 
                     'airpressureinlet', 'entry_pressure']
        for key in inlet_keys:
            if key in param_dict:
                unit = param_dict[key]['unit'] or 'bar'
                asset_data['airPressureInlet'] = f"{param_dict[key]['value']:.1f} {unit}"
                break
        
        # CFM
        cfm_keys = ['cfm', 'flow_rate', 'air_flow', 'flow', 'airflow']
        for key in cfm_keys:
            if key in param_dict:
                asset_data['cfm'] = f"{param_dict[key]['value']:.0f} CFM"
                break
        
        # Temperature
        temp_keys = ['temperature', 'air_temperature', 'temp', 'dryer_temp']
        for key in temp_keys:
            if key in param_dict:
                asset_data['temperature'] = f"{param_dict[key]['value']:.1f}°C"
                break

    # add gas bank parameters
    def _add_gas_bank_parameters(self, parameter_values, asset_data):
        """Add gas bank specific parameters"""
        param_dict = {self._normalize_param_key(param['parameter_name']): param 
                     for param in parameter_values}
        
        # Gas Pressure - Inlet
        inlet_pressure_keys = ['inlet_pressure', 'gas_pressure_inlet', 'pressure_inlet', 
                              'input_pressure', 'supply_pressure']
        for key in inlet_pressure_keys:
            if key in param_dict:
                unit = param_dict[key]['unit'] or 'bar'
                asset_data['inletPressure'] = f"{param_dict[key]['value']:.2f} {unit}"
                break
        
        # Gas Pressure - Outlet
        outlet_pressure_keys = ['outlet_pressure', 'gas_pressure_outlet', 'pressure_outlet',
                               'output_pressure', 'delivery_pressure']
        for key in outlet_pressure_keys:
            if key in param_dict:
                unit = param_dict[key]['unit'] or 'bar'
                asset_data['outletPressure'] = f"{param_dict[key]['value']:.2f} {unit}"
                break
        
        # Flow Rate
        flow_keys = ['flow_rate', 'gas_flow', 'flow', 'volume_flow', 'scfm', 'nm3_hr']
        for key in flow_keys:
            if key in param_dict:
                unit = param_dict[key]['unit'] or 'SCFM'
                asset_data['flowRate'] = f"{param_dict[key]['value']:.1f} {unit}"
                break
        
        # Gas Temperature
        temp_keys = ['gas_temperature', 'temperature', 'temp']
        for key in temp_keys:
            if key in param_dict:
                asset_data['gasTemperature'] = f"{param_dict[key]['value']:.1f}°C"
                break
        
        # Tank Volume / Level
        volume_keys = ['tank_volume', 'gas_volume', 'volume', 'level', 'tank_level']
        for key in volume_keys:
            if key in param_dict:
                unit = param_dict[key]['unit'] or 'm³'
                asset_data['tankVolume'] = f"{param_dict[key]['value']:.1f} {unit}"
                break
        
        # Valve Position
        valve_keys = ['valve_position', 'valve_status', 'valve', 'valve_opening']
        for key in valve_keys:
            if key in param_dict:
                value = param_dict[key]['value']
                if isinstance(value, (int, float)):
                    asset_data['valvePosition'] = f"{value:.0f}%"
                else:
                    asset_data['valvePosition'] = str(value)
                break

    # calculations for performance metrics
    def _calculate_compressor_performance(self, parameter_values, asset_data):
        """Calculate compressor performance metrics"""
        param_dict = {self._normalize_param_key(param['parameter_name']): param 
                     for param in parameter_values}
        
        # Extract values for calculations
        power_kw = None
        cfm = None
        pressure_bar = None
        temperature_c = None
        
        # Find power consumption
        power_keys = ['power', 'power_consumption', 'kw', 'energy_consumption']
        for key in power_keys:
            if key in param_dict:
                power_kw = param_dict[key]['value']
                break
        
        # Find CFM
        cfm_keys = ['cfm', 'flow_rate', 'air_flow', 'airflow']
        for key in cfm_keys:
            if key in param_dict:
                cfm = param_dict[key]['value']
                break
        
        # Find pressure
        pressure_keys = ['air_pressure', 'pressure', 'outlet_pressure']
        for key in pressure_keys:
            if key in param_dict:
                pressure_bar = param_dict[key]['value']
                break
        
        # Find temperature
        temp_keys = ['air_temperature', 'temperature', 'temp']
        for key in temp_keys:
            if key in param_dict:
                temperature_c = param_dict[key]['value']
                break
        
        # Calculate performance metrics
        if power_kw and cfm and cfm > 0:
            # Specific power consumption (kW per CFM)
            specific_power = power_kw / cfm
            asset_data['specificPower'] = f"{specific_power:.3f} kW/CFM"
            
            # Energy efficiency rating
            if specific_power <= 0.15:
                efficiency_rating = "Excellent"
            elif specific_power <= 0.25:
                efficiency_rating = "Good"
            elif specific_power <= 0.35:
                efficiency_rating = "Average"
            else:
                efficiency_rating = "Poor"
            
            asset_data['efficiencyRating'] = efficiency_rating
        
        # Temperature analysis
        if temperature_c:
            if temperature_c > 50:
                asset_data['temperatureStatus'] = "High"
            elif temperature_c > 40:
                asset_data['temperatureStatus'] = "Elevated"
            else:
                asset_data['temperatureStatus'] = "Normal"

    # calculations for dryer performance metrics
    def _calculate_dryer_performance(self, parameter_values, asset_data):
        """Calculate dryer performance metrics"""
        param_dict = {self._normalize_param_key(param['parameter_name']): param 
                     for param in parameter_values}
        
        # Extract values
        inlet_pressure = None
        outlet_pressure = None
        dew_point = None
        
        # Find pressures
        inlet_keys = ['air_pressure_inlet', 'inlet_pressure', 'pressure_inlet']
        for key in inlet_keys:
            if key in param_dict:
                inlet_pressure = param_dict[key]['value']
                break
        
        outlet_keys = ['air_pressure_outlet', 'outlet_pressure', 'pressure_outlet']
        for key in outlet_keys:
            if key in param_dict:
                outlet_pressure = param_dict[key]['value']
                break
        
        # Find dew point
        dew_keys = ['dew_point', 'dewpoint', 'dew']
        for key in dew_keys:
            if key in param_dict:
                dew_point = param_dict[key]['value']
                break
        
        # Calculate pressure drop
        if inlet_pressure and outlet_pressure:
            pressure_drop = inlet_pressure - outlet_pressure
            asset_data['pressureDrop'] = f"{pressure_drop:.2f} bar"
            
            # Pressure efficiency (lower drop is better)
            if pressure_drop <= 0.1:
                pressure_efficiency = "Excellent"
            elif pressure_drop <= 0.2:
                pressure_efficiency = "Good"
            elif pressure_drop <= 0.3:
                pressure_efficiency = "Average"
            else:
                pressure_efficiency = "Poor"
            
            asset_data['pressureEfficiency'] = pressure_efficiency
        
        # Drying performance analysis
        if dew_point is not None:
            if dew_point <= -40:
                drying_performance = "Excellent (Desiccant)"
            elif dew_point <= -10:
                drying_performance = "Good (Refrigerated)"
            elif dew_point <= 0:
                drying_performance = "Average"
            else:
                drying_performance = "Poor"
            
            asset_data['dryingPerformance'] = drying_performance
            
    # calculations for gas bank performance metrics
    def _calculate_gas_bank_performance(self, parameter_values, asset_data):
        """Calculate gas bank performance metrics"""
        param_dict = {self._normalize_param_key(param['parameter_name']): param 
                     for param in parameter_values}
        
        # Extract values
        inlet_pressure = None
        outlet_pressure = None
        flow_rate = None
        
        # Find pressures
        inlet_keys = ['inlet_pressure', 'gas_pressure_inlet', 'pressure_inlet']
        for key in inlet_keys:
            if key in param_dict:
                inlet_pressure = param_dict[key]['value']
                break
        
        outlet_keys = ['outlet_pressure', 'gas_pressure_outlet', 'pressure_outlet']
        for key in outlet_keys:
            if key in param_dict:
                outlet_pressure = param_dict[key]['value']
                break
        
        # Find flow rate
        flow_keys = ['flow_rate', 'gas_flow', 'flow']
        for key in flow_keys:
            if key in param_dict:
                flow_rate = param_dict[key]['value']
                break
        
        # Calculate pressure regulation efficiency
        if inlet_pressure and outlet_pressure and inlet_pressure > 0:
            pressure_regulation = (outlet_pressure / inlet_pressure) * 100
            asset_data['pressureRegulation'] = f"{pressure_regulation:.1f}%"
            
            if pressure_regulation >= 95:
                regulation_status = "Excellent"
            elif pressure_regulation >= 90:
                regulation_status = "Good"
            elif pressure_regulation >= 85:
                regulation_status = "Fair"
            else:
                regulation_status = "Poor"
            
            asset_data['regulationStatus'] = regulation_status
        
        # Flow capacity analysis
        if flow_rate is not None:
            if flow_rate > 100:
                flow_capacity = "High"
            elif flow_rate > 50:
                flow_capacity = "Medium"
            elif flow_rate > 10:
                flow_capacity = "Low"
            else:
                flow_capacity = "Very Low"
            
            asset_data['flowCapacity'] = flow_capacity

    # Normalize parameter keys
    def _normalize_param_key(self, name):
        """Normalize parameter names: camelCase -> snake_case, lowercased."""
        try:
            text = name or ''
            # Insert underscores before capitals then lower and replace spaces and hyphens
            normalized = ''.join(['_' + c.lower() if c.isupper() else c for c in text]).lstrip('_')
            normalized = normalized.replace(' ', '_').replace('-', '_')
            while '__' in normalized:
                normalized = normalized.replace('__', '_')
            return normalized.lower()
        except Exception:
            return (name or '').lower().replace(' ', '_')

# Plant dashboard standalone endpoint
@api_view(['GET'])
def get_plant_dashboard_data(request):
    """
    Standalone endpoint for single plant dashboard data
    GET /api/plants/dashboard-data/?plant_id={plant_id}
    """
    
    try:
        plant_id = request.query_params.get('plant_id')
        if not plant_id:
            return ApiResponse.validation_error('False', 'plant_id format is required')
          
        plant = get_plant_by_id(plant_id)
        if not plant:
            return ApiResponse.not_found_error('False','plant_id is not found')
           
        viewset = UtilityDashboardViewSet()
        response_data = {
            'type': 'single_plant',
            'plant_info': {
                'id': plant['id'],
                'name': plant['name'],
                # 'company': plant['company_name'],
                # 'company_id': plant['company_id']
            },
            'data': {
                'energyMeterTree': viewset._get_energy_meter_tree(plant_id),
                'energy': viewset._get_energy_summary(plant_id),
                'dieselConsumption': viewset._get_diesel_consumption(plant_id),
                'dieselSystem': viewset._get_diesel_system(plant_id),
                'compressors': viewset._get_compressors_data(plant_id),
                'gasBanks': viewset._get_gas_banks_data(plant_id),
                'liveReadingsSummary': get_live_readings_summary(plant_id)
            }
        }
        return ApiResponse.success('true','type_2',response_data) 
    except Exception as e:
        return ApiResponse.exception_error('false',str(e))

# Endpoint to get latest parameter values for an asset with calculations
@api_view(['GET'])
def get_asset_latest_values(request):
    """
    Get latest parameter values for an asset with calculations
    GET /api/assets/latest-values/?asset_id={asset_id}
    """
    
    try:
        asset_id = request.query_params.get('asset_id')
        if not asset_id:
            return ApiResponse.validation_error('False', 'asset_id format is required')
           
        parameter_values = get_asset_parameter_values(asset_id)
        if not parameter_values:
            return ApiResponse.not_found_error('False','Asset not found or no parameter data available')
    
        formatted_values = []
        calculations = {}
        for param in parameter_values:
            formatted_values.append({
                'parameter': param['parameter_name'],
                'value': param['value'],
                'unit': param['unit'],
                'formatted_value': f"{param['value']} {param['unit']}",
                'timestamp': param['timestamp'],
                'device_name': param['device_name'],
                'status': 'normal'
            })
        
        # Add performance calculations if this is a compressor/dryer
        viewset = UtilityDashboardViewSet()
        param_dict = {viewset._normalize_param_key(param['parameter_name']): param 
                     for param in parameter_values}
        
        # Calculate specific power for compressors
        if any(key in param_dict for key in ['power', 'cfm']):
            power_keys = ['power', 'power_consumption', 'kw']
            cfm_keys = ['cfm', 'flow_rate', 'air_flow']
            
            power_kw = None
            cfm = None
            
            for key in power_keys:
                if key in param_dict:
                    power_kw = param_dict[key]['value']
                    break
            
            for key in cfm_keys:
                if key in param_dict:
                    cfm = param_dict[key]['value']
                    break
            
            if power_kw and cfm and cfm > 0:
                specific_power = power_kw / cfm
                calculations['specificPower'] = {
                    'value': specific_power,
                    'unit': 'kW/CFM',
                    'description': 'Power consumption per unit of air flow'
                }
        
        # Calculate pressure drop for dryers
        if any(key in param_dict for key in ['inlet_pressure', 'outlet_pressure']):
            inlet_keys = ['air_pressure_inlet', 'inlet_pressure', 'pressure_inlet']
            outlet_keys = ['air_pressure_outlet', 'outlet_pressure', 'pressure_outlet']
            
            inlet_pressure = None
            outlet_pressure = None
            
            for key in inlet_keys:
                if key in param_dict:
                    inlet_pressure = param_dict[key]['value']
                    break
            
            for key in outlet_keys:
                if key in param_dict:
                    outlet_pressure = param_dict[key]['value']
                    break
            
            if inlet_pressure and outlet_pressure:
                pressure_drop = inlet_pressure - outlet_pressure
                calculations['pressureDrop'] = {
                    'value': pressure_drop,
                    'unit': 'bar',
                    'description': 'Pressure loss across the dryer'
                }
        response_data = {
            'asset_id': asset_id,
            'parameter_values': formatted_values,
            'calculations': calculations
        }
        return ApiResponse.success('true','type_2',response_data)
    except Exception as e:
        return ApiResponse.exception_error('false',str(e))


# Endpoint to get complete Device -> Parameters hierarchy for an asset
@api_view(['GET'])
def get_asset_devices_hierarchy(request):
    """
    Get complete Device -> Parameters hierarchy for an asset
    GET /api/assets/devices-hierarchy/?asset_id={asset_id}
    """
    
    try:
        asset_id = request.query_params.get('asset_id')
        if not asset_id:
            return ApiResponse.validation_error('False', 'asset_id format is required')
        
        devices = get_asset_devices(asset_id)
        devices_with_parameters = []
        
        for device in devices:
            
            device_parameters = get_device_parameters(device['id'])
            parameters_with_readings = []
            
            for param in device_parameters:
                latest_reading = get_parameter_latest_reading(param['device_parameter_id'])
                
                param_data = {
                    'id': param['id'],
                    'name': param['name'],
                    'code': param['code'],
                    'unit': param['unit'],
                    'device_parameter_id': param['device_parameter_id'],
                    'latest_reading': latest_reading
                }
                parameters_with_readings.append(param_data)
            
            device_data = {
                'id': device['id'],
                'name': device['name'],
                'tag': device['tag'],
                'status': device['status_name'],
                'parameter_count': device['parameter_count'],
                'parameters': parameters_with_readings
            }
            devices_with_parameters.append(device_data)
        
        response_data = {
            'asset_id': asset_id,
            'devices': devices_with_parameters
        }
        return ApiResponse.success('true','type_2',response_data)
    except Exception as e:
        return ApiResponse.exception_error('false',str(e))
    
# Endpoint to get list of all plants with summary info ::
@api_view(['GET'])
def get_plants_list_view(request):
    """
    Get list of all plants for dropdown/selection
    GET /api/plants/list/
    """
    
    try:
        plants = get_all_plants()
        plants_data = []
        
        for plant in plants:
            asset_count = get_plant_asset_count(plant['id'])
            live_summary = get_live_readings_summary(plant['id'])
            
            plants_data.append({
                'id': plant['id'],
                'name': plant['name'],
                # 'company': plant['company_name'],
                # 'company_id': plant['company_id'],
                'asset_count': asset_count,
                'active_devices': live_summary['active_devices'],
                'monitored_parameters': live_summary['monitored_parameters'],
                'latest_reading': live_summary['latest_reading_time']
            })
        return ApiResponse.success('true','type_2',plants_data)
    except Exception as e:
        return ApiResponse.exception_error('false',str(e))

# Endpoint to get list of all companies with plant counts ::#Todo
@api_view(['GET'])
def get_companies_list_view(request):
    """
    Get list of all companies for dropdown/selection
    GET /api/companies/list/
    """
    
    try:
        companies = get_all_companies()
        companies_data = []

        for company in companies:
            plants_count = get_company_plant_count(company['id'])
            companies_data.append({
                'id': company['id'],
                'name': company['name'],
                'description': company.get('description', ''),
                'plants_count': plants_count
            })
        return ApiResponse.success('true','type_2',companies_data)
    except Exception as e:
        return ApiResponse.exception_error('false',str(e))

# Endpoint to get detailed machine information with all devices and parameters ::
@api_view(['GET'])
def get_machine_details(request):
    """
    Get detailed information about a specific machine with all its devices and parameters
    GET /api/machines/details/?machine_id={machine_id}
    """
    
    try:
        machine_id = request.query_params.get('machine_id')
        if not machine_id:
            return ApiResponse.validation_error('False', 'machine_id format is required')
           
        # This would need a new SQL function to get machine details
        # For now, we'll use asset_id as machine_id since they're the same in the current schema
        
        devices = get_asset_devices(machine_id)
        parameter_values = get_asset_parameter_values(machine_id)
        
        # Group parameters by device
        device_parameters = {}
        for param in parameter_values:
            device_name = param.get('device_name', 'Default')
            if device_name not in device_parameters:
                device_parameters[device_name] = []
            device_parameters[device_name].append(param)
        
        machine_data = {
            'machine_id': machine_id,
            'devices_count': len(devices),
            'total_parameters': len(parameter_values),
            'devices': devices,
            'parameters_by_device': device_parameters
        }
        return ApiResponse.success('true','type_2',machine_data)
    except Exception as e:
        return ApiResponse.exception_error('false',str(e))

# Get live data stream for plant/devices 
@api_view(['GET'])
def get_live_data_stream(request):
    """
    Get live streaming data for specified plant/devices
    GET /api/live-data-stream/?plant_id=1&device_ids=1,2,3&limit=100
    """
    
    try:
        plant_id = request.query_params.get('plant_id')
        device_ids = request.query_params.get('device_ids', '')
        limit = int(request.query_params.get('limit', 100))
        
        if not plant_id:
            return ApiResponse.validation_error('False', 'plant_id format is required')
        
        live_summary = get_live_readings_summary(plant_id, hours_back=1) 
        response_data = {
            'plant_id': plant_id,
            'live_summary': live_summary,
            'streaming_data': {
                'message': 'Live streaming data endpoint - implementation needed',
                'suggested_implementation': 'Use WebSocket or Server-Sent Events for real-time data'
            }
        }
        return ApiResponse.success('true','type_2',response_data)
    except Exception as e:
        return ApiResponse.exception_error('false',str(e))

# Enhanced plant dashboard endpoint ::
@api_view(['GET'])
def get_enhanced_plant_data(request):
    """
    NEW ENHANCED ENDPOINT - Comprehensive plant data with detailed hierarchy
    GET /api/plants/enhanced-data/?plant_id={plant_id}
    """
    
    try:
        plant_id = request.query_params.get('plant_id')
        if not plant_id:
            return ApiResponse.validation_error('False', 'plant_id format is required')
           
        enhanced_data = get_enhanced_plant_dashboard(plant_id)
        
        if 'error' in enhanced_data:
            return ApiResponse.not_found_error('False',enhanced_data)
           
        return ApiResponse.success('Enhanced plant dashboard data retrieved successfully','type_2',enhanced_data) 
    except Exception as e:
        return ApiResponse.exception_error('false',str(e))

# Endpoint to get historical readings for a specific device parameter ::
@api_view(['GET'])
def get_parameter_readings_history(request, device_parameter_id):
    """
    Get historical readings for a specific device parameter
    GET /api/device-parameters/{device_parameter_id}/readings/?hours=24&limit=1000
    """
    
    try:
        hours_back = int(request.query_params.get('hours', 24))
        limit = int(request.query_params.get('limit', 1000))
        
        # This would need a new SQL function - placeholder implementation
        readings_data = {
            'device_parameter_id': device_parameter_id,
            'hours_back': hours_back,
            'limit': limit,
            'message': 'Historical readings endpoint - SQL function needed',
            'suggested_query': f"""
                SELECT ar.value, ar.raw_value, ar.timestamp 
                FROM asset_reading ar 
                WHERE ar.device_parameter_id = {device_parameter_id}
                AND ar.timestamp >= NOW() - INTERVAL '{hours_back} hours'
                ORDER BY ar.timestamp DESC 
                LIMIT {limit}
            """
        }
        return ApiResponse.success('true','type_2',readings_data)
    
    except Exception as e:
       return ApiResponse.exception_error('false',str(e))

# Plant energy analysis endpoint ::
@api_view(['GET'])
def get_plant_energy_analysis(request):
    """
    Get comprehensive energy analysis for a plant
    GET /api/plants/energy-analysis/?plant_id={plant_id}
    """
    
    try:
        plant_id = request.query_params.get('plant_id')
        if not plant_id:
            return ApiResponse.validation_error('False', 'plant_id format is required')
        
        plant = get_plant_by_id(plant_id)
        if not plant:
            return ApiResponse.not_found_error('False','plant_id is not found')
        
        today = date.today()
        month_start = today.replace(day=1)
        
        # Get energy data
        daily_energy = get_daily_energy_consumption(plant_id, today)
        monthly_energy = get_monthly_energy_consumption(plant_id, month_start)
        
        # Get transformer and DG data
        transformer_assets = get_transformer_assets(plant_id)
        dg_assets = get_dg_assets(plant_id)
        
        # Calculate current loads
        transformer_loads = []
        total_grid_load = 0
        for asset in transformer_assets:
            load = get_asset_energy_reading(asset['id'])
            transformer_loads.append({
                'id': asset['id'],
                'name': asset['name'],
                'current_load_kw': load,
                'status': asset['status_name']
            })
            total_grid_load += load
        
        dg_loads = []
        total_generation = 0
        for asset in dg_assets:
            generation = get_asset_energy_reading(asset['id'])
            dg_loads.append({
                'id': asset['id'],
                'name': asset['name'],
                'current_generation_kw': generation,
                'status': asset['status_name']
            })
            total_generation += generation
        
        # Calculate energy metrics
        energy_analysis = {
            'plant_info': {
                'id': plant['id'],
                'name': plant['name'],
                # 'company': plant['company_name']
            },
            'current_status': {
                'total_grid_load_kw': total_grid_load,
                'total_dg_generation_kw': total_generation,
                'net_grid_consumption_kw': max(0, total_grid_load - total_generation),
                'energy_mix': {
                    'grid_percentage': (total_grid_load / (total_grid_load + total_generation) * 100) if (total_grid_load + total_generation) > 0 else 0,
                    'dg_percentage': (total_generation / (total_grid_load + total_generation) * 100) if (total_grid_load + total_generation) > 0 else 0
                }
            },
            'consumption_summary': {
                'daily_consumption_kwh': daily_energy,
                'monthly_consumption_kwh': monthly_energy,
                'projected_monthly_kwh': daily_energy * 30 if daily_energy > 0 else monthly_energy,
                'average_hourly_consumption_kw': daily_energy / 24 if daily_energy > 0 else 0
            },
            'transformer_breakdown': transformer_loads,
            'generator_breakdown': dg_loads,
            'efficiency_metrics': {
                'load_factor': (total_grid_load / (len(transformer_assets) * 500)) if len(transformer_assets) > 0 else 0,  # Assuming 500kW avg capacity
                'demand_vs_capacity': f"{(total_grid_load / (len(transformer_assets) * 500) * 100):.1f}%" if len(transformer_assets) > 0 else "N/A"
            },
            'analysis_timestamp': datetime.now().isoformat()
        }
        return ApiResponse.success('true','type_2',energy_analysis)
    
    except Exception as e:
        return ApiResponse.exception_error('false',str(e))

# Asset performance report endpoint ::
@api_view(['GET'])
def get_asset_performance_report(request):
    """
    Get comprehensive performance report for a specific asset
    GET /api/assets/performance-report/?asset_id={asset_id}
    """
    
    try:
        asset_id = request.query_params.get('asset_id')
        if not asset_id:
            return ApiResponse.validation_error('False', 'asset_id format is required')
         
        devices = get_asset_devices(asset_id)
        parameter_values = get_asset_parameter_values(asset_id)
        
        if not devices:
            return ApiResponse.not_found_error('False','Asset is not found')
       
        # Get asset basic info (assuming first device represents the asset)
        asset_info = devices[0] if devices else {}
        
        # Analyze parameters by type
        power_params = []
        temperature_params = []
        pressure_params = []
        flow_params = []
        other_params = []
        
        for param in parameter_values:
            param_name = param['parameter_name'].lower()
            param_unit = (param['unit'] or '').lower()
            
            if 'power' in param_name or 'kw' in param_unit:
                power_params.append(param)
            elif 'temp' in param_name or '°c' in param_unit or 'celsius' in param_unit:
                temperature_params.append(param)
            elif 'pressure' in param_name or 'bar' in param_unit or 'psi' in param_unit:
                pressure_params.append(param)
            elif 'flow' in param_name or 'cfm' in param_unit:
                flow_params.append(param)
            else:
                other_params.append(param)
        
        # Calculate performance metrics
        performance_metrics = {}
        
        # Power efficiency (if applicable)
        if power_params and flow_params:
            power_value = power_params[0]['value'] if power_params else 0
            flow_value = flow_params[0]['value'] if flow_params else 0
            
            if power_value > 0 and flow_value > 0:
                specific_power = power_value / flow_value
                performance_metrics['specific_power'] = {
                    'value': specific_power,
                    'unit': f"{power_params[0]['unit']}/{flow_params[0]['unit']}",
                    'rating': 'excellent' if specific_power < 0.2 else 'good' if specific_power < 0.35 else 'poor'
                }
        
        # Temperature analysis
        if temperature_params:
            avg_temp = sum(p['value'] for p in temperature_params) / len(temperature_params)
            performance_metrics['temperature_status'] = {
                'average_temperature': avg_temp,
                'unit': temperature_params[0]['unit'],
                'status': 'normal' if avg_temp < 50 else 'elevated' if avg_temp < 80 else 'high'
            }
        
        # Operational status
        active_devices = sum(1 for device in devices if device['status_name'].lower() in ['running', 'active'])
        data_freshness = len([p for p in parameter_values if p.get('timestamp')])
        
        performance_report = {
            'asset_id': asset_id,
            'asset_name': asset_info.get('name', 'Unknown Asset'),
            'report_generated': datetime.now().isoformat(),
            'operational_status': {
                'total_devices': len(devices),
                'active_devices': active_devices,
                'device_availability': f"{(active_devices/len(devices)*100):.1f}%" if devices else "0%",
                'data_points': len(parameter_values),
                'parameters_with_data': data_freshness
            },
            'parameter_breakdown': {
                'power_parameters': len(power_params),
                'temperature_parameters': len(temperature_params),
                'pressure_parameters': len(pressure_params),
                'flow_parameters': len(flow_params),
                'other_parameters': len(other_params)
            },
            'performance_metrics': performance_metrics,
            'parameter_details': {
                'power': power_params,
                'temperature': temperature_params,
                'pressure': pressure_params,
                'flow': flow_params,
                'other': other_params
            },
            'devices': devices,
            'recommendations': _generate_asset_recommendations(performance_metrics, parameter_values)
        }
        return ApiResponse.success('true','type_2',performance_report)
    
    except Exception as e:
        return ApiResponse.exception_error('false',str(e))


def _generate_asset_recommendations(performance_metrics, parameter_values):
    """Generate recommendations based on asset performance"""
    
    recommendations = []
    
    # Temperature recommendations
    if 'temperature_status' in performance_metrics:
        temp_status = performance_metrics['temperature_status']['status']
        if temp_status == 'high':
            recommendations.append({
                'type': 'maintenance',
                'priority': 'high',
                'message': 'High operating temperature detected. Check cooling systems and ventilation.'
            })
        elif temp_status == 'elevated':
            recommendations.append({
                'type': 'monitoring',
                'priority': 'medium', 
                'message': 'Elevated temperature levels. Monitor closely and schedule preventive maintenance.'
            })
    
    # Power efficiency recommendations
    if 'specific_power' in performance_metrics:
        rating = performance_metrics['specific_power']['rating']
        if rating == 'poor':
            recommendations.append({
                'type': 'efficiency',
                'priority': 'medium',
                'message': 'Poor power efficiency detected. Consider maintenance or equipment upgrade.'
            })
    
    # Data quality recommendations
    recent_data = len([p for p in parameter_values if p.get('timestamp')])
    total_params = len(parameter_values)
    
    if recent_data < total_params * 0.8:
        recommendations.append({
            'type': 'data_quality',
            'priority': 'medium',
            'message': f'Only {recent_data}/{total_params} parameters have recent data. Check sensor connectivity.'
        })
    
    return recommendations

# Health check endpoint ::
@api_view(["GET"])
def health(request):
    """Health check endpoint"""
    
    response_data = {
        "status": True, 
        "service": "UTILITY_MONITOR", 
        "message": "OK",
        "schema_version": "v2.0",
        "data_flow": "Plant -> Machine -> Device -> Parameters -> Data",
        "enhanced_features": [
            "Complete hierarchy visibility",
            "Real-time data status indicators", 
            "Performance calculations",
            "Data quality metrics",
            "Machine categorization",
            "Enhanced energy analysis"
        ]
    }
    return ApiResponse.success('true','type_2',response_data)
 
# Get Asset level device-parameter map ::
@api_view(['GET'])
def get_asset_device_parameter_map(request):
    """
    Get device -> parameter summary for a specific asset using the new SQL
    GET /api/assets/device-parameter-map/?asset_id={asset_id}
    """
    
    try:
        asset_id = request.query_params.get('asset_id')
        if not asset_id:
            return ApiResponse.validation_error('False', 'asset_id format is required')

        data = get_asset_id_to_device_parameter(asset_id)
        response_data = {
            'asset_id': asset_id,
            'devices': data
        }
        return ApiResponse.success('true','type_2',response_data)
    except Exception as e:
        return ApiResponse.exception_error('false',str(e))

# Get Plant/Company level device-parameter map ::
@api_view(['GET'])
def get_plant_device_parameter_map(request):
    """
    Get device -> parameter summary for all assets in a plant
    GET /api/plants/device-parameter-map/?plant_id={plant_id}
    """
    
    try:
        plant_id = request.query_params.get('plant_id')
        if not plant_id:
            return ApiResponse.validation_error('False', 'plant_id format is required')

        hierarchy_data = get_plant_machines_hierarchy(plant_id)
        asset_ids = []
        seen = set()
        for row in hierarchy_data:
            machine_id = row.get('machine_id')
            if machine_id and machine_id not in seen:
                seen.add(machine_id)
                asset_ids.append(machine_id)

        assets = []
        for asset_id in asset_ids:
            devices = get_asset_id_to_device_parameter(asset_id)
            assets.append({'asset_id': asset_id, 'devices': devices})

        reponse_data = {
            'plant_id': plant_id,
            'asset_count': len(assets),
            'assets': assets
        }
        return ApiResponse.success('true','type_2',reponse_data)
    except Exception as e:
        return ApiResponse.exception_error('false',str(e))

# Get Company level device-parameter map ::#Todo
@api_view(['GET'])
def get_company_device_parameter_map(request):
    """
    Get device -> parameter summary for all assets across a company (grouped by plant)
    GET /api/companies/device-parameter-map/?company_id={company_id}
    """
    
    try:
        company_id = request.query_params.get('company_id')
        if not company_id:
            return ApiResponse.validation_error('False', 'company_id format is required')

        plants = get_plants_by_company(company_id)
        company_plants = []
        for plant in plants:
            plant_id = plant['id']
            hierarchy_data = get_plant_machines_hierarchy(plant_id)
            asset_ids = []
            seen = set()
            for row in hierarchy_data:
                machine_id = row.get('machine_id')
                if machine_id and machine_id not in seen:
                    seen.add(machine_id)
                    asset_ids.append(machine_id)

            assets = []
            for asset_id in asset_ids:
                devices = get_asset_id_to_device_parameter(asset_id)
                assets.append({'asset_id': asset_id, 'devices': devices})

            company_plants.append({
                'plant': {
                    'id': plant['id'],
                    'name': plant['name'],
                    'address': plant.get('address')
                },
                'asset_count': len(assets),
                'assets': assets
            })
        response_data = {
                'company_id': company_id,
                'plants_count': len(company_plants),
                'plants': company_plants
        }
        return ApiResponse.success('true','type_2',response_data)
    except Exception as e:
        return ApiResponse.exception_error('false',str(e))
