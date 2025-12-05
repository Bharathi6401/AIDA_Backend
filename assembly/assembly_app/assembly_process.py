from django.db import connection
from django.http import JsonResponse
from django.views import View
from django.utils import timezone
import json
from rest_framework.views import APIView

class AssemblyProcessAPI(APIView):
    """
    API to track assembly process with component scanning and torque recording
    Two-step process:
    1. Component Scan -> Insert record with status=1
    2. Torque Recording -> Update record with torque_spec and status=2
    
    Note: Frontend already verifies part number, so we only need component_id
    """
    
    def post(self, request):
        """
        Handle assembly process tracking
        Expected JSON body:
        - For Component Scan (status=1):
            {
                "action": "scan",
                "vehicle_id": 1,
                "assembly_type": 1,  # 1=Main Assembly, 2=Sub Assembly
                "assembly_id": 1,    # main_assembly_id or sub_assembly_id
                "station_id": 1,     # station_id
                "component_id": 1,   # component id (after part number verification)
                "tool_id": 1         # optional
            }
        
        - For Torque Recording (status=2):
            {
                "action": "torque",
                "id": 1,  # assembly_process record ID from scan response
                "torque_spec": 45.5,
                "tool_id": 1  # optional
            }
        """
        try:
            data = json.loads(request.body)
            action = data.get('action')
            
            if not action:
                return JsonResponse({
                    'status': 'error',
                    'message': 'action is required (scan or torque)'
                }, status=400)
            
            if action == 'scan':
                return self.handle_component_scan(data)
            elif action == 'torque':
                return self.handle_torque_recording(data)
            else:
                return JsonResponse({
                    'status': 'error',
                    'message': 'Invalid action. Use "scan" or "torque"'
                }, status=400)
                
        except json.JSONDecodeError:
            return JsonResponse({
                'status': 'error',
                'message': 'Invalid JSON format'
            }, status=400)
        except Exception as e:
            return JsonResponse({
                'status': 'error',
                'message': str(e)
            }, status=500)
    
    def handle_component_scan(self, data):
        """
        Handle component scanning - Insert new record with status=1
        Note: Frontend already verified part number, we just get component_id
        """
        required_fields = ['vehicle_id', 'assembly_type', 'assembly_id', 'station_id', 'component_id']
        
        for field in required_fields:
            if field not in data:
                return JsonResponse({
                    'status': 'error',
                    'message': f'{field} is required for component scan'
                }, status=400)
        
        vehicle_id = data.get('vehicle_id')
        assembly_type = data.get('assembly_type')
        assembly_id = data.get('assembly_id')
        station_id = data.get('station_id')
        component_id = data.get('component_id')
        tool_id = data.get('tool_id')
        
        # Validate assembly_type
        if assembly_type not in [1, 2]:
            return JsonResponse({
                'status': 'error',
                'message': 'assembly_type must be 1 (Main Assembly) or 2 (Sub Assembly)'
            }, status=400)
        
        # Validate component exists and is active
        if not self.validate_component(component_id):
            return JsonResponse({
                'status': 'error',
                'message': 'Invalid or inactive component'
            }, status=400)
        
        # Validate assembly/station/vehicle relationship based on type
        if not self.validate_assembly_relationship(assembly_type, assembly_id, station_id, component_id, vehicle_id):
            return JsonResponse({
                'status': 'error',
                'message': 'Invalid combination of assembly, station, component, or vehicle'
            }, status=400)
        
        try:
            current_time = timezone.now()
            
            with connection.cursor() as cursor:
                # First check if this component is already being processed for this vehicle
                cursor.execute("""
                    SELECT id, status 
                    FROM assembly_process 
                    WHERE vehicle_id = %s 
                    AND component_id = %s 
                    AND assembly_type = %s
                    AND assembly_id = %s
                    AND station_id = %s
                    ORDER BY created_at DESC
                    LIMIT 1
                """, [vehicle_id, component_id, assembly_type, assembly_id, station_id])
                
                existing_record = cursor.fetchone()
                
                if existing_record:
                    existing_id, existing_status = existing_record
                    # If already scanned but not torqued, return existing record
                    if existing_status == 1:
                        return JsonResponse({
                            'status': 'info',
                            'message': 'Component already scanned. Please enter torque value.',
                            'data': {'id': existing_id, 'status': existing_status}
                        })
                    # If already completed, inform user
                    elif existing_status == 2:
                        return JsonResponse({
                            'status': 'info',
                            'message': 'Component already completed. No action needed.',
                            'data': {'id': existing_id, 'status': existing_status}
                        })
                
                # Insert new record with status=1 (component scanned)
                cursor.execute("""
                    INSERT INTO assembly_process (
                        vehicle_id, 
                        assembly_id, 
                        station_id, 
                        component_id, 
                        torque_spec, 
                        tool_id, 
                        start_time, 
                        end_time, 
                        created_at, 
                        updated_at, 
                        assembly_type,
                        status
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    )
                    RETURNING id
                """, [
                    vehicle_id,
                    assembly_id,
                    station_id,
                    component_id,
                    None,  # torque_spec initially null
                    tool_id,
                    current_time,  # start_time
                    current_time,  # end_time (same as start_time initially)
                    current_time,  # created_at
                    current_time,  # updated_at
                    assembly_type,
                    1  # status=1 (component scanned)
                ])
                
                record_id = cursor.fetchone()[0]
                
                # Get the inserted record details
                cursor.execute("""
                    SELECT 
                        ap.*,
                        cm.name as component_name,
                        cm.part_number
                    FROM assembly_process ap
                    LEFT JOIN component_mst cm ON ap.component_id = cm.id
                    WHERE ap.id = %s
                """, [record_id])
                
                record = cursor.fetchone()
                
                # Get column names for assembly_process
                cursor.execute("""
                    SELECT column_name 
                    FROM information_schema.columns 
                    WHERE table_name = 'assembly_process' 
                    ORDER BY ordinal_position
                """)
                columns = [col[0] for col in cursor.fetchall()]
                columns.extend(['component_name', 'part_number'])
                
                # Create response dictionary
                response_data = dict(zip(columns, record))
                
                # Convert datetime objects to ISO format strings
                for key, value in response_data.items():
                    if hasattr(value, 'isoformat'):
                        response_data[key] = value.isoformat()
                
                return JsonResponse({
                    'status': 'success',
                    'message': 'Component scanned successfully',
                    'data': response_data
                })
                
        except Exception as e:
            return JsonResponse({
                'status': 'error',
                'message': f'Failed to record component scan: {str(e)}'
            }, status=500)
    
    def handle_torque_recording(self, data):
        """
        Handle torque recording - Update existing record with torque_spec and status=2
        """
        required_fields = ['id', 'torque_spec']
        
        for field in required_fields:
            if field not in data:
                return JsonResponse({
                    'status': 'error',
                    'message': f'{field} is required for torque recording'
                }, status=400)
        
        record_id = data.get('id')
        torque_spec = data.get('torque_spec')
        tool_id = data.get('tool_id')
        
        try:
            current_time = timezone.now()
            
            with connection.cursor() as cursor:
                # First, check if the record exists and is in correct status
                cursor.execute("""
                    SELECT id, status, torque_spec
                    FROM assembly_process 
                    WHERE id = %s
                """, [record_id])
                
                record = cursor.fetchone()
                
                if not record:
                    return JsonResponse({
                        'status': 'error',
                        'message': 'Record not found'
                    }, status=404)
                
                current_id, current_status, current_torque = record
                
                # Check if torque is already recorded
                if current_torque is not None:
                    return JsonResponse({
                        'status': 'error',
                        'message': f'Torque already recorded: {current_torque}'
                    }, status=400)
                
                # Check if record is in correct status for torque recording
                if current_status != 1:
                    return JsonResponse({
                        'status': 'error',
                        'message': f'Cannot record torque. Current status is {current_status}, expected status 1'
                    }, status=400)
                
                # Update record with torque_spec and status=2
                if tool_id:
                    cursor.execute("""
                        UPDATE assembly_process 
                        SET torque_spec = %s,
                            tool_id = %s,
                            end_time = %s,
                            updated_at = %s,
                            status = %s
                        WHERE id = %s 
                        RETURNING *
                    """, [torque_spec, tool_id, current_time, current_time, 2, record_id])
                else:
                    cursor.execute("""
                        UPDATE assembly_process 
                        SET torque_spec = %s,
                            end_time = %s,
                            updated_at = %s,
                            status = %s
                        WHERE id = %s 
                        RETURNING *
                    """, [torque_spec, current_time, current_time, 2, record_id])
                
                updated_record = cursor.fetchone()
                
                # Get column names
                cursor.execute("""
                    SELECT column_name 
                    FROM information_schema.columns 
                    WHERE table_name = 'assembly_process' 
                    ORDER BY ordinal_position
                """)
                columns = [col[0] for col in cursor.fetchall()]
                
                # Create response dictionary
                response_data = dict(zip(columns, updated_record))
                
                # Convert datetime objects to ISO format strings
                for key, value in response_data.items():
                    if hasattr(value, 'isoformat'):
                        response_data[key] = value.isoformat()
                
                return JsonResponse({
                    'status': 'success',
                    'message': 'Torque recorded successfully',
                    'data': response_data
                })
                
        except Exception as e:
            return JsonResponse({
                'status': 'error',
                'message': f'Failed to record torque: {str(e)}'
            }, status=500)
    
    def validate_component(self, component_id):
        """
        Validate that component exists and is active
        """
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 1 
                    FROM component_mst 
                    WHERE id = %s AND is_active = true
                """, [component_id])
                return cursor.fetchone() is not None
        except Exception:
            return False
    
    def validate_assembly_relationship(self, assembly_type, assembly_id, station_id, component_id, vehicle_id):
        """
        Validate that the combination of assembly, station, component, and vehicle is valid
        """
        try:
            with connection.cursor() as cursor:
                if assembly_type == 1:  # Main Assembly
                    # Check if vehicle, main assembly, station, and component are linked
                    cursor.execute("""
                        SELECT 1 
                        FROM vehicle_mst vm
                        INNER JOIN main_assembly_station_mapping masm ON vm.id = masm.vehicle_id
                        INNER JOIN station_mapping_component smc ON masm.id = smc.station_mapping_id
                        WHERE vm.id = %s 
                        AND vm.assembly_id = %s 
                        AND masm.station = %s
                        AND smc.component = %s
                        AND vm.is_active = true
                    """, [vehicle_id, assembly_id, station_id, component_id])
                    
                else:  # Sub Assembly (type=2)
                    # For sub assembly, assembly_id is sub_assembly_id
                    # Check if vehicle, sub assembly station, and component are linked
                    cursor.execute("""
                        SELECT 1 
                        FROM vehicle_mst vm
                        INNER JOIN sub_assembly_station_mapping sasm ON vm.id = sasm.vehicle_id
                        INNER JOIN sub_assembly_station_mapping_component sasmc ON sasm.id = sasmc.sub_assembly_station_mapping
                        WHERE vm.id = %s 
                        AND sasm.station_id = %s
                        AND sasmc.component = %s
                        AND vm.is_active = true
                        -- Additional check for sub_assembly if needed
                    """, [vehicle_id, station_id, component_id])
                
                return cursor.fetchone() is not None
                
        except Exception:
            return False


class ComponentStatusAPI(APIView):
    """
    API to get status and torque values for components of a specific vehicle
    at a specific station/assembly
    """
    
    def post(self, request):
        """
        Get component statuses and torque values
        Expected JSON body:
        {
            "vehicle_id": 1,
            "assembly_type": 1,  # 1=Main Assembly, 2=Sub Assembly
            "assembly_id": 1,    # main_assembly_id or sub_assembly_id
            "station_id": 1      # station_id
        }
        """
        try:
            data = json.loads(request.body)
            
            required_fields = ['vehicle_id', 'assembly_type', 'assembly_id', 'station_id']
            for field in required_fields:
                if field not in data:
                    return JsonResponse({
                        'status': 'error',
                        'message': f'{field} is required'
                    }, status=400)
            
            vehicle_id = data['vehicle_id']
            assembly_type = data['assembly_type']
            assembly_id = data['assembly_id']
            station_id = data['station_id']
            
            with connection.cursor() as cursor:
                # Get all assembly process records for this vehicle at this station
                cursor.execute("""
                    SELECT 
                        ap.component_id,
                        ap.status,
                        ap.torque_spec,
                        ap.start_time,
                        ap.end_time,
                        ap.created_at,
                        ap.updated_at,
                        cm.name as component_name,
                        cm.part_number,
                        cm.torque as target_torque
                    FROM assembly_process ap
                    LEFT JOIN component_mst cm ON ap.component_id = cm.id
                    WHERE ap.vehicle_id = %s 
                    AND ap.assembly_type = %s
                    AND ap.assembly_id = %s
                    AND ap.station_id = %s
                    ORDER BY ap.component_id, ap.created_at DESC
                """, [vehicle_id, assembly_type, assembly_id, station_id])
                
                records = cursor.fetchall()
                
                # Group by component_id to get the latest record for each component
                component_statuses = {}
                for record in records:
                    component_id = record[0]
                    
                    # Only take the first (latest) record for each component
                    if component_id not in component_statuses:
                        component_statuses[component_id] = {
                            'component_id': component_id,
                            'status': record[1],  # 1=scanned, 2=completed
                            'torque_spec': record[2],
                            'start_time': record[3],
                            'end_time': record[4],
                            'created_at': record[5],
                            'updated_at': record[6],
                            'component_name': record[7],
                            'part_number': record[8],
                            'target_torque': record[9]
                        }
                
                # Convert to list
                result_list = list(component_statuses.values())
                
                # Convert datetime objects to ISO format strings
                for item in result_list:
                    for key in ['start_time', 'end_time', 'created_at', 'updated_at']:
                        if item[key] and hasattr(item[key], 'isoformat'):
                            item[key] = item[key].isoformat()
                
                return JsonResponse({
                    'status': 'success',
                    'data': result_list
                })
                
        except json.JSONDecodeError:
            return JsonResponse({
                'status': 'error',
                'message': 'Invalid JSON format'
            }, status=400)
        except Exception as e:
            return JsonResponse({
                'status': 'error',
                'message': str(e)
            }, status=500)


class ComponentStatusByIDAPI(APIView):
    """
    API to get status for specific component
    """
    
    def post(self, request):
        """
        Get status for specific component
        Expected JSON body:
        {
            "vehicle_id": 1,
            "assembly_type": 1,
            "assembly_id": 1,
            "station_id": 1,
            "component_id": 1
        }
        """
        try:
            data = json.loads(request.body)
            
            required_fields = ['vehicle_id', 'assembly_type', 'assembly_id', 'station_id', 'component_id']
            for field in required_fields:
                if field not in data:
                    return JsonResponse({
                        'status': 'error',
                        'message': f'{field} is required'
                    }, status=400)
            
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        ap.id,
                        ap.status,
                        ap.torque_spec,
                        ap.start_time,
                        ap.end_time,
                        ap.created_at,
                        ap.updated_at,
                        cm.name as component_name,
                        cm.part_number,
                        cm.torque as target_torque
                    FROM assembly_process ap
                    LEFT JOIN component_mst cm ON ap.component_id = cm.id
                    WHERE ap.vehicle_id = %s 
                    AND ap.assembly_type = %s
                    AND ap.assembly_id = %s
                    AND ap.station_id = %s
                    AND ap.component_id = %s
                    ORDER BY ap.created_at DESC
                    LIMIT 1
                """, [
                    data['vehicle_id'],
                    data['assembly_type'],
                    data['assembly_id'],
                    data['station_id'],
                    data['component_id']
                ])
                
                record = cursor.fetchone()
                
                if record:
                    columns = [
                        'id', 'status', 'torque_spec', 'start_time', 'end_time',
                        'created_at', 'updated_at', 'component_name', 'part_number', 'target_torque'
                    ]
                    record_dict = dict(zip(columns, record))
                    
                    # Convert datetime objects to ISO format strings
                    for key in ['start_time', 'end_time', 'created_at', 'updated_at']:
                        if record_dict[key] and hasattr(record_dict[key], 'isoformat'):
                            record_dict[key] = record_dict[key].isoformat()
                    
                    return JsonResponse({
                        'status': 'success',
                        'data': record_dict
                    })
                else:
                    return JsonResponse({
                        'status': 'success',
                        'data': None,
                        'message': 'Component not yet scanned'
                    })
                    
        except json.JSONDecodeError:
            return JsonResponse({
                'status': 'error',
                'message': 'Invalid JSON format'
            }, status=400)
        except Exception as e:
            return JsonResponse({
                'status': 'error',
                'message': str(e)
            }, status=500)
