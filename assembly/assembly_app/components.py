from django.db import connection,DatabaseError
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
                               vc.assembly_type,
                               at.name AS assembly_type_name,
                               cm.is_active
                            FROM vehicle_components vc
                            INNER JOIN component_mst cm ON vc.component_id=cm.id
                            INNER JOIN vehicle_mst vm ON vc.vehicle_id=vm.id
                            INNER JOIN vehicle_type vt ON vm.vehicle_type=vt.id
                            INNER JOIN assembly_type at ON vc.assembly_type=at.id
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
            assembly_type=data.get("assembly_type")

            if not name or not vehicle_id or not assembly_type:
                return ApiResponse.response_data('Missing required fields', status.HTTP_400_BAD_REQUEST)

            with connection.cursor() as cursor:
                if component_id:
                    cursor.execute("""
                        SELECT vc.id
                        FROM vehicle_components vc
                        JOIN component_mst cm ON vc.component_id = cm.id
                        WHERE vc.vehicle_id = %s 
                        AND cm.part_number = %s
                        AND vc.assembly_type=%s
                        AND cm.id != %s
                    """, [vehicle_id, part_number, assembly_type,component_id])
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
                        assembly_type=%s,
                        updated_at=NOW()
                        WHERE component_id=%s
                    """, [vehicle_id, assembly_type,component_id])

                    response_data = {"status": "success", "message": "Component updated successfully."}
                    return ApiResponse.success("True", "type_2", response_data)

                else:
                    cursor.execute("""
                        SELECT vc.id 
                        FROM vehicle_components vc
                        JOIN component_mst cm ON vc.component_id = cm.id
                        WHERE vc.vehicle_id = %s 
                        AND vc.assembly_type=%s
                        AND cm.part_number = %s
                    """, [vehicle_id,assembly_type, part_number])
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
                                          
                        INSERT INTO vehicle_components (vehicle_id, component_id, assembly_type, created_at, updated_at)
                        VALUES (%s, %s, %s, NOW(), NOW())
                    """, [vehicle_id, new_component_id, assembly_type])

                    response_data = {
                        "status": "success",
                        "message": "Component inserted successfully.",
                    }
                    return ApiResponse.created('True', 'type_2', response_data)
        except DatabaseError as e:
            return ApiResponse.exception_error('false', str(e))
        except Exception as e:
            return ApiResponse.exception_error('false', str(e))






# class ComponentUpload(APIView):
#     def post(self, request):
#         try:
#             uploaded_file = request.FILES.get("file")

#             if not uploaded_file:
#                 return ApiResponse.response_data("Missing required file", status.HTTP_400_BAD_REQUEST)

#             upload_dir = os.path.join(settings.MEDIA_ROOT, "uploads")
#             os.makedirs(upload_dir, exist_ok=True)

#             file_path = os.path.join(upload_dir, uploaded_file.name)
#             with open(file_path, "wb+") as destination:
#                 for chunk in uploaded_file.chunks():
#                     destination.write(chunk)


#             df = pd.read_excel(file_path)

#             required_columns = ['part_number', 'name', 'description', 'torque', 'is_active', 'vehicle_model_id','assembly_type']
#             if not all(col in df.columns for col in required_columns):
#                 return ApiResponse.response_data(
#                     f"Missing one or more required columns: {', '.join(required_columns)}",
#                     status.HTTP_400_BAD_REQUEST
#                 )

#             inserted, updated, mapped = 0, 0, 0

#             with connection.cursor() as cursor:

#                 cursor.execute("""
#                     SELECT setval(
#                         pg_get_serial_sequence('component_mst', 'id'),
#                         COALESCE((SELECT MAX(id) FROM component_mst), 1),
#                         true
#                     )
#                 """)
#                 cursor.execute("""
#                     SELECT setval(
#                         pg_get_serial_sequence('vehicle_components', 'id'),
#                         COALESCE((SELECT MAX(id) FROM vehicle_components), 1),
#                         true
#                     )
#                 """)

