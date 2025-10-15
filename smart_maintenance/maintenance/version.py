from django.http import JsonResponse, Http404, FileResponse
from rest_framework.views import APIView
from maintenance.utils.version_utils import *
from django.db import connection
from django.conf import settings
import os
import logging
from smart_maintenance.response import *

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class MachinePDFVersionView(APIView):
    def get(self, request):
        try:
            data = get_machine_pdf_versions()
            return ApiResponse.success('true','type_2',data)
        except Exception as e:
            # return JsonResponse({"error": str(e)}, status=500)
            return ApiResponse.exception_error('false',str(e))

        
class FileView(APIView):
    def post(self, request):
        try:
            pdf_id = request.data.get("pdf_id")
            if not pdf_id:
                # return JsonResponse({"error": "Missing pdf_id"}, status=400)
                return ApiResponse.validation_error('False', 'Missing pdf_id')

            file_data = get_pdf_file_by_id(pdf_id)

            if not file_data:
                # return JsonResponse({"error": "File not found"}, status=401)
                return ApiResponse.authentication_error('False','File not found')
               

            full_path = file_data["file_path"]

            if not os.path.exists(full_path):
                raise Http404("File not found")

            file = open(full_path, "rb")
            response = FileResponse(file, content_type=file_data["file_type"])

            safe_filename = file_data["file_name"].replace('"', "")
            response["Content-Disposition"] = f'attachment; filename="{safe_filename}"'
            response["X-Filename"] = safe_filename
            response["Access-Control-Expose-Headers"] = (
                "Content-Disposition, X-Filename"
            )
            return response

        except Exception as e:
            logger.error(f"Error retrieving file by ID: {str(e)}")
            # return JsonResponse({"error": str(e)}, status=500)
            return ApiResponse.exception_error('false',str(e))


class VersionControlFilter(APIView):
    def post(self, request):
        try:
            filters = request.data

            def extract_ids(value):
                if isinstance(value, list):
                    return [v["id"] for v in value if isinstance(v, dict) and "id" in v]
                elif isinstance(value, dict) and "id" in value:
                    return [value["id"]]
                return []

            plant = extract_ids(filters.get("Plant"))
            line = extract_ids(filters.get("Line"))
            area = extract_ids(filters.get("Area"))
            machine = extract_ids(filters.get("Machine"))
            status = extract_ids(filters.get("Status"))
            department = extract_ids(filters.get("Department"))

            query = """
                SELECT 
                    mm.id, mm.model_id, mm.machine_name, mm.department,
                    dm.department_name, mm.status, mm.model_plant AS plant_id, mm.model_line AS line_id,mm.oem, mm.oem_contact,
                    up.plant_name, li.line_name, mm.area_id, am.area_name,
                    COALESCE(
                        json_agg(
                            json_build_object(
                                'id', fm.id,
                                'file_name', fm.file_name,
                                'uploaded_at', fm.uploaded_at,
                                'version', fm.version
                            )
                            ORDER BY fm.uploaded_at DESC
                        ) FILTER (WHERE fm.id IS NOT NULL),
                        '[]'
                    ) AS pdf_files
                FROM model_master mm
                LEFT JOIN plant_mst up ON mm.model_plant = up.plant_id
                LEFT JOIN line_mst li ON mm.model_line = li.line_id
                LEFT JOIN area_mst am ON mm.area_id = am.area_id
                LEFT JOIN department_mst dm ON mm.department = dm.department_id
                LEFT JOIN file_manager fm ON fm.asset_id = mm.id
                WHERE 1=1
            """
            params = []

            if plant:
                query += f" AND mm.model_plant IN ({','.join(['%s'] * len(plant))})"
                params.extend(plant)

            if line:
                query += f" AND mm.model_line IN ({','.join(['%s'] * len(line))})"
                params.extend(line)

            if area:
                query += f" AND mm.area_id IN ({','.join(['%s'] * len(area))})"
                params.extend(area)

            if machine:
                query += f" AND mm.id IN ({','.join(['%s'] * len(machine))})"
                params.extend(machine)

            if status:
                query += f" AND mm.status IN ({','.join(['%s'] * len(status))})"
                params.extend(status)

            if department:
                query += f" AND mm.department IN ({','.join(['%s'] * len(department))})"
                params.extend(department)

            query += """
                GROUP BY mm.id, mm.model_id, mm.machine_name, mm.department,
                         dm.department_name, mm.status, mm.model_plant, mm.model_line,
                         mm.oem, mm.oem_contact, up.plant_name, li.line_name,
                         mm.area_id, am.area_name
                ORDER BY mm.updated_at DESC
            """

            with connection.cursor() as cursor:
                cursor.execute(query, params)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            result = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success('true','type_2',result)
           

        except Exception as e:
            # return JsonResponse({"error": str(e)}, status=500)
            return ApiResponse.exception_error('false',str(e))
