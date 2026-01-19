from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.db import connection, transaction
from django.core.exceptions import ObjectDoesNotExist
from django.utils.timezone import now
import json
from django.utils import timezone
from kaizen.response  import *

# Create Audit LOG ::
def create_audit_log(
    request_id: int,
    user_id: int,
    action: str,
    details: str,
    ip_address: str = None,
    user_agent: str = None
) -> None:
    """
    Inserts an audit log record into audit_logs table.
    """

    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO audit_logs (
                    kaizen_request,
                    "user",          -- ← double quotes added here
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    request_id,
                    user_id,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    timezone.now()
                ]
            )

# Get Kaizen REquest ::
def get_kaizen_request(request_id: int) -> dict:
    """
    Fetch a kaizen request by ID and return it as a dictionary.
    Raises ObjectDoesNotExist if not found.
    """

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT *
            FROM kaizen_request
            WHERE id = %s
            """,
            [request_id]
        )

        row = cursor.fetchone()

        if not row:
            raise ObjectDoesNotExist("Kaizen request not found")

        columns = [col[0] for col in cursor.description]
        return dict(zip(columns, row))

# Calculate Risk ::
def _calculate_risk(answers):
    if not answers:
        return 'LOW'
    
    high_count = sum(1 for a in answers if a.get('risk_level') == 'HIGH')
    medium_count = sum(1 for a in answers if a.get('risk_level') == 'MEDIUM')
    
    if high_count > 0:
        return 'HIGH'
    elif medium_count >= 2:
        return 'MEDIUM'
    return 'LOW'

# Require AGM ::
def _requires_agm(kaizen):
    cost = float(kaizen.cost_estimate or 0)
    return (
        cost > 50000 or
        kaizen.requires_process_addition or
        kaizen.requires_manpower_addition
    )

# Require Gm ::
def _requires_gm(kaizen):
    cost = float(kaizen.cost_estimate or 0)
    return cost > 100000

# Get User Designation ::
def get_user_designation(user_id: int) -> str:
    """
    Returns designation name in UPPERCASE for a given user_id.
    Raises exceptions if not found.
    """
    with connection.cursor() as cursor:
        # Get user designation id
        cursor.execute(
            """
            SELECT designation
            FROM users_mst
            WHERE id = %s
            """,
            [user_id]
        )
        user_row = cursor.fetchone()

        if not user_row:
            raise ObjectDoesNotExist("User not found")

        designation_id = user_row[0]

        if designation_id is None:
            raise ValueError("User has no designation assigned")

        # Get designation name
        cursor.execute(
            """
            SELECT designation_name
            FROM designation_mst
            WHERE designation_id = %s
            """,
            [designation_id]
        )
        designation_row = cursor.fetchone()

        if not designation_row:
            raise ObjectDoesNotExist("Designation not found")

        return designation_row[0].upper()

# Own Dept Manager Approval or Rejected ::
@api_view(['POST'])
def own_manager_decision_by_request_id(request):

    try:
        request_id = request.data.get('request_id')
        user_id = request.data.get('user_id')
        department_id = request.data.get('department_id')

        if not user_id:
            return Response(
                {"error": "user_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        if not request_id:
            return Response(
                {"error": "request_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        if not department_id:
            return Response(
                {"error": "department_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        designation_name = get_user_designation(user_id)

        # Role check: must be 'MANAGER'
        if designation_name != 'MANAGER':
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        # MANUAL VALIDATION
        decision = request.data.get('decision')
        remarks = request.data.get('remarks', '').strip()
        answers = request.data.get('answers', [])

        if decision not in ('APPROVED', 'REJECTED'):
            return Response({'decision': 'Must be APPROVED or REJECTED'}, status=status.HTTP_400_BAD_REQUEST)

        if answers and not isinstance(answers, list):
            return Response({'answers': 'Must be a list'}, status=status.HTTP_400_BAD_REQUEST)

        # FETCH KAIZEN
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, department
                FROM kaizen_request
                WHERE id = %s
                AND status = 'PENDING_OWN_MANAGER'
                AND department = %s
                """,
                [request_id, department_id]
            )
            row = cursor.fetchone()

        if not row:
            return Response({'error': 'Request not found or not pending your approval'}, status=status.HTTP_404_NOT_FOUND)

        kaizen_id = row[0]

        # TRANSACTION
        with transaction.atomic():

            # INSERT/UPSERT MANAGER APPROVAL
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO manager_approval
                    (
                        kaizen_request,
                        manager,
                        department,
                        stage_type,
                        decision,
                        remarks,
                        created_at,
                        updated_at
                    )
                    VALUES (%s, %s, %s, 'OWN_MANAGER', %s, %s, NOW(), NOW())
                    ON CONFLICT (kaizen_request, department, stage_type)
                    DO UPDATE SET
                        manager = EXCLUDED.manager,
                        decision = EXCLUDED.decision,
                        remarks = EXCLUDED.remarks,
                        updated_at = NOW()
                    """,
                    [request_id, user_id, department_id, decision, remarks]
                )

            # INSERT/UPSERT DEPARTMENT EVALUATION
            if answers:
                overall_risk = _calculate_risk(answers)
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO department_evaluations
                        (
                            kaizen_request,
                            department,
                            evaluator_role,
                            evaluator,
                            answers,
                            overall_risk,
                            created_at,
                            updated_at
                        )
                        VALUES (%s, %s, 'MANAGER', %s, %s, %s, NOW(), NOW())
                        ON CONFLICT (kaizen_request, department, evaluator_role)
                        DO UPDATE SET
                            evaluator = EXCLUDED.evaluator,
                            answers = EXCLUDED.answers,
                            overall_risk = EXCLUDED.overall_risk,
                            updated_at = NOW()
                        """,
                        [request_id, department_id, user_id, json.dumps(answers), overall_risk]
                    )

            # UPDATE KAIZEN STATUS
            with connection.cursor() as cursor:
                if decision == 'APPROVED':
                    cursor.execute(
                        """
                        UPDATE kaizen_request
                        SET status = 'PENDING_OWN_HOD',
                            current_stage = 'OWN_HOD',
                            updated_at = NOW()
                        WHERE id = %s
                        """,
                        [request_id]
                    )
                    action = 'OWN_MANAGER_APPROVED'
                else:
                    cursor.execute(
                        """
                        UPDATE kaizen_request
                        SET status = 'REJECTED',
                            rejection_reason = %s,
                            rejected_by = %s,
                            rejected_by_department = %s,
                            updated_at = NOW()
                        WHERE id = %s
                        """,
                        [remarks, user_id, department_id, request_id]
                    )
                    action = 'OWN_MANAGER_REJECTED'

            # INSERT AUDIT LOG
            create_audit_log(request_id,user_id,action,
                json.dumps({'remarks': remarks}),
                request.META.get('REMOTE_ADDR'),
                request.META.get('HTTP_USER_AGENT', '')[:500]
            )
            
        # RESPONSE
        kaizen_request = get_kaizen_request(request_id)
        return Response(
            kaizen_request,
            status=status.HTTP_200_OK
        )
    except Exception as e:
        return ApiResponse.exception_error('false', str(e))



