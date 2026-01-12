from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.db import connection, transaction
from django.utils.timezone import now
import json

def create_audit_log(request, kaizen, action, details=None):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO audit_auditlog
            (
                kaizen_request,
                user,
                action,
                details,
                ip_address,
                user_agent,
                created_at
            )
            VALUES
            (%s, %s, %s, %s, %s, %s, NOW())
            """,
            [
                kaizen.id,
                request.user.id,
                action,
                json.dumps(details or {}),
                request.META.get('REMOTE_ADDR'),
                request.META.get('HTTP_USER_AGENT', '')[:500]
            ]
        )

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

def _requires_agm(kaizen):
    cost = float(kaizen.cost_estimate or 0)
    return (
        cost > 50000 or
        kaizen.requires_process_addition or
        kaizen.requires_manpower_addition
    )

def _requires_gm(kaizen):
    cost = float(kaizen.cost_estimate or 0)
    return cost > 100000

# Own Dept Manager Approval or Rejected ::
@api_view(['POST'])
def own_manager_decision_by_request_id(request):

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
    
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT usertype, designation FROM users_mst WHERE id = %s",
            [user_id]
        )
        user_row = cursor.fetchone()
        if not user_row:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

        _, designation_id = user_row
        if designation_id is None:
            return Response(
                {"error": "User has no designation assigned"},
                status=status.HTTP_400_BAD_REQUEST
            )

        cursor.execute(
            "SELECT designation_name FROM designation_mst WHERE designation_id = %s",
            [designation_id]
        )
        designation_row = cursor.fetchone()
        if not designation_row:
            return Response({"error": "Designation not found"}, status=status.HTTP_404_NOT_FOUND)

        designation_name = designation_row[0].upper()

    # Role check: must be 'MANAGER'
    if designation_name != 'MANAGER':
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
            WHERE request_id = %s
              AND status = 'PENDING_OWN_MANAGER'
              AND department = %s
            """,
            [request_id, department_id]
        )
        row = cursor.fetchone()

    if not row:
        return Response({'error': 'Request not found or not pending your approval'}, status=status.HTTP_404_NOT_FOUND)

    kaizen_id = row[0]

    # 4️⃣ TRANSACTION
    with transaction.atomic():

        # 5️⃣ INSERT/UPSERT MANAGER APPROVAL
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

        # 6️⃣ INSERT/UPSERT DEPARTMENT EVALUATION
        # if answers:
        #     overall_risk = _calculate_risk(answers)
        #     with connection.cursor() as cursor:
        #         cursor.execute(
        #             """
        #             INSERT INTO department_evaluation
        #             (
        #                 kaizen_request_id,
        #                 department_id,
        #                 evaluator_role,
        #                 evaluator_id,
        #                 answers,
        #                 overall_risk,
        #                 created_at,
        #                 updated_at
        #             )
        #             VALUES (%s, %s, 'MANAGER', %s, %s, %s, NOW(), NOW())
        #             ON CONFLICT (kaizen_request_id, department_id, evaluator_role)
        #             DO UPDATE SET
        #                 evaluator_id = EXCLUDED.evaluator_id,
        #                 answers = EXCLUDED.answers,
        #                 overall_risk = EXCLUDED.overall_risk,
        #                 updated_at = NOW()
        #             """,
        #             [kaizen_id, request.user.department_id, request.user.id, json.dumps(answers), overall_risk]
        #         )

        # 7️⃣ UPDATE KAIZEN STATUS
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
                        rejected_by_id = %s,
                        rejected_by_department = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [remarks, user_id, department_id, request_id]
                )
                action = 'OWN_MANAGER_REJECTED'

        # 8️⃣ INSERT AUDIT LOG
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO audit_logs
                (
                    kaizen_request,
                    user,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [request_id, user_id, action, json.dumps({'remarks': remarks}),
                 request.META.get('REMOTE_ADDR'), request.META.get('HTTP_USER_AGENT', '')[:500]]
            )

    # 9️⃣ RESPONSE (RAW SQL)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, status, current_stage, updated_at
            FROM kaizen_request
            WHERE id = %s
            """,
            [request_id]
        )
        columns = [col[0] for col in cursor.description]
        data = dict(zip(columns, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)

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
    
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT usertype, designation FROM users_mst WHERE id = %s",
            [user_id]
        )
        user_row = cursor.fetchone()
        if not user_row:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

        _, designation_id = user_row
        if designation_id is None:
            return Response(
                {"error": "User has no designation assigned"},
                status=status.HTTP_400_BAD_REQUEST
            )

        cursor.execute(
            "SELECT designation_name FROM designation_mst WHERE designation_id = %s",
            [designation_id]
        )
        designation_row = cursor.fetchone()
        if not designation_row:
            return Response({"error": "Designation not found"}, status=status.HTTP_404_NOT_FOUND)

        designation_name = designation_row[0].upper()
    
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
            WHERE request_id = %s
              AND status = 'PENDING_OWN_HOD'
              AND department = %s
            """,
            [request_id,department_id]
        )
        row = cursor.fetchone()

    if not row:
        return Response({'error': 'Request not found or not pending your approval'}, status=status.HTTP_404_NOT_FOUND)

    kaizen_id = row[0]

    # 4️⃣ TRANSACTION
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

        # 6️⃣ INSERT/UPSERT DEPARTMENT EVALUATION
        # if answers:
        #     overall_risk = _calculate_risk(answers)
        #     with connection.cursor() as cursor:
        #         cursor.execute(
        #             """
        #             INSERT INTO kaizen_requests_departmentevaluation
        #             (
        #                 kaizen_request_id,
        #                 department_id,
        #                 evaluator_role,
        #                 evaluator_id,
        #                 answers,
        #                 overall_risk,
        #                 created_at,
        #                 updated_at
        #             )
        #             VALUES (%s, %s, 'HOD', %s, %s, %s, NOW(), NOW())
        #             ON CONFLICT (kaizen_request_id, department_id, evaluator_role)
        #             DO UPDATE SET
        #                 evaluator_id = EXCLUDED.evaluator_id,
        #                 answers = EXCLUDED.answers,
        #                 overall_risk = EXCLUDED.overall_risk,
        #                 updated_at = NOW()
        #             """,
        #             [kaizen_id, request.user.department_id, request.user.id, json.dumps(answers), overall_risk]
        #         )

        # 7️⃣ UPDATE KAIZEN STATUS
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
                        rejected_by_id = %s,
                        rejected_by_department = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [remarks, user_id, department_id, request_id]
                )
                action = 'OWN_HOD_REJECTED'

        # 8️⃣ INSERT AUDIT LOG
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO audit_logs
                (
                    kaizen_request,
                    user,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [request_id, user_id, action, json.dumps({'remarks': remarks}),
                 request.META.get('REMOTE_ADDR'), request.META.get('HTTP_USER_AGENT', '')[:500]]
            )

    # 9️⃣ RESPONSE (RAW SQL)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, status, current_stage, updated_at
            FROM kaizen_request
            WHERE id = %s
            """,
            [request_id]
        )
        columns = [col[0] for col in cursor.description]
        data = dict(zip(columns, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)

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
    
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT usertype, designation FROM users_mst WHERE id = %s",
            [user_id]
        )
        user_row = cursor.fetchone()
        if not user_row:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

        _, designation_id = user_row
        if designation_id is None:
            return Response(
                {"error": "User has no designation assigned"},
                status=status.HTTP_400_BAD_REQUEST
            )

        cursor.execute(
            "SELECT designation_name FROM designation_mst WHERE designation_id = %s",
            [designation_id]
        )
        designation_row = cursor.fetchone()
        if not designation_row:
            return Response({"error": "Designation not found"}, status=status.HTTP_404_NOT_FOUND)

        designation_name = designation_row[0].upper()

    # Role check: must be 'MANAGER'
    if designation_name != 'MANAGER':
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
            WHERE request_id = %s
              AND status = 'PENDING_CROSS_MANAGER'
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

        # 5️⃣ UPSERT MANAGER APPROVAL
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

        # 6️⃣ UPSERT DEPARTMENT EVALUATION
        # if answers:
        #     overall_risk = _calculate_risk(answers)
        #     with connection.cursor() as cursor:
        #         cursor.execute(
        #             """
        #             INSERT INTO kaizen_requests_departmentevaluation
        #             (
        #                 kaizen_request_id,
        #                 department_id,
        #                 evaluator_role,
        #                 evaluator_id,
        #                 answers,
        #                 overall_risk,
        #                 created_at,
        #                 updated_at
        #             )
        #             VALUES (%s, %s, 'MANAGER', %s, %s, %s, NOW(), NOW())
        #             ON CONFLICT (kaizen_request_id, department_id, evaluator_role)
        #             DO UPDATE SET
        #                 evaluator_id = EXCLUDED.evaluator_id,
        #                 answers = EXCLUDED.answers,
        #                 overall_risk = EXCLUDED.overall_risk,
        #                 updated_at = NOW()
        #             """,
        #             [kaizen_id, request.user.department_id, request.user.id, json.dumps(answers), overall_risk]
        #         )

        # 7️⃣ FETCH OTHER DEPARTMENTS COUNT
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) FROM department_mst WHERE id != %s",
                [kaizen_department_id]
            )
            other_departments_count = cursor.fetchone()[0]

        # 8️⃣ FETCH APPROVED CROSS_MANAGER COUNT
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
            cursor.execute(
                """
                INSERT INTO audit_logs
                (
                    kaizen_request,
                    user,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [request_id, user_id, action, json.dumps({'department': request.user.department.name}),
                 request.META.get('REMOTE_ADDR'), request.META.get('HTTP_USER_AGENT', '')[:500]]
            )

    # 10️⃣ RESPONSE
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, status, current_stage, updated_at
            FROM kaizen_request
            WHERE id = %s
            """,
            [request_id]
        )
        columns = [col[0] for col in cursor.description]
        data = dict(zip(columns, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)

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
    
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT usertype, designation FROM users_mst WHERE id = %s",
            [user_id]
        )
        user_row = cursor.fetchone()
        if not user_row:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

        _, designation_id = user_row
        if designation_id is None:
            return Response(
                {"error": "User has no designation assigned"},
                status=status.HTTP_400_BAD_REQUEST
            )

        cursor.execute(
            "SELECT designation_name FROM designation_mst WHERE designation_id = %s",
            [designation_id]
        )
        designation_row = cursor.fetchone()
        if not designation_row:
            return Response({"error": "Designation not found"}, status=status.HTTP_404_NOT_FOUND)

        designation_name = designation_row[0].upper()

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
            WHERE request_id = %s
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

        # 6️⃣ UPSERT DEPARTMENT EVALUATION
        # if answers:
        #     overall_risk = _calculate_risk(answers)
        #     with connection.cursor() as cursor:
        #         cursor.execute(
        #             """
        #             INSERT INTO kaizen_requests_departmentevaluation
        #             (
        #                 kaizen_request_id,
        #                 department_id,
        #                 evaluator_role,
        #                 evaluator_id,
        #                 answers,
        #                 overall_risk,
        #                 created_at,
        #                 updated_at
        #             )
        #             VALUES (%s, %s, 'HOD', %s, %s, %s, NOW(), NOW())
        #             ON CONFLICT (kaizen_request_id, department_id, evaluator_role)
        #             DO UPDATE SET
        #                 evaluator_id = EXCLUDED.evaluator_id,
        #                 answers = EXCLUDED.answers,
        #                 overall_risk = EXCLUDED.overall_risk,
        #                 updated_at = NOW()
        #             """,
        #             [kaizen_id, request.user.department_id, request.user.id, json.dumps(answers), overall_risk]
        #         )

        # 7️⃣ FETCH OTHER DEPARTMENTS COUNT
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) FROM department_mst WHERE id != %s",
                [kaizen_department_id]
            )
            other_departments_count = cursor.fetchone()[0]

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
            cursor.execute(
                """
                INSERT INTO audit_logs
                (
                    kaizen_request,
                    user,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [request_id, user_id, action, json.dumps({'department': request.user.department.name}),
                 request.META.get('REMOTE_ADDR'), request.META.get('HTTP_USER_AGENT', '')[:500]]
            )

    # 10️⃣ RESPONSE
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, status, current_stage, updated_at
            FROM kaizen_request
            WHERE id = %s
            """,
            [request_id]
        )
        columns = [col[0] for col in cursor.description]
        data = dict(zip(columns, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)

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
    
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT usertype, designation FROM users_mst WHERE id = %s",
            [user_id]
        )
        user_row = cursor.fetchone()
        if not user_row:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

        _, designation_id = user_row
        if designation_id is None:
            return Response(
                {"error": "User has no designation assigned"},
                status=status.HTTP_400_BAD_REQUEST
            )

        cursor.execute(
            "SELECT designation_name FROM designation_mst WHERE designation_id = %s",
            [designation_id]
        )
        designation_row = cursor.fetchone()
        if not designation_row:
            return Response({"error": "Designation not found"}, status=status.HTTP_404_NOT_FOUND)

        designation_name = designation_row[0].upper()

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
            WHERE request_id = %s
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
            cursor.execute(
                """
                INSERT INTO audit_logs
                (
                    kaizen_request,
                    user,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [kaizen_id, user_id, action, json.dumps({'comments': comments}),
                 request.META.get('REMOTE_ADDR'), request.META.get('HTTP_USER_AGENT', '')[:500]]
            )

    # 8️⃣ RETURN KAIZEN DATA
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, status, current_stage, updated_at
            FROM kaizen_request
            WHERE id = %s
            """,
            [kaizen_id]
        )
        columns = [col[0] for col in cursor.description]
        data = dict(zip(columns, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)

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
    
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT usertype, designation FROM users_mst WHERE id = %s",
            [user_id]
        )
        user_row = cursor.fetchone()
        if not user_row:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

        _, designation_id = user_row
        if designation_id is None:
            return Response(
                {"error": "User has no designation assigned"},
                status=status.HTTP_400_BAD_REQUEST
            )

        cursor.execute(
            "SELECT designation_name FROM designation_mst WHERE designation_id = %s",
            [designation_id]
        )
        designation_row = cursor.fetchone()
        if not designation_row:
            return Response({"error": "Designation not found"}, status=status.HTTP_404_NOT_FOUND)

        designation_name = designation_row[0].upper()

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
            WHERE request_id = %s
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
            cursor.execute(
                """
                INSERT INTO audit_logs
                (
                    kaizen_request,
                    user,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [
                    request_id,
                    user_id,
                    action,
                    json.dumps({'comments': comments}),
                    request.META.get('REMOTE_ADDR'),
                    request.META.get('HTTP_USER_AGENT', '')[:500]
                ]
            )

    # 8️⃣ RETURN KAIZEN DATA
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, status, current_stage, updated_at
            FROM kaizen_request
            WHERE id = %s
            """,
            [kaizen_id]
        )
        columns = [col[0] for col in cursor.description]
        data = dict(zip(columns, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)





