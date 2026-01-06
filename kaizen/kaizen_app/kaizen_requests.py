import json
from django.db import connection, transaction
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from kaizen.response import *
class KaizenRequestListView(generics.GenericAPIView):
    def get(self, request, *args, **kwargs):
       
        # designation = request.data.get("designation")
        # user_id = request.data.get("user_id")
        # department_id = request.data.get("department_id")
        params = []
        base_query = """
            SELECT
                kr.id,
                kr.request_id,
                kr.title,
                kr.station_name,
                kr.assembly_line,
                kr.issue_description,
                kr.poka_yoke_description,
                kr.reason_for_implementation,
                kr.program,
                kr.customer_part_number,
                kr.date_of_origination,
                kr.department AS department,
                d.department_name AS department_name,
                kr.initiator AS initiator,
                u.username AS initiator_name,
                kr.feasibility_status,
                kr.feasibility_reason,
                kr.cost_estimate,
                kr.cost_currency,
                kr.cost_justification,
                kr.spare_cost_included,
                kr.requires_process_addition,
                kr.requires_manpower_addition,
                kr.status,
                kr.current_stage,
                kr.rejection_reason,
                kr.rejected_by,
                kr.rejected_by_department,
                kr.created_at,
                kr.updated_at
            FROM kaizen_request kr
            LEFT JOIN department_mst d ON d.department_id = kr.department
            LEFT JOIN users_mst u ON u.id = kr.initiator
            WHERE 1=1
        """

        role_filter = ""

        # if designation and designation.upper() == "INITIATOR":
        #     role_filter = " AND kr.initiator_id = %s"
        #     params.append(user_id)

        # elif designation and designation.upper() == "MANAGER":
        #     role_filter = """
        #         AND (
        #             (kr.status = 'PENDING_OWN_MANAGER' AND kr.department_id = %s)
        #             OR kr.status = 'PENDING_CROSS_MANAGER'
        #             OR kr.status IN ('APPROVED', 'REJECTED')
        #             OR kr.initiator_id = %s
        #         )
        #     """
        #     params.extend([department_id, user_id])

        # elif designation and designation.upper() == "HOD":
        #     role_filter = """
        #         AND (
        #             (kr.status = 'PENDING_OWN_HOD' AND kr.department_id = %s)
        #             OR kr.status = 'PENDING_CROSS_HOD'
        #             OR kr.status IN ('APPROVED', 'REJECTED')
        #             OR kr.initiator_id = %s
        #         )
        #     """
        #     params.extend([department_id, user_id])

        # elif designation and designation.upper() == "AGM":
        #     role_filter = """
        #         AND (
        #             kr.status IN ('PENDING_AGM', 'PENDING_GM', 'APPROVED', 'REJECTED')
        #             OR kr.initiator_id = %s
        #         )
        #     """
        #     params.append(user_id)

        # elif designation and designation.upper() == "GM":
        #     role_filter = """
        #         AND (
        #             kr.status IN ('PENDING_GM', 'APPROVED', 'REJECTED')
        #             OR kr.initiator_id = %s
        #         )
        #     """
        #     params.append(user_id)

        # elif designation and designation.upper() == "ADMIN":
        #     role_filter = ""

        # final_query = f"""
        #     {base_query}
        #     {role_filter}
        #     ORDER BY kr.id ASC
        # """
        final_query = f"""
            {base_query}
            ORDER BY kr.id ASC
        """

        with connection.cursor() as cursor:
            cursor.execute(final_query, params)
            columns = [col[0] for col in cursor.description]
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]

        return Response(results)
    
