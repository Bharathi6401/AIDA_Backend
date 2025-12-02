from django.db import connection,DatabaseError,transaction
from rest_framework.views import APIView
from django.http import JsonResponse
from  assembly.response  import *
import pandas as pd
from django.conf import settings
import os
import logging
from .utils.component_filter_utils import *

class Component(APIView):
    def get(self,request):
        try:
            with connection.cursor()as cursor:
                cursor.execute("""
                            SELECT vc.component_id,
                               cm.name, 
                               vc.vehicle_id, 
                               vm.name AS vehicle_name,
                               vm.vehicle_type,
                               vt.name AS vehicle_type_name,
                               cm.torque,
                               cm.part_number,
                               cm.is_active,
                               vc.main_assembly,
                               mat.main_assembly AS main_assembly_name,
                               mat.plant,
                               pm.plant_name
                            FROM vehicle_components vc
                            LEFT JOIN component_mst cm ON vc.component_id=cm.id
                            LEFT JOIN vehicle_mst vm ON vc.vehicle_id=vm.id
                            LEFT JOIN vehicle_type vt ON vm.vehicle_type=vt.id
                            LEFT JOIN main_assembly_mst mat ON vc.main_assembly=mat.id
                            LEFT JOIN plant_mst pm ON mat.plant=pm.plant_id
                            ORDER BY vc.id ASC""")
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]
            return JsonResponse(data,safe=False)
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
    
    def post(self, request):
        try:
            data = request.data
            component_id = data.get("component_id")
            part_number = data.get("part_number")
            name = data.get("name")
            description = data.get("description")
            torque = data.get("torque")
            vehicle_id = data.get("vehicle_id")
            is_active = data.get("is_active", True)
            main_assembly=data.get("main_assembly")
           

            if not name or not vehicle_id or not main_assembly:
                return ApiResponse.response_data('Missing required fields', status.HTTP_400_BAD_REQUEST)

            with connection.cursor() as cursor:
                if component_id:
                    cursor.execute("""
                        SELECT vc.id
                        FROM vehicle_components vc
                        JOIN component_mst cm ON vc.component_id = cm.id
                        WHERE vc.vehicle_id = %s 
                        AND cm.part_number = %s
                        AND vc.main_assembly=%s
                        AND cm.id != %s
                    """, [vehicle_id, part_number, main_assembly,component_id])
                    duplicate = cursor.fetchone()

                    if duplicate:
                        return ApiResponse.response_data(
                            f"Component name '{name}' already exists for this vehicle.",
                            status.HTTP_409_CONFLICT
                        )

                    cursor.execute("""
                        UPDATE component_mst
                        SET part_number=%s, name=%s, description=%s, torque=%s, is_active=%s, updated_at=NOW()
                        WHERE id=%s
                    """, [part_number, name, description, torque, is_active, component_id])

                    cursor.execute("""
                        UPDATE vehicle_components
                        SET vehicle_id=%s,
                        main_assembly=%s,
                        updated_at=NOW()
                        WHERE component_id=%s
                    """, [vehicle_id, main_assembly,component_id])

                    response_data = {"status": "success", "message": "Component updated successfully."}
                    return ApiResponse.success("True", "type_2", response_data)

                else:
                    cursor.execute("""
                        SELECT vc.id 
                        FROM vehicle_components vc
                        JOIN component_mst cm ON vc.component_id = cm.id
                        WHERE vc.vehicle_id = %s 
                        AND vc.main_assembly=%s
                        AND cm.part_number = %s
                    """, [vehicle_id,main_assembly, part_number])
                    duplicate = cursor.fetchone()

                    if duplicate:
                        return ApiResponse.response_data(f"Component name '{name}' already exists for this vehicle.", status.HTTP_409_CONFLICT)

                    cursor.execute("""
                        INSERT INTO component_mst (part_number, name, description, torque)
                        VALUES (%s, %s, %s, %s)
                        RETURNING id
                    """, [part_number, name, description, torque])
                    new_component_id = cursor.fetchone()[0]

                    cursor.execute("""
                                          
                        INSERT INTO vehicle_components (vehicle_id, component_id, main_assembly,created_at, updated_at)
                        VALUES (%s, %s, %s, NOW(), NOW())
                    """, [vehicle_id, new_component_id, main_assembly])

                    response_data = {
                        "status": "success",
                        "message": "Component inserted successfully.",
                    }
                    return ApiResponse.created('True', 'type_2', response_data)
        except DatabaseError as e:
            return ApiResponse.exception_error('false', str(e))
        except Exception as e:
            return ApiResponse.exception_error('false', str(e))




