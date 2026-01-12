from django.db import connection
from django.http import JsonResponse
from django.views import View
from django.utils import timezone
import json
from rest_framework.views import APIView

class AssemblyProcessAPI(APIView):
    """
    Handles component scanning and torque recording
    Now supports automatic job_card_id propagation for the same vehicle
    """
    
    def post(self, request):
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
        Handle component scanning with automatic job_card_id propagation
        Updated logic:
        1. If component is already COMPLETED (status=2), check if job_card_id matches
        2. If new job_card_id is provided and doesn't match completed record, create new process
        3. If component is IN PROGRESS (status=1), allow update with new job_card_id if needed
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
        job_card_id = data.get('job_card_id')  # Optional: can be provided in request
        
        # Validate assembly_type
        if assembly_type not in [1, 2]:
            return JsonResponse({
                'status': 'error',
                'message': 'assembly_type must be 1 (Main Assembly) or 2 (Sub Assembly)'
            }, status=400)
        
        if not self.validate_component(component_id):
            return JsonResponse({
                'status': 'error',
                'message': 'Invalid or inactive component'
            }, status=400)
        
        if not self.validate_assembly_relationship(assembly_type, assembly_id, station_id, component_id, vehicle_id):
            return JsonResponse({
                'status': 'error',
                'message': 'Invalid combination of assembly, station, component, or vehicle'
            }, status=400)
        
        try:
            current_time = timezone.now()
            
            with connection.cursor() as cursor:
                # CHECK 1: Check if component already scanned
                cursor.execute("""
                    SELECT id, status, job_card_id 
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
                
                # Determine final job_card_id
                final_job_card_id = job_card_id
                job_card_source = "provided_in_request"
                
                if not final_job_card_id:
                    cursor.execute("""
                        SELECT job_card_id 
                        FROM assembly_process 
                        WHERE vehicle_id = %s 
                        AND job_card_id IS NOT NULL 
                        AND job_card_id != ''
                        ORDER BY created_at DESC
                        LIMIT 1
                    """, [vehicle_id])
                    
                    previous_job_card = cursor.fetchone()
                    
                    if previous_job_card:
                        final_job_card_id = previous_job_card[0]
                        job_card_source = "auto_propagated"
                        message = f"Job Card ID auto-populated from previous component: {final_job_card_id}"
                    else:
                        # No job_card_id provided and no previous job_card_id found
                        return JsonResponse({
                            'status': 'error',
                            'message': 'Job Card ID is required. Please provide job_card_id for the first component.'
                        }, status=400)
                else:
                    message = f"Job Card ID provided: {final_job_card_id}"
                
                # DECISION LOGIC: When to create new record vs use existing
                if existing_record:
                    existing_id, existing_status, existing_job_card = existing_record
                    
                    # CASE 1: Component is already completed (status=2)
                    if existing_status == 2:
                        # Check if job_card_id matches
                        if existing_job_card == final_job_card_id:
                            # Same job card, same process - don't allow re-scanning completed component
                            return JsonResponse({
                                'status': 'info',
                                'message': f'Component already completed for Job Card: {existing_job_card}. Please start a new assembly process with a new Job Card ID.',
                                'data': {
                                    'id': existing_id, 
                                    'status': existing_status,
                                    'job_card_id': existing_job_card
                                }
                            })
                        else:
                            # NEW job card for completed component - create new record
                            # This allows starting a new assembly process with a different job card
                            should_create_new = True
                            message = f'Starting new assembly process with Job Card: {final_job_card_id}'
                    
                    # CASE 2: Component is in progress (status=1)
                    elif existing_status == 1:
                        # If job_card_id is different, update the existing record with new job_card_id
                        if existing_job_card != final_job_card_id:
                            # Update the existing record with new job_card_id
                            cursor.execute("""
                                UPDATE assembly_process 
                                SET job_card_id = %s,
                                    updated_at = %s
                                WHERE id = %s
                                RETURNING id, status, job_card_id
                            """, [final_job_card_id, current_time, existing_id])
                            
                            updated_record = cursor.fetchone()
                            
                            if updated_record:
                                updated_id, updated_status, updated_job_card = updated_record
                                return JsonResponse({
                                    'status': 'info',
                                    'message': f'Component already scanned. Updated Job Card ID to: {final_job_card_id}',
                                    'data': {
                                        'id': updated_id, 
                                        'status': updated_status,
                                        'job_card_id': updated_job_card
                                    }
                                })
                        
                        # If job_card_id matches, return existing record
                        return JsonResponse({
                            'status': 'info',
                            'message': 'Component already scanned. Please enter torque value.',
                            'data': {
                                'id': existing_id, 
                                'status': existing_status,
                                'job_card_id': existing_job_card
                            }
                        })
                else:
                    # No existing record found - always create new
                    should_create_new = True
                
                # CREATE NEW RECORD (if needed)
                if should_create_new:
                    # Insert new record with job_card_id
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
                            status,
                            job_card_id
                        ) VALUES (
                            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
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
                        1,  # status=1 (component scanned)
                        final_job_card_id
                    ])
                    
                    record_id = cursor.fetchone()[0]
                    
                    # Fetch the complete record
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
                    
                    # Get column names
                    cursor.execute("""
                        SELECT column_name 
                        FROM information_schema.columns 
                        WHERE table_name = 'assembly_process' 
                        ORDER BY ordinal_position
                    """)
                    columns = [col[0] for col in cursor.fetchall()]
                    columns.extend(['component_name', 'part_number'])
                    
                    response_data = dict(zip(columns, record))
                    
                    # Convert datetime objects to ISO format strings
                    for key, value in response_data.items():
                        if hasattr(value, 'isoformat'):
                            response_data[key] = value.isoformat()
                    
                    return JsonResponse({
                        'status': 'success',
                        'message': f'Component scanned successfully. {message}',
                        'data': response_data,
                        'job_card_info': {
                            'job_card_id': final_job_card_id,
                            'source': job_card_source
                        }
                    })
                else:
                    # Should not reach here, but just in case
                    return JsonResponse({
                        'status': 'error',
                        'message': 'Unexpected condition in component scanning logic'
                    }, status=500)
                    
        except Exception as e:
            return JsonResponse({
                'status': 'error',
                'message': f'Failed to record component scan: {str(e)}'
            }, status=500)
    
    def handle_torque_recording(self, data):
        """
        Handle torque recording
        Job card ID can be updated here if not already set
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
        job_card_id = data.get('job_card_id')  # Optional: can update job_card_id during torque
        
        try:
            current_time = timezone.now()
            
            with connection.cursor() as cursor:
                # Get current record
                cursor.execute("""
                    SELECT id, status, torque_spec, job_card_id, vehicle_id
                    FROM assembly_process 
                    WHERE id = %s
                """, [record_id])
                
                record = cursor.fetchone()
                
                if not record:
                    return JsonResponse({
                        'status': 'error',
                        'message': 'Record not found'
                    }, status=404)
                
                current_id, current_status, current_torque, existing_job_card, vehicle_id = record
                
                if current_torque is not None:
                    return JsonResponse({
                        'status': 'error',
                        'message': f'Torque already recorded: {current_torque}'
                    }, status=400)
                
                if current_status != 1:
                    return JsonResponse({
                        'status': 'error',
                        'message': f'Cannot record torque. Current status is {current_status}, expected status 1'
                    }, status=400)
                
                # Determine final job_card_id
                final_job_card_id = existing_job_card
                job_card_source = "existing"
                
                # If job_card_id is provided and different from existing
                if job_card_id and job_card_id != existing_job_card:
                    final_job_card_id = job_card_id
                    job_card_source = "updated_during_torque"
                    
                    # Also update job_card_id for other pending components of same vehicle
                    cursor.execute("""
                        UPDATE assembly_process 
                        SET job_card_id = %s,
                            updated_at = %s
                        WHERE vehicle_id = %s 
                        AND status = 1  -- Only update in-progress components
                        AND (job_card_id IS NULL OR job_card_id = '')
                    """, [job_card_id, current_time, vehicle_id])
                
                # Update the torque record
                update_fields = []
                params = []
                
                update_fields.append("torque_spec = %s")
                params.append(torque_spec)
                
                update_fields.append("end_time = %s")
                params.append(current_time)
                
                update_fields.append("updated_at = %s")
                params.append(current_time)
                
                update_fields.append("status = %s")
                params.append(2)
                
                if tool_id:
                    update_fields.append("tool_id = %s")
                    params.append(tool_id)
                
                # Update job_card_id if changed
                if job_card_source == "updated_during_torque":
                    update_fields.append("job_card_id = %s")
                    params.append(final_job_card_id)
                
                params.append(record_id)
                
                update_query = f"""
                    UPDATE assembly_process 
                    SET {', '.join(update_fields)}
                    WHERE id = %s 
                    RETURNING *
                """
                
                cursor.execute(update_query, params)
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
                
                response_message = 'Torque recorded successfully'
                if job_card_source == "updated_during_torque":
                    response_message += f'. Job Card ID updated to: {final_job_card_id}'
                
                return JsonResponse({
                    'status': 'success',
                    'message': response_message,
                    'data': response_data,
                    'job_card_info': {
                        'job_card_id': final_job_card_id,
                        'source': job_card_source
                    }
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
        Validate that the component is valid for this vehicle, assembly, and station
        """
        try:
            with connection.cursor() as cursor:
                if assembly_type == 1:  # Main Assembly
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
                    cursor.execute("""
                        SELECT 1 
                        FROM vehicle_mst vm
                        INNER JOIN sub_assembly_station_mapping sasm ON vm.id = sasm.vehicle_id
                        INNER JOIN sub_assembly_station_mapping_component sasmc ON sasm.id = sasmc.sub_assembly_station_mapping
                        WHERE vm.id = %s 
                        AND sasm.station_id = %s
                        AND sasmc.component = %s
                        AND vm.is_active = true
                    """, [vehicle_id, station_id, component_id])
                
                return cursor.fetchone() is not None
                
        except Exception:
            return False


class GetJobCardForVehicleAPI(APIView):
    """
    API to get the job card ID being used for a specific vehicle
    Useful for frontend to show current job card ID
    """
    def post(self, request):
        try:
            data = json.loads(request.body)
            vehicle_id = data.get('vehicle_id')
            
            if not vehicle_id:
                return JsonResponse({
                    'status': 'error',
                    'message': 'vehicle_id is required'
                }, status=400)
            
            with connection.cursor() as cursor:
                # Get the most recent job_card_id for this vehicle
                cursor.execute("""
                    SELECT 
                        job_card_id,
                        COUNT(*) as total_components,
                        SUM(CASE WHEN status = 2 THEN 1 ELSE 0 END) as completed_components,
                        MAX(created_at) as last_updated
                    FROM assembly_process 
                    WHERE vehicle_id = %s 
                    AND job_card_id IS NOT NULL
                    AND job_card_id != ''
                    GROUP BY job_card_id
                    ORDER BY last_updated DESC
                    LIMIT 1
                """, [vehicle_id])
                
                result = cursor.fetchone()
                
                if result:
                    job_card_id, total_components, completed_components, last_updated = result
                    
                    # Get all components using this job card for this vehicle
                    cursor.execute("""
                        SELECT 
                            ap.id,
                            ap.component_id,
                            cm.name as component_name,
                            ap.status,
                            ap.torque_spec,
                            ap.created_at
                        FROM assembly_process ap
                        LEFT JOIN component_mst cm ON ap.component_id = cm.id
                        WHERE ap.vehicle_id = %s 
                        AND ap.job_card_id = %s
                        ORDER BY ap.created_at DESC
                    """, [vehicle_id, job_card_id])
                    
                    components = cursor.fetchall()
                    component_list = []
                    
                    for comp in components:
                        component_list.append({
                            'id': comp[0],
                            'component_id': comp[1],
                            'component_name': comp[2],
                            'status': comp[3],
                            'torque_spec': comp[4],
                            'created_at': comp[5].isoformat() if comp[5] else None
                        })
                    
                    return JsonResponse({
                        'status': 'success',
                        'data': {
                            'job_card_id': job_card_id,
                            'total_components': total_components,
                            'completed_components': completed_components,
                            'last_updated': last_updated.isoformat() if last_updated else None,
                            'components': component_list
                        }
                    })
                else:
                    return JsonResponse({
                        'status': 'success',
                        'data': None,
                        'message': 'No job card ID found for this vehicle'
                    })
                    
        except Exception as e:
            return JsonResponse({
                'status': 'error',
                'message': str(e)
            }, status=500)


class ComponentStatusByIDAPI(APIView):

    def post(self, request):
        try:
            data = json.loads(request.body)
            
            required_fields = ['vehicle_id', 'assembly_type', 'assembly_id', 'station_id', 'component_id']
            for field in required_fields:
                if field not in data:
                    return JsonResponse({
                        'status': 'error',
                        'message': f'{field} is required'
                    }, status=400)
            
            # Get job_card_id from request (optional)
            job_card_id = data.get('job_card_id')
            
            with connection.cursor() as cursor:
                # Base query without job_card_id filter
                base_query = """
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
                        cm.torque as target_torque,
                        ap.job_card_id
                    FROM assembly_process ap
                    LEFT JOIN component_mst cm ON ap.component_id = cm.id
                    WHERE ap.vehicle_id = %s 
                    AND ap.assembly_type = %s
                    AND ap.assembly_id = %s
                    AND ap.station_id = %s
                    AND ap.component_id = %s
                """
                
                query_params = [
                    data['vehicle_id'],
                    data['assembly_type'],
                    data['assembly_id'],
                    data['station_id'],
                    data['component_id']
                ]
                
                # If job_card_id is provided, filter by it
                if job_card_id:
                    base_query += " AND ap.job_card_id = %s"
                    query_params.append(job_card_id)
                
                # Always get the latest record
                base_query += " ORDER BY ap.created_at DESC LIMIT 1"
                
                cursor.execute(base_query, query_params)
                
                record = cursor.fetchone()
                
                if record:
                    columns = [
                        'id', 'status', 'torque_spec', 'start_time', 'end_time',
                        'created_at', 'updated_at', 'component_name', 'part_number', 
                        'target_torque', 'job_card_id'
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
                        'message': 'Component not yet scanned' + (f' for job card {job_card_id}' if job_card_id else '')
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


class AssemblyLossAPI(APIView):
    """
    API to handle assembly losses when timer completes but not all components are completed
    """
    
    def get(self, request):
        """
        GET method to fetch all loss types for dropdown
        """
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id, loss_name 
                    FROM loss_type 
                    ORDER BY loss_name
                """)
                
                loss_types = cursor.fetchall()
                loss_types_list = []
                
                for loss_type in loss_types:
                    loss_types_list.append({
                        'id': loss_type[0],
                        'loss_name': loss_type[1]
                    })
                
                return JsonResponse({
                    'status': 'success',
                    'data': loss_types_list
                })
                
        except Exception as e:
            return JsonResponse({
                'status': 'error',
                'message': f'Failed to fetch loss types: {str(e)}'
            }, status=500)
    
    def post(self, request):
        """
        POST method to record an assembly loss
        """
        try:
            data = json.loads(request.body)
            
            required_fields = ['loss_type_id', 'station', 'job_card_id', 'assembly_type']
            
            for field in required_fields:
                if field not in data:
                    return JsonResponse({
                        'status': 'error',
                        'message': f'{field} is required'
                    }, status=400)
            
            loss_type_id = data.get('loss_type_id')
            remarks = data.get('remarks', '')
            station = data.get('station')
            job_card_id = data.get('job_card_id')
            assembly_type = data.get('assembly_type')
            
            # Validate assembly_type
            if assembly_type not in [1, 2]:
                return JsonResponse({
                    'status': 'error',
                    'message': 'assembly_type must be 1 (Main Assembly) or 2 (Sub Assembly)'
                }, status=400)
            
            # Validate loss_type exists
            if not self.validate_loss_type(loss_type_id):
                return JsonResponse({
                    'status': 'error',
                    'message': 'Invalid loss type'
                }, status=400)
            
            # Validate station based on assembly_type
            if not self.validate_station(assembly_type, station):
                return JsonResponse({
                    'status': 'error',
                    'message': f'Invalid station for assembly type {assembly_type}'
                }, status=400)
            
            current_time = timezone.now()
            
            with connection.cursor() as cursor:
                # Check if similar loss already recorded recently (within last 5 minutes)
                # to prevent duplicate entries
                cursor.execute("""
                    SELECT id 
                    FROM assembly_losses 
                    WHERE station = %s 
                    AND job_card_id = %s 
                    AND assembly_type = %s
                    AND loss_type_id = %s
                    AND created_at > %s
                    LIMIT 1
                """, [station, job_card_id, assembly_type, loss_type_id, 
                      current_time - timezone.timedelta(minutes=5)])
                
                if cursor.fetchone():
                    return JsonResponse({
                        'status': 'info',
                        'message': 'Similar loss already recorded recently'
                    })
                
                # Insert the loss record
                cursor.execute("""
                    INSERT INTO assembly_losses (
                        loss_type_id,
                        remarks,
                        station,
                        job_card_id,
                        assembly_type,
                        created_at,
                        updated_at
                    ) VALUES (
                       %s, %s, %s, %s, %s, %s, %s
                    )
                    RETURNING id
                """, [
                    loss_type_id,
                    remarks,
                    station,
                    job_card_id,
                    assembly_type,
                    current_time,
                    current_time
                ])
                
                loss_record_id = cursor.fetchone()[0]
                
                # Get the complete record
                cursor.execute("""
                    SELECT 
                        al.*,
                        lt.loss_name
                    FROM assembly_losses al
                    LEFT JOIN loss_type lt ON al.loss_type_id = lt.id
                    WHERE al.id = %s
                """, [loss_record_id])
                
                record = cursor.fetchone()
                
                # Get column names
                cursor.execute("""
                    SELECT column_name 
                    FROM information_schema.columns 
                    WHERE table_name = 'assembly_losses' 
                    ORDER BY ordinal_position
                """)
                columns = [col[0] for col in cursor.fetchall()]
                columns.append('loss_name')
                
                response_data = dict(zip(columns, record))
                
                # Convert datetime objects to ISO format strings
                for key, value in response_data.items():
                    if hasattr(value, 'isoformat'):
                        response_data[key] = value.isoformat()
                
                return JsonResponse({
                    'status': 'success',
                    'message': 'Assembly loss recorded successfully',
                    'data': response_data
                })
                
        except json.JSONDecodeError:
            return JsonResponse({
                'status': 'error',
                'message': 'Invalid JSON format'
            }, status=400)
        except Exception as e:
            return JsonResponse({
                'status': 'error',
                'message': f'Failed to record assembly loss: {str(e)}'
            }, status=500)
    
    def validate_loss_type(self, loss_type_id):
        """
        Validate that loss type exists and is active
        """
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 1 
                    FROM loss_type 
                    WHERE id = %s 
                """, [loss_type_id])
                return cursor.fetchone() is not None
        except Exception:
            return False
    
    def validate_station(self, assembly_type, station_id):
        """
        Validate that station exists based on assembly type
        """
        try:
            with connection.cursor() as cursor:
                if assembly_type == 1:  # Main Assembly
                    cursor.execute("""
                        SELECT 1 
                        FROM station_mst 
                        WHERE id = %s 
                        AND is_active = true
                    """, [station_id])
                else:  # Sub Assembly
                    cursor.execute("""
                        SELECT 1 
                        FROM sub_assembly_station_mst 
                        WHERE id = %s 
                        AND is_active = true
                    """, [station_id])
                
                return cursor.fetchone() is not None
        except Exception:
            return False


class CheckAssemblyCompletionAPI(APIView):
    """
    API to check if all components are completed for a vehicle at a station
    Used to determine if loss should be recorded when timer ends
    """
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            
            # Updated required fields to include job_card_id
            required_fields = ['vehicle_id', 'assembly_type', 'station_id', 'job_card_id']
            
            for field in required_fields:
                if field not in data:
                    return JsonResponse({
                        'status': 'error',
                        'message': f'{field} is required'
                    }, status=400)
            
            vehicle_id = data.get('vehicle_id')
            assembly_type = data.get('assembly_type')
            station_id = data.get('station_id')
            job_card_id = data.get('job_card_id')
            
            if assembly_type not in [1, 2]:
                return JsonResponse({
                    'status': 'error',
                    'message': 'assembly_type must be 1 (Main Assembly) or 2 (Sub Assembly)'
                }, status=400)
            
            with connection.cursor() as cursor:
                if assembly_type == 1:  # Main Assembly
                    # Get total components for this vehicle at this station
                    cursor.execute("""
                        SELECT COUNT(*) as total_components
                        FROM vehicle_mst vm
                        INNER JOIN main_assembly_station_mapping masm ON vm.id = masm.vehicle_id
                        INNER JOIN station_mapping_component smc ON masm.id = smc.station_mapping_id
                        INNER JOIN component_mst cm ON smc.component = cm.id
                        WHERE vm.id = %s 
                        AND masm.station = %s
                        AND cm.is_active = true
                    """, [vehicle_id, station_id])
                else:  # Sub Assembly
                    cursor.execute("""
                        SELECT COUNT(*) as total_components
                        FROM vehicle_mst vm
                        INNER JOIN sub_assembly_station_mapping sasm ON vm.id = sasm.vehicle_id
                        INNER JOIN sub_assembly_station_mapping_component sasmc ON sasm.id = sasmc.sub_assembly_station_mapping
                        INNER JOIN component_mst cm ON sasmc.component = cm.id
                        WHERE vm.id = %s 
                        AND sasm.station_id = %s
                        AND cm.is_active = true
                    """, [vehicle_id, station_id])
                
                total_result = cursor.fetchone()
                total_components = total_result[0] if total_result else 0
                
                # Get completed components from assembly_process FOR SPECIFIC JOB CARD
                cursor.execute("""
                    SELECT COUNT(DISTINCT component_id) as completed_components
                    FROM assembly_process 
                    WHERE vehicle_id = %s 
                    AND assembly_type = %s
                    AND station_id = %s
                    AND job_card_id = %s  -- FILTER BY JOB CARD ID
                    AND status = 2  -- Completed status
                """, [vehicle_id, assembly_type, station_id, job_card_id])
                
                completed_result = cursor.fetchone()
                completed_components = completed_result[0] if completed_result else 0
                
                # Check if all components are completed FOR THIS JOB CARD
                all_completed = (total_components > 0) and (completed_components >= total_components)
                
                return JsonResponse({
                    'status': 'success',
                    'data': {
                        'total_components': total_components,
                        'completed_components': completed_components,
                        'all_completed': all_completed,
                        'pending_components': total_components - completed_components,
                        'job_card_id': job_card_id  # Return the job card ID for reference
                    }
                })
                
        except json.JSONDecodeError:
            return JsonResponse({
                'status': 'error',
                'message': 'Invalid JSON format'
            }, status=400)
        except Exception as e:
            return JsonResponse({
                'status': 'error',
                'message': f'Failed to check assembly completion: {str(e)}'
            }, status=500)


class GetStationJobCardInfoAPI(APIView):
    """
    API to get station and job card information for a vehicle
    Useful for pre-filling the loss recording form
    """
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            vehicle_id = data.get('vehicle_id')
            assembly_type = data.get('assembly_type')
            
            if not vehicle_id or not assembly_type:
                return JsonResponse({
                    'status': 'error',
                    'message': 'vehicle_id and assembly_type are required'
                }, status=400)
            
            if assembly_type not in [1, 2]:
                return JsonResponse({
                    'status': 'error',
                    'message': 'assembly_type must be 1 (Main Assembly) or 2 (Sub Assembly)'
                }, status=400)
            
            with connection.cursor() as cursor:
                # Get the most recent job_card_id used for this vehicle
                cursor.execute("""
                    SELECT job_card_id
                    FROM assembly_process 
                    WHERE vehicle_id = %s 
                    AND assembly_type = %s
                    AND job_card_id IS NOT NULL
                    AND job_card_id != ''
                    ORDER BY created_at DESC
                    LIMIT 1
                """, [vehicle_id, assembly_type])
                
                job_card_result = cursor.fetchone()
                job_card_id = job_card_result[0] if job_card_result else None
                
                # Get the station ID being worked on
                if assembly_type == 1:  # Main Assembly
                    cursor.execute("""
                        SELECT masm.station as station_id,
                               sm.station_name
                        FROM main_assembly_station_mapping masm
                        LEFT JOIN station_mst sm ON masm.station = sm.id
                        WHERE masm.vehicle_id = %s
                        ORDER BY masm.created_at DESC
                        LIMIT 1
                    """, [vehicle_id])
                else:  # Sub Assembly
                    cursor.execute("""
                        SELECT sasm.station_id,
                               sasm_station.name as station_name
                        FROM sub_assembly_station_mapping sasm
                        LEFT JOIN sub_assembly_station_mst sasm_station ON sasm.station_id = sasm_station.id
                        WHERE sasm.vehicle_id = %s
                        ORDER BY sasm.created_at DESC
                        LIMIT 1
                    """, [vehicle_id])
                
                station_result = cursor.fetchone()
                
                if station_result:
                    station_id, station_name = station_result
                    
                    return JsonResponse({
                        'status': 'success',
                        'data': {
                            'station_id': station_id,
                            'station_name': station_name,
                            'job_card_id': job_card_id,
                            'vehicle_id': vehicle_id,
                            'assembly_type': assembly_type
                        }
                    })
                else:
                    return JsonResponse({
                        'status': 'error',
                        'message': 'No active station found for this vehicle'
                    }, status=404)
                
        except Exception as e:
            return JsonResponse({
                'status': 'error',
                'message': str(e)
            }, status=500)