# Own Dept HOD Approval or Rejected ::
@api_view(['POST'])
def own_hod_decision_by_request_id(request):

    request_id = request.data.get('request_id')
    user_id = request.data.get('user_id')
    department_id = request.data.get('department_id')

    if not user_id:
        return Response(
            {"error": "user_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    if not request_id:
        return Response(
            {"error": "request_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    if not department_id:
        return Response(
            {"error": "department_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    designation_name = get_user_designation(user_id)
    
    # Role check: must be 'HOD'
    if designation_name != 'HOD':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # MANUAL VALIDATION
    decision = request.data.get('decision')
    remarks = request.data.get('remarks', '').strip()
    answers = request.data.get('answers', [])

    if decision not in ('APPROVED', 'REJECTED'):
        return Response({'decision': 'Must be APPROVED or REJECTED'}, status=status.HTTP_400_BAD_REQUEST)

    if answers and not isinstance(answers, list):
        return Response({'answers': 'Must be a list'}, status=status.HTTP_400_BAD_REQUEST)

    # FETCH KAIZEN
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, department
            FROM kaizen_request
            WHERE id = %s
              AND status = 'PENDING_OWN_HOD'
              AND department = %s
            """,
            [request_id,department_id]
        )
        row = cursor.fetchone()

    if not row:
        return Response({'error': 'Request not found or not pending your approval'}, status=status.HTTP_404_NOT_FOUND)

    kaizen_id = row[0]

    # TRANSACTION
    with transaction.atomic():

        # 5️⃣ INSERT/UPSERT HOD APPROVAL
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO hod_approval
                (
                    kaizen_request,
                    hod,
                    department,
                    stage_type,
                    decision,
                    remarks,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, 'OWN_HOD', %s, %s, NOW(), NOW())
                ON CONFLICT (kaizen_request, department, stage_type)
                DO UPDATE SET
                    hod = EXCLUDED.hod,
                    decision = EXCLUDED.decision,
                    remarks = EXCLUDED.remarks,
                    updated_at = NOW()
                """,
                [request_id, user_id,department_id, decision, remarks]
            )

        # INSERT/UPSERT DEPARTMENT EVALUATION
        if answers:
            overall_risk = _calculate_risk(answers)
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO department_evaluations
                    (
                        kaizen_request,
                        department,
                        evaluator_role,
                        evaluator,
                        answers,
                        overall_risk,
                        created_at,
                        updated_at
                    )
                    VALUES (%s, %s, 'HOD', %s, %s, %s, NOW(), NOW())
                    ON CONFLICT (kaizen_request, department, evaluator_role)
                    DO UPDATE SET
                        evaluator = EXCLUDED.evaluator,
                        answers = EXCLUDED.answers,
                        overall_risk = EXCLUDED.overall_risk,
                        updated_at = NOW()
                    """,
                    [request_id, department_id, user_id, json.dumps(answers), overall_risk]
                )

        # UPDATE KAIZEN STATUS
        with connection.cursor() as cursor:
            if decision == 'APPROVED':
                cursor.execute(
                    """
                    UPDATE kaizen_request
                    SET status = 'PENDING_CROSS_MANAGER',
                        current_stage = 'CROSS_MANAGER',
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [request_id]
                )
                action = 'OWN_HOD_APPROVED'
            else:
                cursor.execute(
                    """
                    UPDATE kaizen_request
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by = %s,
                        rejected_by_department = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [remarks, user_id, department_id, request_id]
                )
                action = 'OWN_HOD_REJECTED'

        # INSERT AUDIT LOG
        create_audit_log(request_id,user_id,action,
            json.dumps({'remarks': remarks}),
            request.META.get('REMOTE_ADDR'),
            request.META.get('HTTP_USER_AGENT', '')[:500]
        )

    # RESPONSE 
    kaizen_request = get_kaizen_request(request_id)
    return Response(
        kaizen_request,
        status=status.HTTP_200_OK
    )

# Other Dept Manager Approval or Rejected ::
@api_view(['POST'])
def manager_evaluation_by_request_id(request):

    request_id = request.data.get('request_id')
    user_id = request.data.get('user_id')
    department_id = request.data.get('department_id')

    if not user_id:
        return Response(
            {"error": "user_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    if not request_id:
        return Response(
            {"error": "request_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    if not department_id:
        return Response(
            {"error": "department_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    designation_name = get_user_designation(user_id)

    # Role check: must be 'MANAGER'
    if designation_name != 'MANAGER':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # MANUAL VALIDATION
    decision = request.data.get('decision')
    remarks = request.data.get('remarks', '').strip()
    answers = request.data.get('answers', [])

    if decision not in ('APPROVED', 'REJECTED'):
        return Response({'decision': 'Must be APPROVED or REJECTED'}, status=status.HTTP_400_BAD_REQUEST)

    if answers and not isinstance(answers, list):
        return Response({'answers': 'Must be a list'}, status=status.HTTP_400_BAD_REQUEST)

    # FETCH KAIZEN
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, department
            FROM kaizen_request
            WHERE id = %s
              AND status = 'PENDING_CROSS_MANAGER'
            """,
            [request_id]
        )
        row = cursor.fetchone()

    if not row:
        return Response({'error': 'Request not found'}, status=status.HTTP_404_NOT_FOUND)

    kaizen_id = row[0]
    kaizen_department_id = row[1]

    # TRANSACTION
    with transaction.atomic():

        # UPSERT MANAGER APPROVAL
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO manager_approval
                (
                    kaizen_request,
                    manager,
                    department,
                    stage_type,
                    decision,
                    remarks,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, 'CROSS_MANAGER', %s, %s, NOW(), NOW())
                ON CONFLICT (kaizen_request, department, stage_type)
                DO UPDATE SET
                    manager = EXCLUDED.manager,
                    decision = EXCLUDED.decision,
                    remarks = EXCLUDED.remarks,
                    updated_at = NOW()
                """,
                [request_id, user_id, department_id, decision, remarks]
            )

        #  UPSERT DEPARTMENT EVALUATION
        if answers:
            overall_risk = _calculate_risk(answers)
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO department_evaluations
                    (
                        kaizen_request,
                        department,
                        evaluator_role,
                        evaluator,
                        answers,
                        overall_risk,
                        created_at,
                        updated_at
                    )
                    VALUES (%s, %s, 'MANAGER', %s, %s, %s, NOW(), NOW())
                    ON CONFLICT (kaizen_request, department, evaluator_role)
                    DO UPDATE SET
                        evaluator = EXCLUDED.evaluator,
                        answers = EXCLUDED.answers,
                        overall_risk = EXCLUDED.overall_risk,
                        updated_at = NOW()
                    """,
                    [request_id, department_id, user_id, json.dumps(answers), overall_risk]
                )

        # FETCH OTHER DEPARTMENTS COUNT
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) FROM department_mst WHERE department_id != %s",
                [kaizen_department_id]
            )
            other_departments_count = cursor.fetchone()[0]

        # Get department name for the given ID
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT department_name FROM department_mst WHERE department_id = %s",
                [department_id]
            )
            row = cursor.fetchone()
            department_name = row[0] if row else None

        # FETCH APPROVED CROSS_MANAGER COUNT
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM manager_approval
                WHERE kaizen_request = %s
                  AND stage_type = 'CROSS_MANAGER'
                  AND decision = 'APPROVED'
                """,
                [request_id]
            )
            cross_approvals_count = cursor.fetchone()[0]

        # UPDATE KAIZEN STATUS & INSERT AUDIT
        with connection.cursor() as cursor:
            if decision == 'REJECTED':
                cursor.execute(
                    """
                    UPDATE kaizen_request
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by = %s,
                        rejected_by_department = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [remarks, user_id, department_id, request_id]
                )
                action = 'CROSS_MANAGER_REJECTED'

            elif cross_approvals_count == other_departments_count:
                cursor.execute(
                    """
                    UPDATE kaizen_request
                    SET status = 'PENDING_CROSS_HOD',
                        current_stage = 'CROSS_HOD',
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [kaizen_id]
                )
                action = 'CROSS_MANAGER_APPROVED'
            else:
                action = 'MANAGER_APPROVED'

            # Insert audit log
            create_audit_log(request_id,user_id,action,
                json.dumps({'department': department_name}),
                request.META.get('REMOTE_ADDR'),
                request.META.get('HTTP_USER_AGENT', '')[:500]
            )
            
    # RESPONSE
    kaizen_request = get_kaizen_request(request_id)
    return Response(
        kaizen_request,
        status=status.HTTP_200_OK
    )

# Other Dept HOD Approval or Rejected ::
@api_view(['POST'])
def cross_hod_evaluation_by_request_id(request):

    request_id = request.data.get('request_id')
    user_id = request.data.get('user_id')
    department_id = request.data.get('department_id')

    if not user_id:
        return Response(
            {"error": "user_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    if not request_id:
        return Response(
            {"error": "request_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    if not department_id:
        return Response(
            {"error": "department_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    designation_name = get_user_designation(user_id)

    # Role check: must be 'HOD'
    if designation_name != 'HOD':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # 2️⃣ MANUAL VALIDATION
    decision = request.data.get('decision')
    remarks = request.data.get('remarks', '').strip()
    answers = request.data.get('answers', [])

    if decision not in ('APPROVED', 'REJECTED'):
        return Response({'decision': 'Must be APPROVED or REJECTED'}, status=status.HTTP_400_BAD_REQUEST)

    if answers and not isinstance(answers, list):
        return Response({'answers': 'Must be a list'}, status=status.HTTP_400_BAD_REQUEST)

    # 3️⃣ FETCH KAIZEN
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, department
            FROM kaizen_request
            WHERE id = %s
              AND status = 'PENDING_CROSS_HOD'
            """,
            [request_id]
        )
        row = cursor.fetchone()

    if not row:
        return Response({'error': 'Request not found'}, status=status.HTTP_404_NOT_FOUND)

    kaizen_id = row[0]
    kaizen_department_id = row[1]

    # 4️⃣ TRANSACTION
    with transaction.atomic():

        # 5️⃣ UPSERT HOD APPROVAL
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO hod_approval
                (
                    kaizen_request,
                    hod,
                    department,
                    stage_type,
                    decision,
                    remarks,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, 'CROSS_HOD', %s, %s, NOW(), NOW())
                ON CONFLICT (kaizen_request, department, stage_type)
                DO UPDATE SET
                    hod = EXCLUDED.hod,
                    decision = EXCLUDED.decision,
                    remarks = EXCLUDED.remarks,
                    updated_at = NOW()
                """,
                [request_id, user_id, department_id, decision, remarks]
            )

        # UPSERT DEPARTMENT EVALUATION
        if answers:
            overall_risk = _calculate_risk(answers)
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO department_evaluations
                    (
                        kaizen_request,
                        department,
                        evaluator_role,
                        evaluator,
                        answers,
                        overall_risk,
                        created_at,
                        updated_at
                    )
                    VALUES (%s, %s, 'HOD', %s, %s, %s, NOW(), NOW())
                    ON CONFLICT (kaizen_request, department, evaluator_role)
                    DO UPDATE SET
                        evaluator = EXCLUDED.evaluator,
                        answers = EXCLUDED.answers,
                        overall_risk = EXCLUDED.overall_risk,
                        updated_at = NOW()
                    """,
                    [request_id, department_id, user_id, json.dumps(answers), overall_risk]
                )

        # 7️⃣ FETCH OTHER DEPARTMENTS COUNT
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) FROM department_mst WHERE id != %s",
                [kaizen_department_id]
            )
            other_departments_count = cursor.fetchone()[0]

        # Get department name for the given ID
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT department_name FROM department_mst WHERE department_id = %s",
                [department_id]
            )
            row = cursor.fetchone()
            department_name = row[0] if row else None

        # 8️⃣ FETCH APPROVED CROSS_HOD COUNT
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM hod_approval
                WHERE kaizen_request = %s
                  AND stage_type = 'CROSS_HOD'
                  AND decision = 'APPROVED'
                """,
                [request_id]
            )
            cross_approvals_count = cursor.fetchone()[0]

        # 9️⃣ UPDATE KAIZEN STATUS & INSERT AUDIT
        with connection.cursor() as cursor:
            if decision == 'REJECTED':
                cursor.execute(
                    """
                    UPDATE kaizen_request
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by = %s,
                        rejected_by_department = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [remarks, user_id, department_id, kaizen_id]
                )
                action = 'CROSS_HOD_REJECTED'

            else:
                # check if all other departments approved
                if cross_approvals_count >= other_departments_count:
                    if _requires_agm(kaizen_id):
                        cursor.execute(
                            """
                            UPDATE kaizen_request
                            SET status = 'PENDING_AGM',
                                current_stage = 'AGM',
                                updated_at = NOW()
                            WHERE id = %s
                            """,
                            [kaizen_id]
                        )
                    else:
                        cursor.execute(
                            """
                            UPDATE kaizen_request
                            SET status = 'APPROVED',
                                current_stage = 'COMPLETED',
                                updated_at = NOW()
                            WHERE id = %s
                            """,
                            [kaizen_id]
                        )
                action = 'CROSS_HOD_APPROVED'

            # Insert audit log
            create_audit_log(request_id,user_id,action,
                json.dumps({'department': department_name}),
                request.META.get('REMOTE_ADDR'),
                request.META.get('HTTP_USER_AGENT', '')[:500]
            )
            
    # RESPONSE
    kaizen_request = get_kaizen_request(request_id)
    return Response(
        kaizen_request,
        status=status.HTTP_200_OK
    )