#                 for _, row in df.iterrows():
#                     part_number = str(row.get('part_number')).strip() if row.get('part_number') else None
#                     name = row.get('name')
#                     description = row.get('description')
#                     torque = row.get('torque', 0)
#                     is_active = bool(row.get('is_active', True))
#                     vehicle_model_id = row.get('vehicle_model_id')
#                     assembly_type=row.get("assembly_type")

#                     if not part_number:
#                         continue

#                     vehicle_id = None
#                     if vehicle_model_id:
#                         cursor.execute("SELECT id FROM vehicle_mst WHERE model_id = %s", [vehicle_model_id])
#                         vehicle = cursor.fetchone()
#                         if vehicle:
#                             vehicle_id = vehicle[0]

#                     cursor.execute("SELECT id FROM component_mst WHERE part_number = %s", [part_number])
#                     existing = cursor.fetchone()

#                     if existing:
#                         component_id = existing[0]
#                         cursor.execute("""
#                             UPDATE component_mst
#                             SET name=%s, description=%s, torque=%s, is_active=%s, updated_at=NOW()
#                             WHERE id=%s
#                         """, [name, description, torque, is_active, component_id])
#                         updated += 1
#                     else:
#                         cursor.execute("""
#                             INSERT INTO component_mst (part_number, name, description, torque, is_active, created_at, updated_at)
#                             VALUES (%s, %s, %s, %s, %s, NOW(), NOW())
#                             RETURNING id
#                         """, [part_number, name, description, torque, is_active])
#                         component_id = cursor.fetchone()[0]
#                         inserted += 1

#                     if vehicle_id:
#                         cursor.execute("""
#                             SELECT id FROM vehicle_components
#                             WHERE vehicle_id=%s AND component_id=%s
#                         """, [vehicle_id, component_id])
#                         exists = cursor.fetchone()

#                         if not exists:
#                             cursor.execute("""
#                                 INSERT INTO vehicle_components (vehicle_id, component_id, assembly_type,created_at, updated_at)
#                                 VALUES (%s, %s, NOW(), NOW())
#                             """, [vehicle_id, component_id, assembly_type])
#                             mapped += 1

#             response_data = {
#                 "status": "success",
#                 "message": f"Excel processed successfully. Inserted: {inserted}, Updated: {updated}, Linked: {mapped}",
#                 "inserted": inserted,
#                 "updated": updated,
#                 "mapped": mapped
#             }
#             return ApiResponse.success(True, "type_2", response_data)

#         except DatabaseError as e:
#             logging.exception("Database error in ComponentUpload API:")
#             return ApiResponse.exception_error(False, str(e))

#         except Exception as e:
#             logging.exception("Error processing Excel file:")
#             return ApiResponse.exception_error(False, str(e))