# ADD Kaizen Requests ::
class ADDKaizenRequest(APIView):
    def post(self, request, *args, **kwargs):
        data = request.data

        # Generate request_id: KZ-{year}-{001}
        year = timezone.now().year
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT request_id FROM kaizen_request 
                WHERE request_id LIKE %s 
                ORDER BY id DESC 
                LIMIT 1
            """, [f'KZ-{year}-%'])
            row = cursor.fetchone()
            if row:
                try:
                    last_num = int(row[0].split('-')[-1])
                    new_num = last_num + 1
                except (ValueError, IndexError):
                    new_num = 1
            else:
                new_num = 1
            request_id = f'KZ-{year}-{new_num:03d}'

        expected_benefits = json.dumps(data.get('expected_benefits', []))
        effect_of_changes = json.dumps(data.get('effect_of_changes', []))

        insert_query = """
            INSERT INTO kaizen_request (
                request_id, title, station_name, assembly_line,
                issue_description, poka_yoke_description, reason_for_implementation,
                program, customer_part_number, date_of_origination,
                department, feasibility_status, feasibility_reason,
                expected_benefits, effect_of_changes,
                cost_estimate, cost_currency, cost_justification,
                spare_cost_included, requires_process_addition, requires_manpower_addition,
                initiator, status, current_stage, created_at, updated_at
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, 'PENDING_OWN_HOD', 'OWN_HOD', NOW(), NOW()
            ) RETURNING id
        """

        params = [
            request_id,
            data.get('title'),
            data.get('station_name'),
            data.get('assembly_line'),
            data.get('issue_description'),
            data.get('poka_yoke_description'),
            data.get('reason_for_implementation'),
            data.get('program'),
            data.get('customer_part_number'),
            data.get('date_of_origination'),
            data.get('department'),
            data.get('feasibility_status'),
            data.get('feasibility_reason'),
            expected_benefits,           
            effect_of_changes,      
            data.get('cost_estimate'),
            data.get('cost_currency'),
            data.get('cost_justification'),
            data.get('spare_cost_included', False),
            data.get('requires_process_addition', False),
            data.get('requires_manpower_addition', False),
            data.get('initiator')   
        ]

        try:
            with transaction.atomic(), connection.cursor() as cursor:

                cursor.execute(insert_query, params)
                new_id = cursor.fetchone()[0]
                cursor.execute("SELECT * FROM kaizen_request WHERE id = %s", [new_id])
                columns = [col[0] for col in cursor.description]
                result = dict(zip(columns, cursor.fetchone()))
                result['expected_benefits'] = json.loads(result['expected_benefits'])
                result['effect_of_changes'] = json.loads(result['effect_of_changes'])

        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

        return ApiResponse.created('Kaizen Request sent successfully',"type_1",result)


class KaizenRequestDetailView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        query = """
            SELECT
                kr.id, kr.request_id, kr.title, kr.station_name, kr.assembly_line,
                kr.issue_description, kr.poka_yoke_description, kr.reason_for_implementation,
                kr.program, kr.customer_part_number, kr.date_of_origination,
                kr.department_id, d.display_name AS department_name,
                kr.initiator_id, CONCAT(u.first_name, ' ', u.last_name) AS initiator_name,
                kr.feasibility_status, kr.feasibility_reason,
                kr.expected_benefits, kr.effect_of_changes,
                kr.cost_estimate, kr.cost_currency, kr.cost_justification,
                kr.spare_cost_included, kr.requires_process_addition, kr.requires_manpower_addition,
                kr.status, kr.current_stage, kr.rejection_reason,
                kr.rejected_by, kr.rejected_by_department,
                kr.created_at, kr.updated_at
            FROM kaizen_requests_kaizenrequest kr
            LEFT JOIN departments_department d ON d.id = kr.department_id
            LEFT JOIN auth_user u ON u.id = kr.initiator_id
            WHERE kr.id = %s
        """
        with connection.cursor() as cursor:
            cursor.execute(query, [pk])
            row = cursor.fetchone()
            if not row:
                return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
            columns = [col[0] for col in cursor.description]
            result = dict(zip(columns, row))

        return Response(result)

    def put(self, request, pk, *args, **kwargs):
        return self._update(request, pk)

    def patch(self, request, pk, *args, **kwargs):
        return self._update(request, pk, partial=True)

    def _update(self, request, pk, partial=False):
        data = request.data
        set_clauses = []
        params = []

        allowed_fields = [
            'title', 'station_name', 'assembly_line',
            'issue_description', 'poka_yoke_description', 'reason_for_implementation',
            'program', 'customer_part_number', 'date_of_origination',
            'department_id', 'feasibility_status', 'feasibility_reason',
            'expected_benefits', 'effect_of_changes',
            'cost_estimate', 'cost_currency', 'cost_justification',
            'spare_cost_included', 'requires_process_addition', 'requires_manpower_addition'
        ]

        for field in allowed_fields:
            if field in data:
                set_clauses.append(f"{field} = %s")
                params.append(data[field])

        if not set_clauses:
            return Response({"detail": "No valid fields to update"}, status=status.HTTP_400_BAD_REQUEST)

        set_clauses.append("updated_at = NOW()")
        params.append(pk)

        query = f"""
            UPDATE kaizen_requests_kaizenrequest
            SET {', '.join(set_clauses)}
            WHERE id = %s
        """

        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute(query, params)

            # Fetch updated record
            cursor.execute("SELECT * FROM kaizen_requests_kaizenrequest WHERE id = %s", [pk])
            row = cursor.fetchone()
            columns = [col[0] for col in cursor.description]
            result = dict(zip(columns, row))

        return Response(result)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def submit_request(request, pk):
    user_id = request.user.id

    # Step 1: Fetch the KaizenRequest and verify ownership and status
    select_query = """
        SELECT *
        FROM kaizen_requests_kaizenrequest
        WHERE id = %s AND initiator_id = %s
    """
    with connection.cursor() as cursor:
        cursor.execute(select_query, [pk, user_id])
        row = cursor.fetchone()
        if not row:
            return Response({'error': 'Request not found'}, status=404)
        
        columns = [col[0] for col in cursor.description]
        kaizen = dict(zip(columns, row))

    if kaizen['status'] != 'DRAFT':
        return Response({'error': 'Request already submitted'}, status=400)

    # Step 2: Update status and current_stage
    update_query = """
        UPDATE kaizen_requests_kaizenrequest
        SET status = 'PENDING_OWN_MANAGER',
            current_stage = 'OWN_MANAGER',
            updated_at = NOW()
        WHERE id = %s AND initiator_id = %s
    """
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(update_query, [pk, user_id])

    # Step 3: Fetch updated record to return
    with connection.cursor() as cursor:
        cursor.execute(select_query, [pk, user_id])
        row = cursor.fetchone()
        columns = [col[0] for col in cursor.description]
        updated_kaizen = dict(zip(columns, row))

    return Response(updated_kaizen)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_requests(request):
    user_id = request.user.id

    query = """
        SELECT
            kr.id,
            kr.request_id,
            kr.title,
            kr.station_name,
            kr.assembly_line,
            kr.issue_description,
            kr.poka_yoke_description,
            kr.reason_for_implementation,
            kr.program,
            kr.customer_part_number,
            kr.date_of_origination,
            kr.department_id,
            d.display_name AS department_name,
            kr.initiator_id,
            CONCAT(u.first_name, ' ', u.last_name) AS initiator_name,
            kr.feasibility_status,
            kr.feasibility_reason,
            kr.expected_benefits,
            kr.effect_of_changes,
            kr.cost_estimate,
            kr.cost_currency,
            kr.cost_justification,
            kr.spare_cost_included,
            kr.requires_process_addition,
            kr.requires_manpower_addition,
            kr.status,
            kr.current_stage,
            kr.rejection_reason,
            kr.rejected_by,
            kr.rejected_by_department,
            kr.created_at,
            kr.updated_at
        FROM kaizen_requests_kaizenrequest kr
        LEFT JOIN departments_department d ON d.id = kr.department_id
        LEFT JOIN auth_user u ON u.id = kr.initiator_id
        WHERE kr.initiator_id = %s
        ORDER BY kr.created_at DESC
    """

    with connection.cursor() as cursor:
        cursor.execute(query, [user_id])
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        results = [dict(zip(columns, row)) for row in rows]

    return Response(results)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def pending_approvals(request):
    user = request.user
    params = []
    
    base_query = """
        SELECT
            kr.id,
            kr.request_id,
            kr.title,
            kr.station_name,
            kr.assembly_line,
            kr.issue_description,
            kr.poka_yoke_description,
            kr.reason_for_implementation,
            kr.program,
            kr.customer_part_number,
            kr.date_of_origination,
            kr.department_id,
            d.display_name AS department_name,
            kr.initiator_id,
            CONCAT(u.first_name, ' ', u.last_name) AS initiator_name,
            kr.feasibility_status,
            kr.feasibility_reason,
            kr.expected_benefits,
            kr.effect_of_changes,
            kr.cost_estimate,
            kr.cost_currency,
            kr.cost_justification,
            kr.spare_cost_included,
            kr.requires_process_addition,
            kr.requires_manpower_addition,
            kr.status,
            kr.current_stage,
            kr.rejection_reason,
            kr.rejected_by,
            kr.rejected_by_department,
            kr.created_at,
            kr.updated_at
        FROM kaizen_requests_kaizenrequest kr
        LEFT JOIN departments_department d ON d.id = kr.department_id
        LEFT JOIN auth_user u ON u.id = kr.initiator_id
        WHERE 1=1
    """

    # Role-based filtering
    if user.role == 'HOD' and user.department_id:
        role_filter = """
            AND (
                (kr.status = 'PENDING_OWN_HOD' AND kr.department_id = %s) OR
                kr.status = 'PENDING_CROSS_HOD'
            )
        """
        params.append(user.department_id)
    elif user.role == 'MANAGER' and user.department_id:
        role_filter = """
            AND (
                (kr.status = 'PENDING_OWN_MANAGER' AND kr.department_id = %s) OR
                kr.status = 'PENDING_CROSS_MANAGER'
            )
        """
        params.append(user.department_id)
    elif user.role == 'AGM':
        role_filter = "AND kr.status = 'PENDING_AGM'"
    elif user.role == 'GM':
        role_filter = "AND kr.status = 'PENDING_GM'"
    else:
        # No pending approvals for other roles
        return Response([])

    final_query = f"{base_query} {role_filter} ORDER BY kr.created_at DESC"

    with connection.cursor() as cursor:
        cursor.execute(final_query, params)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        results = [dict(zip(columns, row)) for row in rows]

    return Response(results)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_by_request_id(request, request_id):
    query = """
        SELECT
            kr.id,
            kr.request_id,
            kr.title,
            kr.station_name,
            kr.assembly_line,
            kr.issue_description,
            kr.poka_yoke_description,
            kr.reason_for_implementation,
            kr.program,
            kr.customer_part_number,
            kr.date_of_origination,
            kr.department_id,
            d.display_name AS department_name,
            kr.initiator_id,
            CONCAT(u.first_name, ' ', u.last_name) AS initiator_name,
            kr.feasibility_status,
            kr.feasibility_reason,
            kr.expected_benefits,
            kr.effect_of_changes,
            kr.cost_estimate,
            kr.cost_currency,
            kr.cost_justification,
            kr.spare_cost_included,
            kr.requires_process_addition,
            kr.requires_manpower_addition,
            kr.status,
            kr.current_stage,
            kr.rejection_reason,
            kr.rejected_by,
            kr.rejected_by_department,
            kr.created_at,
            kr.updated_at
        FROM kaizen_requests_kaizenrequest kr
        LEFT JOIN departments_department d ON d.id = kr.department_id
        LEFT JOIN auth_user u ON u.id = kr.initiator_id
        WHERE kr.request_id = %s
        LIMIT 1
    """

    with connection.cursor() as cursor:
        cursor.execute(query, [request_id])
        row = cursor.fetchone()
        if not row:
            return Response({'error': 'Request not found'}, status=status.HTTP_404_NOT_FOUND)

        columns = [col[0] for col in cursor.description]
        kaizen = dict(zip(columns, row))

    return Response(kaizen)