# AGM Approval or Rejected ::
@api_view(['POST'])
def agm_decision_by_request_id(request):

    request_id = request.data.get('request_id')
    user_id = request.data.get('user_id')

    if not user_id:
        return Response(
            {"error": "user_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    if not request_id:
        return Response(
            {"error": "request_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    designation_name = get_user_designation(user_id)

    # Role check: must be 'AGM'
    if designation_name != 'AGM':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # 2️⃣ MANUAL VALIDATION
    approved = request.data.get('approved')
    comments = request.data.get('comments', '').strip()
    cost_justification = request.data.get('cost_justification', '')

    if not isinstance(approved, bool):
        return Response({'approved': 'Must be a boolean'}, status=status.HTTP_400_BAD_REQUEST)

    # 3️⃣ FETCH KAIZEN
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id
            FROM kaizen_request
            WHERE id = %s
              AND status = 'PENDING_AGM'
            """,
            [request_id]
        )
        row = cursor.fetchone()

    if not row:
        return Response({'error': 'Request not found'}, status=status.HTTP_404_NOT_FOUND)

    kaizen_id = row[0]

    # 4️⃣ TRANSACTION
    with transaction.atomic():

        # 5️⃣ INSERT AGM APPROVAL
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO agm_approval
                (
                    kaizen_request,
                    agm,
                    approved,
                    comments,
                    cost_justification,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, %s, %s, NOW(), NOW())
                """,
                [kaizen_id, user_id, approved, comments, cost_justification]
            )

        # 6️⃣ UPDATE KAIZEN STATUS
        with connection.cursor() as cursor:

            if approved:
                # Decide next stage: GM or Completed
                if _requires_gm(kaizen_id):
                    new_status = 'PENDING_GM'
                    new_stage = 'GM'
                else:
                    new_status = 'APPROVED'
                    new_stage = 'COMPLETED'

                cursor.execute(
                    """
                    UPDATE kaizen_request
                    SET status = %s,
                        current_stage = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [new_status, new_stage, kaizen_id]
                )
                action = 'AGM_APPROVED'

            else:
                cursor.execute(
                    """
                    UPDATE kaizen_request
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [comments, user_id, kaizen_id]
                )
                action = 'AGM_REJECTED'

            # 7️⃣ INSERT AUDIT LOG
            create_audit_log(request_id,user_id,action,
                json.dumps({'comments': comments}),
                request.META.get('REMOTE_ADDR'),
                request.META.get('HTTP_USER_AGENT', '')[:500]
            )
            

    # RETURN KAIZEN DATA
    kaizen_request = get_kaizen_request(request_id)
    return Response(
        kaizen_request,
        status=status.HTTP_200_OK
    )

# GM Approval or Rejected ::
@api_view(['POST'])
def gm_decision_by_request_id(request):

    request_id = request.data.get('request_id')
    user_id = request.data.get('user_id')

    if not user_id:
        return Response(
            {"error": "user_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    if not request_id:
        return Response(
            {"error": "request_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    designation_name = get_user_designation(user_id)

    # Role check: must be 'GM'
    if designation_name != 'GM':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # 2️⃣ MANUAL VALIDATION
    approved = request.data.get('approved')
    comments = request.data.get('comments', '').strip()
    cost_justification = request.data.get('cost_justification', '')

    if not isinstance(approved, bool):
        return Response({'approved': 'Must be a boolean'}, status=status.HTTP_400_BAD_REQUEST)

    # 3️⃣ FETCH KAIZEN
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id
            FROM kaizen_request
            WHERE id = %s
              AND status = 'PENDING_GM'
            """,
            [request_id]
        )
        row = cursor.fetchone()

    if not row:
        return Response({'error': 'Request not found'}, status=status.HTTP_404_NOT_FOUND)

    kaizen_id = row[0]

    # 4️⃣ TRANSACTION
    with transaction.atomic():

        # 5️⃣ INSERT GM APPROVAL
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO gm_approval
                (
                    kaizen_request,
                    gm,
                    approved,
                    comments,
                    cost_justification,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, %s, %s, NOW(), NOW())
                """,
                [request_id, user_id, approved, comments, cost_justification]
            )

        # 6️⃣ UPDATE KAIZEN STATUS
        with connection.cursor() as cursor:
            if approved:
                cursor.execute(
                    """
                    UPDATE kaizen_request
                    SET status = 'APPROVED',
                        current_stage = 'COMPLETED',
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [kaizen_id]
                )
                action = 'GM_APPROVED'
            else:
                cursor.execute(
                    """
                    UPDATE kaizen_request
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [comments, user_id, kaizen_id]
                )
                action = 'GM_REJECTED'

            # 7️⃣ INSERT AUDIT LOG
            create_audit_log(request_id,user_id,action,
                json.dumps({'comments': comments}),
                request.META.get('REMOTE_ADDR'),
                request.META.get('HTTP_USER_AGENT', '')[:500]
            )
            
    # RETURN KAIZEN DATA
    kaizen_request = get_kaizen_request(request_id)
    return Response(
        kaizen_request,
        status=status.HTTP_200_OK
    )





