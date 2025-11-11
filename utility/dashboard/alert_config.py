from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection
from django.utils import timezone
from .alerts import *

class AlertConfigView(APIView):
    # ---------------- GET ---------------- #
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        ac.id,
                        ac.asset_id,
                        ac.incharge,
                        ac.line,
                        ac.idle_limit,
                        ac.overload_limit,
                        ac.status,
                        ac.system_id,
                        bm.base_url,
                        bm.url_name,
                        bm.module_id
                    FROM alert_config ac
                    LEFT JOIN base_url_master bm 
                        ON ac.system_id = bm.id
                    ORDER BY ac.id ASC
                """)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            data = [
                {
                    "id": row[0],
                    "asset_id": row[1],
                    "incharge": row[2],
                    "line": row[3],
                    "idle_limit": row[4],
                    "overload_limit": row[5],
                    "status": row[6],
                    "system_id": row[7],
                    "system_info": {
                        "base_url": row[8],
                        "url_name": row[9],
                        "module_id": row[10]
                    }
                }
                for row in rows
            ]

            return Response({
                "status_code": 200,
                "status": "Success",
                "message": "Alert configurations fetched successfully",
                "data": data,
                "count": len(data),
                "timestamp": timezone.now()
            })

        except Exception as e:
            return Response({
                "status_code": 500,
                "status": "Internal Server Error",
                "error": f"Error fetching alert configurations: {str(e)}"
            })

    # ---------------- POST (CREATE/UPDATE) ---------------- #
    def post(self, request):
        try:
            data = request.data
            alert_id=data.get("id")
            asset_id=data.get("asset_id")
            incharge=data.get("incharge")
            line=data.get("line")
            idle_limit=data.get("idle_limit")
            over_load_limit=data.get("over_load_limit")
            is_active=data.get("status",True)
            idle_time=data.get("idle_time")
            base_url_path=data.get("base_url_path")
            
            if not asset_id:
              return ApiResponse.response_data("Asset is missing", status.HTTP_400_BAD_REQUEST)
            if not line:
               return ApiResponse.response_data("Line  is missing", status.HTTP_400_BAD_REQUEST)
            if not over_load_limit:
               return ApiResponse.response_data("over_load_limit is missing", status.HTTP_400_BAD_REQUEST)
            if not incharge:
               return ApiResponse.response_data("incharge is missing", status.HTTP_400_BAD_REQUEST)
 
            valid_path = get_system_id_from_path(base_url_path)
            if valid_path is None:
                return ApiResponse.response_data("base url path is mismatch", status.HTTP_400_BAD_REQUEST)
            else:
                system_id = get_system_id_from_path(base_url_path)
            
            print('=======system_idsystem_id==========',system_id)
           
            
            updated_at=timezone.now()

            with connection.cursor() as cursor:
                if id:
                    
                    cursor.execute("""SELECT asset_id,line,overload_limit FROM alert_config
                                   WHERE id=%s""",
                                   [alert_id])
                    
                    existing=cursor.fetchone()
                    if not existing:
                        return ApiResponse.response_data('Machine Based Alert not found', status.HTTP_404_NOT_FOUND)
                    
                    cursor.execute("""SELECT id FROM alert_config 
                                   WHERE id !=%s AND asset_id=%s AND line=%s AND overload_limit=%s """,[alert_id,asset_id,line,over_load_limit])
                    
                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f" Alert for machine ({asset_id}), line({line}) and overload_limit ({over_load_limit}) already exists"
                        return ApiResponse.response_data(message, status.HTTP_409_CONFLICT)
                    
                    
                    # ✅ Update existing record
                    cursor.execute("""
                        UPDATE alert_config
                        SET asset_id = %s,
                            incharge = %s,
                            line = %s,
                            idle_limit = %s,
                            overload_limit = %s,
                            status = %s,
                            system_id = %s,
                            idle_time=%s
                        WHERE id = %s
                        RETURNING id, asset_id, incharge, line, idle_limit, overload_limit, status, system_id,idle_time
                    """, [
                   asset_id,
                    incharge,
                    line,
                    idle_limit,
                    over_load_limit,
                    is_active,
                    system_id,
                    data.get("idle_time"), 
                    alert_id
                    ])
                    response_data = {
                        "status": "success", 
                        "message": "Machine alert is Inserted",
                        "id":alert_id
                    }
                    return ApiResponse.success('True', 'type_2', response_data)
                else:
                    
                    cursor.execute("""SELECT asset_id,line,overload_limit FROM alert_config
                                   WHERE id=%s""",[alert_id])
                    
                    existing=cursor.fetchone()
                    if not existing:
                        return ApiResponse.response_data('Machine Based Alert not found', status.HTTP_404_NOT_FOUND)
                    
                    cursor.execute("""SELECT id FROM alert_config WHERE id !=%s AND asset_id=%s AND line=%s AND overload_limit=%s """,[alert_id,asset_id,line,over_load_limit])
                    
                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f" Alert for machine ({asset_id}), line({line}) and overload_limit ({over_load_limit}) already exists"
                        return ApiResponse.response_data(message, status.HTTP_409_CONFLICT)
                    
                    
                    created_at = timezone.now()
                    updated_at = timezone.now()
                    
                    cursor.execute("""
                        INSERT INTO alert_config (asset_id, incharge, line, idle_limit, overload_limit, status, system_id,idle_time,created_at,updated_at)
                        VALUES (%s, %s, %s, %s, %s, %s, %s,%s,%s,%s)
                        RETURNING id, asset_id, incharge, line, idle_limit, overload_limit, status, system_id,idle_time,created_at,updated_at
                    """, [
                        asset_id,
                        incharge,
                        line,
                        idle_limit,
                        over_load_limit,
                        is_active,
                        system_id,
                        idle_time,
                        created_at,
                        updated_at,
                        
                    ])
                    new_id = cursor.fetchall()
                    response_data = {
                        "id": new_id
                    }
                    return ApiResponse.created('Shift Based Energy inserted successfully', response_data)
                   
        except Exception as e:
            return ApiResponse.exception_error('false', str(e))