logger = logging.getLogger(__name__)

class ComponentUpload(APIView):
    def post(self, request):
        try:
            uploaded_file = request.FILES.get("file")
            if not uploaded_file:
                return ApiResponse.response_data("Missing required file", status.HTTP_400_BAD_REQUEST)

            upload_dir = os.path.join(settings.MEDIA_ROOT, "uploads")
            os.makedirs(upload_dir, exist_ok=True)
            file_path = os.path.join(upload_dir, uploaded_file.name)
            with open(file_path, "wb+") as destination:
                for chunk in uploaded_file.chunks():
                    destination.write(chunk)

            df = pd.read_excel(file_path)

            required_columns = [
                'part_number', 'name', 'description',
                'torque', 'is_active', 'vehicle_model_id',
                'main_assembly', 'plant'
            ]
            missing = [col for col in required_columns if col not in df.columns]
            if missing:
                return ApiResponse.response_data(
                    f"Missing required columns: {', '.join(missing)}",
                    status.HTTP_400_BAD_REQUEST
                )

            inserted, updated, mapped = 0, 0, 0

            with transaction.atomic():
                with connection.cursor() as cursor:

                    cursor.execute("""
                        SELECT setval(
                            pg_get_serial_sequence('component_mst', 'id'),
                            COALESCE((SELECT MAX(id) FROM component_mst), 1),
                            true
                        )
                    """)
                    cursor.execute("""
                        SELECT setval(
                            pg_get_serial_sequence('vehicle_components', 'id'),
                            COALESCE((SELECT MAX(id) FROM vehicle_components), 1),
                            true
                        )
                    """)

                    cursor.execute("SELECT id, LOWER(model_id) FROM vehicle_mst")
                    vehicle_lookup = {str(r[1]).strip(): r[0] for r in cursor.fetchall()}

                    cursor.execute("SELECT plant_id, LOWER(plant_name) FROM plant_mst WHERE is_active = TRUE")
                    plant_lookup = {str(r[1]).strip(): r[0] for r in cursor.fetchall()}

                    cursor.execute("""
                        SELECT id, LOWER(main_assembly), plant
                        FROM main_assembly_mst
                        WHERE is_active = TRUE
                    """)
                    main_assembly_lookup = {}
                    for assembly_id, name, plant_id in cursor.fetchall():
                        if name is None:
                            continue
                        key = f"{name.strip()}::{plant_id}"
                        main_assembly_lookup[key] = assembly_id

  
                    for _, row in df.iterrows():

                        part_number = str(row.get('part_number')).strip() if row.get('part_number') else None
                        if not part_number:
                            continue

                        name = row.get('name')
                        description = row.get('description')
                        torque = row.get('torque', 0)

                        is_active = row.get('is_active')
                        if pd.isna(is_active):
                            is_active = True
                        else:
                            try:
                                is_active = bool(is_active)
                            except:
                                is_active = True

                        vehicle_model_raw = row.get('vehicle_model_id')
                        vehicle_model_id = str(vehicle_model_raw).lower().strip() if vehicle_model_raw else None

                        main_assembly_raw = row.get('main_assembly')
                        main_assembly_name = str(main_assembly_raw).lower().strip() if main_assembly_raw else None

                        plant_raw = row.get('plant')
                        plant_name = str(plant_raw).lower().strip() if plant_raw else None

                        if not vehicle_model_id:
                            return ApiResponse.response_data(
                                f"Error: Missing vehicle_model_id for part_number '{part_number}'",
                                status.HTTP_400_BAD_REQUEST
                            )

                        vehicle_id = vehicle_lookup.get(vehicle_model_id)
                        if not vehicle_id:
                            return ApiResponse.response_data(
                                f"Error: Vehicle model '{vehicle_model_id}' not found",
                                status.HTTP_400_BAD_REQUEST
                            )

                        if not plant_name:
                            return ApiResponse.response_data(
                                f"Error: Missing Plant for part_number '{part_number}'",
                                status.HTTP_400_BAD_REQUEST
                            )

                        plant_id = plant_lookup.get(plant_name)
                        if not plant_id:
                            return ApiResponse.response_data(
                                f"Error: Plant '{plant_name}' not found.",
                                status.HTTP_400_BAD_REQUEST
                            )

                        if not main_assembly_name:
                            return ApiResponse.response_data(
                                f"Error: Missing main_assembly for part_number '{part_number}'",
                                status.HTTP_400_BAD_REQUEST
                            )

                        lookup_key = f"{main_assembly_name}::{plant_id}"
                        main_assembly_id = main_assembly_lookup.get(lookup_key)
                        if not main_assembly_id:
                            return ApiResponse.response_data(
                                f"Error: Main assembly '{main_assembly_name}' not found under plant '{plant_name}'",
                                status.HTTP_400_BAD_REQUEST
                            )

                        cursor.execute("SELECT id FROM component_mst WHERE part_number = %s", [part_number])
                        existing = cursor.fetchone()

                        if existing:
                            component_id = existing[0]
                            cursor.execute("""
                                UPDATE component_mst
                                SET name=%s, description=%s, torque=%s, is_active=%s, updated_at=NOW()
                                WHERE id=%s
                            """, [name, description, torque, is_active, component_id])
                            updated += 1
                        else:
                            cursor.execute("""
                                INSERT INTO component_mst (
                                    part_number, name, description, torque,
                                    is_active, created_at, updated_at
                                ) VALUES (%s, %s, %s, %s, %s, NOW(), NOW())
                                RETURNING id
                            """, [part_number, name, description, torque, is_active])
                            component_id = cursor.fetchone()[0]
                            inserted += 1

                        cursor.execute("""
                            SELECT id FROM vehicle_components
                            WHERE vehicle_id=%s AND component_id=%s AND main_assembly=%s
                        """, [vehicle_id, component_id, main_assembly_id])

                        exists = cursor.fetchone()
                        if not exists:
                            cursor.execute("""
                                INSERT INTO vehicle_components (
                                    vehicle_id, component_id, main_assembly,
                                    created_at, updated_at
                                ) VALUES (%s, %s, %s, NOW(), NOW())
                            """, [vehicle_id, component_id, main_assembly_id])
                            mapped += 1

            return ApiResponse.success(True, "type_2", {
                "status": "success",
                "message": f"Excel processed. Inserted: {inserted}, Updated: {updated}, Linked: {mapped}"
            })

        except Exception as e:
            logger.exception("Error in ComponentUpload:")
            return ApiResponse.exception_error(False, str(e))



class ComponentFilter(APIView):
    def post(self,request):
        try:
            data=request.data
            status=data.get("Status",[])
            vehicle_type=data.get("Vehicletype",[])
            vehicle=data.get("Vehicle",[])
            plant=data.get("Plant",[])
            main_assembly=data.get("Mainassembly",[])

            status_ids = [s if isinstance(s, bool) else s.get("id") for s in status] if status else [] 
            vehicle_type_ids = [v["id"] for v in vehicle_type] if vehicle_type else []
            vehicle_ids = [m["id"] for m in vehicle] if vehicle else []
            plant_ids=[a["id"] for a in plant] if plant else []
            main_assembly_ids=[ma["id"] for ma in main_assembly] if main_assembly else[]

            result=component_filter_data(status_ids,vehicle_type_ids,vehicle_ids,plant_ids,main_assembly_ids)
            return ApiResponse.success("true","Filtered components",result)


               
        except Exception as e:
             return ApiResponse.exception_error("false", str(e))