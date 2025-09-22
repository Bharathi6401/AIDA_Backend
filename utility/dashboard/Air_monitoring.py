from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
import json

class AirMonitoringAPIView(APIView):
    """
    API endpoint to return current readings and historical data
    for Air Monitoring screen.
    """

    def get(self, request):
        query = """
        WITH latest_readings AS (
            SELECT DISTINCT ON (ar.parameter_id)
                ar.parameter_id,
                ar.timestamp,
                ar.value,
                ap.name AS parameter_name,
                ap.unit
            FROM asset_reading ar
            JOIN asset_parameter ap ON ap.id = ar.parameter_id
            WHERE ap.name IN (
                'Air Press Inlet',
                'Air Temp Inlet',
                'Air Press Outlet',
                'Air Temp Outlet',
                'CFM',
                'Air Consumption',
                'Dew Point'
            )
            ORDER BY ar.parameter_id, ar.timestamp DESC
        ),
        latest_json AS (
            SELECT jsonb_object_agg(
                REPLACE(ap.name, ' ', ''),   -- "Air Press Inlet" → "AirPressInlet"
                jsonb_build_object(
                    'parameter_name', ap.name,
                    'current_value', lr.value,
                    'min_limit', NULL,
                    'max_limit', NULL,
                    'unit', ap.unit
                )
            ) AS data
            FROM latest_readings lr
            JOIN asset_parameter ap ON ap.id = lr.parameter_id
        ),
        readings AS (
            SELECT 
                ar.parameter_id,
                ar.timestamp,
                ar.value,
                ap.name AS parameter_name
            FROM asset_reading ar
            JOIN asset_parameter ap ON ap.id = ar.parameter_id
            WHERE ap.name IN (
                'Air Press Inlet',
                'Air Press Outlet',
                'Air Temp Inlet',
                'Air Temp Outlet',
                'Dew Point',
                'CFM'
            )
            ORDER BY ar.timestamp
        ),
        air_pressure AS (
            SELECT jsonb_build_object(
                'Inlet',  COALESCE(jsonb_agg(
                                jsonb_build_object('timestamp', r.timestamp, 'value', r.value)
                          ) FILTER (WHERE r.parameter_name = 'Air Press Inlet'), '[]'::jsonb),
                'Outlet', COALESCE(jsonb_agg(
                                jsonb_build_object('timestamp', r.timestamp, 'value', r.value)
                          ) FILTER (WHERE r.parameter_name = 'Air Press Outlet'), '[]'::jsonb)
            ) AS data
            FROM readings r
        ),
        air_temp AS (
            SELECT jsonb_build_object(
                'Inlet',  COALESCE(jsonb_agg(
                                jsonb_build_object('timestamp', r.timestamp, 'value', r.value)
                          ) FILTER (WHERE r.parameter_name = 'Air Temp Inlet'), '[]'::jsonb),
                'Outlet', COALESCE(jsonb_agg(
                                jsonb_build_object('timestamp', r.timestamp, 'value', r.value)
                          ) FILTER (WHERE r.parameter_name = 'Air Temp Outlet'), '[]'::jsonb)
            ) AS data
            FROM readings r
        ),
        dew_point AS (
            SELECT COALESCE(jsonb_agg(
                jsonb_build_object('timestamp', r.timestamp, 'value', r.value)
                ORDER BY r.timestamp
            ), '[]'::jsonb) AS data
            FROM readings r
            WHERE r.parameter_name = 'Dew Point'
        ),
        cfm AS (
            SELECT COALESCE(jsonb_agg(
                jsonb_build_object('timestamp', r.timestamp, 'value', r.value)
                ORDER BY r.timestamp
            ), '[]'::jsonb) AS data
            FROM readings r
            WHERE r.parameter_name = 'CFM'
        )
        SELECT jsonb_build_object(
            'current_readings', (SELECT data FROM latest_json),
            'historical_data', jsonb_build_object(
                'AirPressure',   (SELECT data FROM air_pressure),
                'AirTemperature',(SELECT data FROM air_temp),
                'DewPoint',      (SELECT data FROM dew_point),
                'CFM',           (SELECT data FROM cfm)
            )
        ) AS final_json;
        """

        with connection.cursor() as cursor:
            cursor.execute(query)
            row = cursor.fetchone()
            result = row[0]
        result_dict = json.loads(result)
        return JsonResponse(result_dict, safe=False)