class ComponentUpload(APIView):
    def post(self, request):
        try:
            uploaded_file = request.FILES.get("file")
            if not uploaded_file:
                return ApiResponse.response_data("Missing required file", status.HTTP_400_BAD_REQUEST)

            # --- Save uploaded file ---
            upload_dir = os.path.join(settings.MEDIA_ROOT, "uploads")
            os.makedirs(upload_dir, exist_ok=True)

            file_path = os.path.join(upload_dir, uploaded_file.name)
            with open(file_path, "wb+") as destination:
                for chunk in uploaded_file.chunks():
                    destination.write(chunk)

            # --- Read Excel file ---
            df = pd.read_excel(file_path)

            required_columns = [
                'part_number', 'name', 'description',
                'torque', 'is_active', 'vehicle_model_id', 'assembly_type'
            ]
            missing = [col for col in required_columns if col not in df.columns]
            if missing:
                return ApiResponse.response_data(
                    f"Missing required columns: {', '.join(missing)}",
                    status.HTTP_400_BAD_REQUEST
                )

            inserted, updated, mapped = 0, 0, 0

            with connection.cursor() as cursor:
                # --- Sync DB sequences ---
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

                # --- Preload lookup data ---
                cursor.execute("SELECT id, LOWER(name) FROM vehicle_mst")  # FIXED
                vehicle_lookup = {str(v[1]).lower().strip(): v[0] for v in cursor.fetchall()}

                cursor.execute("SELECT id, LOWER(name) FROM assembly_type")
                assembly_lookup = {a[1].strip(): a[0] for a in cursor.fetchall()}

                logging.info(f"Vehicle lookup loaded: {vehicle_lookup}")
                logging.info(f"Assembly lookup loaded: {assembly_lookup}")

                # --- Process Excel rows ---
                for _, row in df.iterrows():
                    part_number = str(row.get('part_number')).strip() if row.get('part_number') else None
                    if not part_number:
                        logging.warning("Skipping row: Missing part_number")
                        continue

                    name = row.get('name')
                    description = row.get('description')
                    torque = row.get('torque', 0)
                    is_active = bool(row.get('is_active', True))
                    vehicle_model_id = str(row.get('vehicle_model_id')).lower().strip() if row.get('vehicle_model_id') else None
                    assembly_type_name = str(row.get('assembly_type')).lower().strip() if row.get('assembly_type') else None

                    vehicle_id = vehicle_lookup.get(vehicle_model_id)
                    assembly_type_id = assembly_lookup.get(assembly_type_name)

                    logging.info(f"Row check: vehicle='{vehicle_model_id}' → {vehicle_id}, assembly='{assembly_type_name}' → {assembly_type_id}")

                    if not (vehicle_id and assembly_type_id):
                        logging.warning(f"Skipping row for part '{part_number}': vehicle_id={vehicle_id}, assembly_type_id={assembly_type_id}")
                        continue

                    # --- Insert or update component_mst ---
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
                        logging.info(f"Updated component: {part_number} (ID={component_id})")
                    else:
                        cursor.execute("""
                            INSERT INTO component_mst (part_number, name, description, torque, is_active, created_at, updated_at)
                            VALUES (%s, %s, %s, %s, %s, NOW(), NOW())
                            RETURNING id
                        """, [part_number, name, description, torque, is_active])
                        component_id = cursor.fetchone()[0]
                        inserted += 1
                        logging.info(f"Inserted new component: {part_number} (ID={component_id})")

                    # --- Map to vehicle_components ---
                    cursor.execute("""
                        SELECT id FROM vehicle_components
                        WHERE vehicle_id=%s AND component_id=%s
                    """, [vehicle_id, component_id])
                    exists = cursor.fetchone()

                    if not exists:
                        cursor.execute("""
                            INSERT INTO vehicle_components (vehicle_id, component_id, assembly_type, created_at, updated_at)
                            VALUES (%s, %s, %s, NOW(), NOW())
                        """, [vehicle_id, component_id, assembly_type_id])
                        mapped += 1
                        logging.info(f"Mapped component {component_id} to vehicle {vehicle_id} (assembly {assembly_type_id})")

            # --- Response summary ---
            response_data = {
                "status": "success",
                "message": f"Excel processed successfully. Inserted: {inserted}, Updated: {updated}, Linked: {mapped}",
                "inserted": inserted,
                "updated": updated,
                "mapped": mapped
            }
            return ApiResponse.success(True, "type_2", response_data)

        except DatabaseError as e:
            logging.exception("Database error in ComponentUpload API:")
            return ApiResponse.exception_error(False, str(e))

        except Exception as e:
            logging.exception("Error processing Excel file:")
            return ApiResponse.exception_error(False, str(e))

class ComponentFilter(APIView):
    def post(self,request):
        try:
            data=request.data
            status=data.get("Status",[])
            vehicle_type=data.get("Vehicletype",[])
            vehicle=data.get("Vehicle",[])
            assembly_type=data.get("Assemblytype",[])

            status_ids = [s if isinstance(s, bool) else s.get("id") for s in status] if status else [] 
            vehicle_type_ids = [v["id"] for v in vehicle_type] if vehicle_type else []
            vehicle_ids = [m["id"] for m in vehicle] if vehicle else []
            assembly_type_ids=[a["id"] for a in assembly_type] if assembly_type else []

            result=component_filter_data(status_ids,vehicle_type_ids,vehicle_ids,assembly_type_ids)
            return ApiResponse.success("true","Filtered components",result)


               
        except Exception as e:
             return ApiResponse.exception_error("false", str(e))