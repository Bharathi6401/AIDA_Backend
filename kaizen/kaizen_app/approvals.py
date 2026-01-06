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
                kaizen_request_id,
                user_id,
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


# def _get_kaizen_by_request_id(request_id):
#     try:
#         return KaizenRequest.objects.get(request_id=request_id)
#     except KaizenRequest.DoesNotExist:
#         return None

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def own_manager_decision(request, pk):

    # 1️⃣ ROLE CHECK
    if request.user.role != 'MANAGER':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # 2️⃣ MANUAL INPUT VALIDATION (NO SERIALIZER)
    decision = request.data.get('decision')
    remarks = request.data.get('remarks', '')
    answers = request.data.get('answers', [])

    if decision not in ('APPROVED', 'REJECTED'):
        return Response(
            {'decision': 'Must be APPROVED or REJECTED'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if answers and not isinstance(answers, list):
        return Response(
            {'answers': 'Must be a list'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # 3️⃣ FETCH KAIZEN (RAW SQL)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
              AND status = 'PENDING_OWN_MANAGER'
              AND department_id = %s
            """,
            [pk, request.user.department_id]
        )
        row = cursor.fetchone()

    if not row:
        return Response(
            {'error': 'Request not found or not pending your approval'},
            status=status.HTTP_404_NOT_FOUND
        )

    kaizen_id = row[0]

    # 4️⃣ TRANSACTION
    with transaction.atomic():

        # 5️⃣ INSERT MANAGER APPROVAL
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO kaizen_requests_managerapproval
                (
                    kaizen_request_id,
                    manager_id,
                    department_id,
                    stage_type,
                    decision,
                    remarks,
                    created_at
                )
                VALUES (%s, %s, %s, 'OWN_MANAGER', %s, %s, NOW())
                """,
                [
                    kaizen_id,
                    request.user.id,
                    request.user.department_id,
                    decision,
                    remarks
                ]
            )

        # 6️⃣ UPSERT DEPARTMENT EVALUATION
        if answers:
            overall_risk = _calculate_risk(answers)

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO kaizen_requests_departmentevaluation
                    (
                        kaizen_request_id,
                        department_id,
                        evaluator_role,
                        evaluator_id,
                        answers,
                        overall_risk,
                        created_at,
                        updated_at
                    )
                    VALUES (%s, %s, 'MANAGER', %s, %s, %s, NOW(), NOW())
                    ON CONFLICT (kaizen_request_id, department_id, evaluator_role)
                    DO UPDATE SET
                        evaluator_id = EXCLUDED.evaluator_id,
                        answers = EXCLUDED.answers,
                        overall_risk = EXCLUDED.overall_risk,
                        updated_at = NOW()
                    """,
                    [
                        kaizen_id,
                        request.user.department_id,
                        request.user.id,
                        json.dumps(answers),
                        overall_risk
                    ]
                )

        # 7️⃣ UPDATE KAIZEN
        with connection.cursor() as cursor:
            if decision == 'APPROVED':
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'PENDING_OWN_HOD',
                        current_stage = 'OWN_HOD',
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [kaizen_id]
                )

                action = 'OWN_MANAGER_APPROVED'

            else:
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by_id = %s,
                        rejected_by_department = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [
                        remarks,
                        request.user.id,
                        request.user.department.name,
                        kaizen_id
                    ]
                )

                action = 'OWN_MANAGER_REJECTED'

        # 8️⃣ INSERT AUDIT LOG
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO audit_auditlog
                (
                    kaizen_request_id,
                    user_id,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [
                    kaizen_id,
                    request.user.id,
                    action,
                    json.dumps({'remarks': remarks}),
                    request.META.get('REMOTE_ADDR'),
                    request.META.get('HTTP_USER_AGENT', '')[:500]
                ]
            )

    # 9️⃣ BUILD RESPONSE (RAW SQL)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                k.id,
                k.title,
                k.status,
                k.current_stage,
                k.created_at,
                k.updated_at
            FROM kaizen_requests_kaizenrequest k
            WHERE k.id = %s
            """,
            [kaizen_id]
        )
        kaizen = dict(zip([col[0] for col in cursor.description], cursor.fetchone()))

    return Response(kaizen, status=status.HTTP_200_OK)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def own_hod_decision(request, pk):

    # 1️⃣ ROLE CHECK
    if request.user.role != 'HOD':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # 2️⃣ MANUAL INPUT VALIDATION (NO SERIALIZER)
    decision = request.data.get('decision')
    remarks = request.data.get('remarks', '')
    answers = request.data.get('answers', [])

    if decision not in ('APPROVED', 'REJECTED'):
        return Response(
            {'decision': 'Must be APPROVED or REJECTED'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if answers and not isinstance(answers, list):
        return Response(
            {'answers': 'Must be a list'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # 3️⃣ FETCH KAIZEN (RAW SQL)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
              AND status = 'PENDING_OWN_HOD'
              AND department_id = %s
            """,
            [pk, request.user.department_id]
        )
        row = cursor.fetchone()

    if not row:
        return Response(
            {'error': 'Request not found or not pending your approval'},
            status=status.HTTP_404_NOT_FOUND
        )

    kaizen_id = row[0]

    # 4️⃣ TRANSACTION
    with transaction.atomic():

        # 5️⃣ INSERT HOD APPROVAL
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO kaizen_requests_hodapproval
                (
                    kaizen_request_id,
                    hod_id,
                    department_id,
                    stage_type,
                    decision,
                    remarks,
                    created_at
                )
                VALUES (%s, %s, %s, 'OWN_HOD', %s, %s, NOW())
                """,
                [
                    kaizen_id,
                    request.user.id,
                    request.user.department_id,
                    decision,
                    remarks
                ]
            )

        # 6️⃣ UPSERT DEPARTMENT EVALUATION (HOD)
        if answers:
            overall_risk = _calculate_risk(answers)

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO kaizen_requests_departmentevaluation
                    (
                        kaizen_request_id,
                        department_id,
                        evaluator_role,
                        evaluator_id,
                        answers,
                        overall_risk,
                        created_at,
                        updated_at
                    )
                    VALUES (%s, %s, 'HOD', %s, %s, %s, NOW(), NOW())
                    ON CONFLICT (kaizen_request_id, department_id, evaluator_role)
                    DO UPDATE SET
                        evaluator_id = EXCLUDED.evaluator_id,
                        answers = EXCLUDED.answers,
                        overall_risk = EXCLUDED.overall_risk,
                        updated_at = NOW()
                    """,
                    [
                        kaizen_id,
                        request.user.department_id,
                        request.user.id,
                        json.dumps(answers),
                        overall_risk
                    ]
                )

        # 7️⃣ UPDATE KAIZEN STATUS
        with connection.cursor() as cursor:
            if decision == 'APPROVED':
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'PENDING_CROSS_MANAGER',
                        current_stage = 'CROSS_MANAGER',
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [kaizen_id]
                )

                action = 'OWN_HOD_APPROVED'

            else:
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by_id = %s,
                        rejected_by_department = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [
                        remarks,
                        request.user.id,
                        request.user.department.name,
                        kaizen_id
                    ]
                )

                action = 'OWN_HOD_REJECTED'

        # 8️⃣ INSERT AUDIT LOG
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO audit_auditlog
                (
                    kaizen_request_id,
                    user_id,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [
                    kaizen_id,
                    request.user.id,
                    action,
                    json.dumps({'remarks': remarks}),
                    request.META.get('REMOTE_ADDR'),
                    request.META.get('HTTP_USER_AGENT', '')[:500]
                ]
            )

    # 9️⃣ RESPONSE (BASIC RAW SQL RESPONSE)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                id,
                status,
                current_stage,
                updated_at
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
            """,
            [kaizen_id]
        )
        cols = [col[0] for col in cursor.description]
        data = dict(zip(cols, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def manager_evaluation(request, pk):

    # 1️⃣ ROLE CHECK
    if request.user.role != 'MANAGER':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # 2️⃣ MANUAL INPUT VALIDATION (NO SERIALIZER)
    decision = request.data.get('decision')
    remarks = request.data.get('remarks', '')
    answers = request.data.get('answers', [])

    if decision not in ('APPROVED', 'REJECTED'):
        return Response(
            {'decision': 'Must be APPROVED or REJECTED'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if answers and not isinstance(answers, list):
        return Response(
            {'answers': 'Must be a list'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # 3️⃣ FETCH KAIZEN (RAW SQL)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, department_id
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
              AND status = 'PENDING_CROSS_MANAGER'
            """,
            [pk]
        )
        row = cursor.fetchone()

    if not row:
        return Response({'error': 'Request not found'}, status=status.HTTP_404_NOT_FOUND)

    kaizen_id = row[0]
    kaizen_department_id = row[1]

    # 4️⃣ TRANSACTION
    with transaction.atomic():

        # 5️⃣ UPSERT CROSS MANAGER APPROVAL
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO kaizen_requests_managerapproval
                (
                    kaizen_request_id,
                    manager_id,
                    department_id,
                    stage_type,
                    decision,
                    remarks,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, 'CROSS_MANAGER', %s, %s, NOW(), NOW())
                ON CONFLICT (kaizen_request_id, department_id, stage_type)
                DO UPDATE SET
                    manager_id = EXCLUDED.manager_id,
                    decision = EXCLUDED.decision,
                    remarks = EXCLUDED.remarks,
                    updated_at = NOW()
                """,
                [
                    kaizen_id,
                    request.user.id,
                    request.user.department_id,
                    decision,
                    remarks
                ]
            )

        # 6️⃣ UPSERT DEPARTMENT EVALUATION
        if answers:
            overall_risk = _calculate_risk(answers)

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO kaizen_requests_departmentevaluation
                    (
                        kaizen_request_id,
                        department_id,
                        evaluator_role,
                        evaluator_id,
                        answers,
                        overall_risk,
                        created_at,
                        updated_at
                    )
                    VALUES (%s, %s, 'MANAGER', %s, %s, %s, NOW(), NOW())
                    ON CONFLICT (kaizen_request_id, department_id, evaluator_role)
                    DO UPDATE SET
                        evaluator_id = EXCLUDED.evaluator_id,
                        answers = EXCLUDED.answers,
                        overall_risk = EXCLUDED.overall_risk,
                        updated_at = NOW()
                    """,
                    [
                        kaizen_id,
                        request.user.department_id,
                        request.user.id,
                        json.dumps(answers),
                        overall_risk
                    ]
                )

        # 7️⃣ COUNT DEPARTMENTS & APPROVALS
        with connection.cursor() as cursor:
            # total other departments
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM departments_department
                WHERE id <> %s
                """,
                [kaizen_department_id]
            )
            other_departments_count = cursor.fetchone()[0]

            # approved cross-manager approvals
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM kaizen_requests_managerapproval
                WHERE kaizen_request_id = %s
                  AND stage_type = 'CROSS_MANAGER'
                  AND decision = 'APPROVED'
                """,
                [kaizen_id]
            )
            approved_count = cursor.fetchone()[0]

        # 8️⃣ STATUS UPDATE LOGIC
        with connection.cursor() as cursor:
            if decision == 'REJECTED':
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by_id = %s,
                        rejected_by_department = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [
                        remarks,
                        request.user.id,
                        request.user.department.name,
                        kaizen_id
                    ]
                )
                action = 'CROSS_MANAGER_REJECTED'

            elif approved_count == other_departments_count:
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'PENDING_CROSS_HOD',
                        current_stage = 'CROSS_HOD',
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [kaizen_id]
                )
                action = 'CROSS_MANAGER_APPROVED'

            else:
                action = 'CROSS_MANAGER_APPROVED'

        # 9️⃣ INSERT AUDIT LOG
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO audit_auditlog
                (
                    kaizen_request_id,
                    user_id,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [
                    kaizen_id,
                    request.user.id,
                    action,
                    json.dumps({'department': request.user.department.name}),
                    request.META.get('REMOTE_ADDR'),
                    request.META.get('HTTP_USER_AGENT', '')[:500]
                ]
            )

    # 🔟 RESPONSE (RAW SQL – BASIC)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, status, current_stage, updated_at
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
            """,
            [kaizen_id]
        )
        cols = [col[0] for col in cursor.description]
        data = dict(zip(cols, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def cross_hod_evaluation(request, pk):

    # 1️⃣ ROLE CHECK
    if request.user.role != 'HOD':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # 2️⃣ MANUAL INPUT VALIDATION (NO SERIALIZER)
    decision = request.data.get('decision')
    remarks = request.data.get('remarks', '')
    answers = request.data.get('answers', [])

    if decision not in ('APPROVED', 'REJECTED'):
        return Response(
            {'decision': 'Must be APPROVED or REJECTED'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if answers and not isinstance(answers, list):
        return Response(
            {'answers': 'Must be a list'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # 3️⃣ FETCH KAIZEN (RAW SQL)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, department_id
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
              AND status = 'PENDING_CROSS_HOD'
            """,
            [pk]
        )
        row = cursor.fetchone()

    if not row:
        return Response({'error': 'Request not found'}, status=status.HTTP_404_NOT_FOUND)

    kaizen_id = row[0]
    kaizen_department_id = row[1]

    # 4️⃣ TRANSACTION
    with transaction.atomic():

        # 5️⃣ UPSERT CROSS-HOD APPROVAL
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO kaizen_requests_hodapproval
                (
                    kaizen_request_id,
                    hod_id,
                    department_id,
                    stage_type,
                    decision,
                    remarks,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, 'CROSS_HOD', %s, %s, NOW(), NOW())
                ON CONFLICT (kaizen_request_id, department_id, stage_type)
                DO UPDATE SET
                    hod_id = EXCLUDED.hod_id,
                    decision = EXCLUDED.decision,
                    remarks = EXCLUDED.remarks,
                    updated_at = NOW()
                """,
                [
                    kaizen_id,
                    request.user.id,
                    request.user.department_id,
                    decision,
                    remarks
                ]
            )

        # 6️⃣ UPSERT DEPARTMENT EVALUATION (HOD)
        if answers:
            overall_risk = _calculate_risk(answers)

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO kaizen_requests_departmentevaluation
                    (
                        kaizen_request_id,
                        department_id,
                        evaluator_role,
                        evaluator_id,
                        answers,
                        overall_risk,
                        created_at,
                        updated_at
                    )
                    VALUES (%s, %s, 'HOD', %s, %s, %s, NOW(), NOW())
                    ON CONFLICT (kaizen_request_id, department_id, evaluator_role)
                    DO UPDATE SET
                        evaluator_id = EXCLUDED.evaluator_id,
                        answers = EXCLUDED.answers,
                        overall_risk = EXCLUDED.overall_risk,
                        updated_at = NOW()
                    """,
                    [
                        kaizen_id,
                        request.user.department_id,
                        request.user.id,
                        json.dumps(answers),
                        overall_risk
                    ]
                )

        # 7️⃣ COUNT OTHER DEPARTMENTS & APPROVALS
        with connection.cursor() as cursor:

            # other departments (excluding kaizen owner dept)
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM departments_department
                WHERE id <> %s
                """,
                [kaizen_department_id]
            )
            other_departments_count = cursor.fetchone()[0]

            # approved cross-HOD approvals
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM kaizen_requests_hodapproval
                WHERE kaizen_request_id = %s
                  AND stage_type = 'CROSS_HOD'
                  AND decision = 'APPROVED'
                """,
                [kaizen_id]
            )
            approved_count = cursor.fetchone()[0]

        # 8️⃣ UPDATE KAIZEN STATUS
        with connection.cursor() as cursor:

            if decision == 'REJECTED':
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by_id = %s,
                        rejected_by_department = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [
                        remarks,
                        request.user.id,
                        request.user.department.name,
                        kaizen_id
                    ]
                )
                action = 'CROSS_HOD_REJECTED'

            elif approved_count >= other_departments_count:

                # AGM requirement check (called from Python)
                if _requires_agm(kaizen_id):
                    cursor.execute(
                        """
                        UPDATE kaizen_requests_kaizenrequest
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
                        UPDATE kaizen_requests_kaizenrequest
                        SET status = 'APPROVED',
                            current_stage = 'COMPLETED',
                            updated_at = NOW()
                        WHERE id = %s
                        """,
                        [kaizen_id]
                    )

                action = 'CROSS_HOD_APPROVED'

            else:
                action = 'CROSS_HOD_APPROVED'

        # 9️⃣ INSERT AUDIT LOG
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO audit_auditlog
                (
                    kaizen_request_id,
                    user_id,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [
                    kaizen_id,
                    request.user.id,
                    action,
                    json.dumps({'department': request.user.department.name}),
                    request.META.get('REMOTE_ADDR'),
                    request.META.get('HTTP_USER_AGENT', '')[:500]
                ]
            )

    # 🔟 RESPONSE (RAW SQL – BASIC)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, status, current_stage, updated_at
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
            """,
            [kaizen_id]
        )
        cols = [col[0] for col in cursor.description]
        data = dict(zip(cols, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def agm_decision(request, pk):

    # 1️⃣ ROLE CHECK
    if request.user.role != 'AGM':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # 2️⃣ MANUAL VALIDATION (NO SERIALIZER)
    approved = request.data.get('approved')
    comments = request.data.get('comments', '')
    cost_justification = request.data.get('cost_justification', '')

    if not isinstance(approved, bool):
        return Response(
            {'approved': 'This field must be true or false'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # 3️⃣ FETCH KAIZEN (RAW SQL)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
              AND status = 'PENDING_AGM'
            """,
            [pk]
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
                INSERT INTO kaizen_requests_agmapproval
                (
                    kaizen_request_id,
                    agm_id,
                    approved,
                    comments,
                    cost_justification,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, %s, %s, NOW(), NOW())
                """,
                [
                    kaizen_id,
                    request.user.id,
                    approved,
                    comments,
                    cost_justification
                ]
            )

        # 6️⃣ UPDATE KAIZEN STATUS
        with connection.cursor() as cursor:

            if approved:
                # AGM → GM decision check (Python logic retained)
                if _requires_gm(kaizen_id):
                    cursor.execute(
                        """
                        UPDATE kaizen_requests_kaizenrequest
                        SET status = 'PENDING_GM',
                            current_stage = 'GM',
                            updated_at = NOW()
                        WHERE id = %s
                        """,
                        [kaizen_id]
                    )
                else:
                    cursor.execute(
                        """
                        UPDATE kaizen_requests_kaizenrequest
                        SET status = 'APPROVED',
                            current_stage = 'COMPLETED',
                            updated_at = NOW()
                        WHERE id = %s
                        """,
                        [kaizen_id]
                    )

                action = 'AGM_APPROVED'
                audit_details = {}

            else:
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by_id = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [
                        comments,
                        request.user.id,
                        kaizen_id
                    ]
                )

                action = 'AGM_REJECTED'
                audit_details = {'comments': comments}

        # 7️⃣ INSERT AUDIT LOG (RAW SQL)
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO audit_auditlog
                (
                    kaizen_request_id,
                    user_id,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [
                    kaizen_id,
                    request.user.id,
                    action,
                    json.dumps(audit_details),
                    request.META.get('REMOTE_ADDR'),
                    request.META.get('HTTP_USER_AGENT', '')[:500]
                ]
            )

    # 8️⃣ RESPONSE (RAW SQL – BASIC DETAILS)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                id,
                status,
                current_stage,
                updated_at
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
            """,
            [kaizen_id]
        )

        columns = [col[0] for col in cursor.description]
        data = dict(zip(columns, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def gm_decision(request, pk):

    # 1️⃣ ROLE CHECK
    if request.user.role != 'GM':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # 2️⃣ MANUAL VALIDATION (NO SERIALIZER)
    approved = request.data.get('approved')
    comments = request.data.get('comments', '')
    cost_justification = request.data.get('cost_justification', '')

    if not isinstance(approved, bool):
        return Response(
            {'approved': 'This field must be true or false'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # 3️⃣ FETCH KAIZEN (RAW SQL)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
              AND status = 'PENDING_GM'
            """,
            [pk]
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
                INSERT INTO kaizen_requests_gmapproval
                (
                    kaizen_request_id,
                    gm_id,
                    approved,
                    comments,
                    cost_justification,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, %s, %s, NOW(), NOW())
                """,
                [
                    kaizen_id,
                    request.user.id,
                    approved,
                    comments,
                    cost_justification
                ]
            )

        # 6️⃣ UPDATE KAIZEN STATUS
        with connection.cursor() as cursor:

            if approved:
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'APPROVED',
                        current_stage = 'COMPLETED',
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [kaizen_id]
                )

                action = 'GM_APPROVED'
                audit_details = {}

            else:
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by_id = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [
                        comments,
                        request.user.id,
                        kaizen_id
                    ]
                )

                action = 'GM_REJECTED'
                audit_details = {'comments': comments}

        # 7️⃣ INSERT AUDIT LOG (RAW SQL)
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO audit_auditlog
                (
                    kaizen_request_id,
                    user_id,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [
                    kaizen_id,
                    request.user.id,
                    action,
                    json.dumps(audit_details),
                    request.META.get('REMOTE_ADDR'),
                    request.META.get('HTTP_USER_AGENT', '')[:500]
                ]
            )

    # 8️⃣ RESPONSE (RAW SQL – BASIC DATA)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                id,
                status,
                current_stage,
                updated_at
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
            """,
            [kaizen_id]
        )

        columns = [col[0] for col in cursor.description]
        data = dict(zip(columns, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def own_manager_decision_by_request_id(request, request_id):

    # 1️⃣ ROLE CHECK
    if request.user.role != 'MANAGER':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # 2️⃣ MANUAL VALIDATION
    decision = request.data.get('decision')
    remarks = request.data.get('remarks', '')
    answers = request.data.get('answers', [])

    if decision not in ('APPROVED', 'REJECTED'):
        return Response({'decision': 'Must be APPROVED or REJECTED'}, status=status.HTTP_400_BAD_REQUEST)

    if answers and not isinstance(answers, list):
        return Response({'answers': 'Must be a list'}, status=status.HTTP_400_BAD_REQUEST)

    # 3️⃣ FETCH KAIZEN
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, department_id
            FROM kaizen_requests_kaizenrequest
            WHERE request_id = %s
              AND status = 'PENDING_OWN_MANAGER'
              AND department_id = %s
            """,
            [request_id, request.user.department_id]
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
                INSERT INTO kaizen_requests_managerapproval
                (
                    kaizen_request_id,
                    manager_id,
                    department_id,
                    stage_type,
                    decision,
                    remarks,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, 'OWN_MANAGER', %s, %s, NOW(), NOW())
                ON CONFLICT (kaizen_request_id, department_id, stage_type)
                DO UPDATE SET
                    manager_id = EXCLUDED.manager_id,
                    decision = EXCLUDED.decision,
                    remarks = EXCLUDED.remarks,
                    updated_at = NOW()
                """,
                [kaizen_id, request.user.id, request.user.department_id, decision, remarks]
            )

        # 6️⃣ INSERT/UPSERT DEPARTMENT EVALUATION
        if answers:
            overall_risk = _calculate_risk(answers)
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO kaizen_requests_departmentevaluation
                    (
                        kaizen_request_id,
                        department_id,
                        evaluator_role,
                        evaluator_id,
                        answers,
                        overall_risk,
                        created_at,
                        updated_at
                    )
                    VALUES (%s, %s, 'MANAGER', %s, %s, %s, NOW(), NOW())
                    ON CONFLICT (kaizen_request_id, department_id, evaluator_role)
                    DO UPDATE SET
                        evaluator_id = EXCLUDED.evaluator_id,
                        answers = EXCLUDED.answers,
                        overall_risk = EXCLUDED.overall_risk,
                        updated_at = NOW()
                    """,
                    [kaizen_id, request.user.department_id, request.user.id, json.dumps(answers), overall_risk]
                )

        # 7️⃣ UPDATE KAIZEN STATUS
        with connection.cursor() as cursor:
            if decision == 'APPROVED':
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'PENDING_OWN_HOD',
                        current_stage = 'OWN_HOD',
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [kaizen_id]
                )
                action = 'OWN_MANAGER_APPROVED'
            else:
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by_id = %s,
                        rejected_by_department = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [remarks, request.user.id, request.user.department.name, kaizen_id]
                )
                action = 'OWN_MANAGER_REJECTED'

        # 8️⃣ INSERT AUDIT LOG
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO audit_auditlog
                (
                    kaizen_request_id,
                    user_id,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [kaizen_id, request.user.id, action, json.dumps({'remarks': remarks}),
                 request.META.get('REMOTE_ADDR'), request.META.get('HTTP_USER_AGENT', '')[:500]]
            )

    # 9️⃣ RESPONSE (RAW SQL)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, status, current_stage, updated_at
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
            """,
            [kaizen_id]
        )
        columns = [col[0] for col in cursor.description]
        data = dict(zip(columns, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def own_hod_decision_by_request_id(request, request_id):

    # 1️⃣ ROLE CHECK
    if request.user.role != 'HOD':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # 2️⃣ MANUAL VALIDATION
    decision = request.data.get('decision')
    remarks = request.data.get('remarks', '')
    answers = request.data.get('answers', [])

    if decision not in ('APPROVED', 'REJECTED'):
        return Response({'decision': 'Must be APPROVED or REJECTED'}, status=status.HTTP_400_BAD_REQUEST)

    if answers and not isinstance(answers, list):
        return Response({'answers': 'Must be a list'}, status=status.HTTP_400_BAD_REQUEST)

    # 3️⃣ FETCH KAIZEN
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, department_id
            FROM kaizen_requests_kaizenrequest
            WHERE request_id = %s
              AND status = 'PENDING_OWN_HOD'
              AND department_id = %s
            """,
            [request_id, request.user.department_id]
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
                INSERT INTO kaizen_requests_hodapproval
                (
                    kaizen_request_id,
                    hod_id,
                    department_id,
                    stage_type,
                    decision,
                    remarks,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, 'OWN_HOD', %s, %s, NOW(), NOW())
                ON CONFLICT (kaizen_request_id, department_id, stage_type)
                DO UPDATE SET
                    hod_id = EXCLUDED.hod_id,
                    decision = EXCLUDED.decision,
                    remarks = EXCLUDED.remarks,
                    updated_at = NOW()
                """,
                [kaizen_id, request.user.id, request.user.department_id, decision, remarks]
            )

        # 6️⃣ INSERT/UPSERT DEPARTMENT EVALUATION
        if answers:
            overall_risk = _calculate_risk(answers)
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO kaizen_requests_departmentevaluation
                    (
                        kaizen_request_id,
                        department_id,
                        evaluator_role,
                        evaluator_id,
                        answers,
                        overall_risk,
                        created_at,
                        updated_at
                    )
                    VALUES (%s, %s, 'HOD', %s, %s, %s, NOW(), NOW())
                    ON CONFLICT (kaizen_request_id, department_id, evaluator_role)
                    DO UPDATE SET
                        evaluator_id = EXCLUDED.evaluator_id,
                        answers = EXCLUDED.answers,
                        overall_risk = EXCLUDED.overall_risk,
                        updated_at = NOW()
                    """,
                    [kaizen_id, request.user.department_id, request.user.id, json.dumps(answers), overall_risk]
                )

        # 7️⃣ UPDATE KAIZEN STATUS
        with connection.cursor() as cursor:
            if decision == 'APPROVED':
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'PENDING_CROSS_MANAGER',
                        current_stage = 'CROSS_MANAGER',
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [kaizen_id]
                )
                action = 'OWN_HOD_APPROVED'
            else:
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by_id = %s,
                        rejected_by_department = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [remarks, request.user.id, request.user.department.name, kaizen_id]
                )
                action = 'OWN_HOD_REJECTED'

        # 8️⃣ INSERT AUDIT LOG
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO audit_auditlog
                (
                    kaizen_request_id,
                    user_id,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [kaizen_id, request.user.id, action, json.dumps({'remarks': remarks}),
                 request.META.get('REMOTE_ADDR'), request.META.get('HTTP_USER_AGENT', '')[:500]]
            )

    # 9️⃣ RESPONSE (RAW SQL)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, status, current_stage, updated_at
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
            """,
            [kaizen_id]
        )
        columns = [col[0] for col in cursor.description]
        data = dict(zip(columns, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def manager_evaluation_by_request_id(request, request_id):

    # 1️⃣ ROLE CHECK
    if request.user.role != 'MANAGER':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # 2️⃣ MANUAL VALIDATION
    decision = request.data.get('decision')
    remarks = request.data.get('remarks', '')
    answers = request.data.get('answers', [])

    if decision not in ('APPROVED', 'REJECTED'):
        return Response({'decision': 'Must be APPROVED or REJECTED'}, status=status.HTTP_400_BAD_REQUEST)

    if answers and not isinstance(answers, list):
        return Response({'answers': 'Must be a list'}, status=status.HTTP_400_BAD_REQUEST)

    # 3️⃣ FETCH KAIZEN
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, department_id
            FROM kaizen_requests_kaizenrequest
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
                INSERT INTO kaizen_requests_managerapproval
                (
                    kaizen_request_id,
                    manager_id,
                    department_id,
                    stage_type,
                    decision,
                    remarks,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, 'CROSS_MANAGER', %s, %s, NOW(), NOW())
                ON CONFLICT (kaizen_request_id, department_id, stage_type)
                DO UPDATE SET
                    manager_id = EXCLUDED.manager_id,
                    decision = EXCLUDED.decision,
                    remarks = EXCLUDED.remarks,
                    updated_at = NOW()
                """,
                [kaizen_id, request.user.id, request.user.department_id, decision, remarks]
            )

        # 6️⃣ UPSERT DEPARTMENT EVALUATION
        if answers:
            overall_risk = _calculate_risk(answers)
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO kaizen_requests_departmentevaluation
                    (
                        kaizen_request_id,
                        department_id,
                        evaluator_role,
                        evaluator_id,
                        answers,
                        overall_risk,
                        created_at,
                        updated_at
                    )
                    VALUES (%s, %s, 'MANAGER', %s, %s, %s, NOW(), NOW())
                    ON CONFLICT (kaizen_request_id, department_id, evaluator_role)
                    DO UPDATE SET
                        evaluator_id = EXCLUDED.evaluator_id,
                        answers = EXCLUDED.answers,
                        overall_risk = EXCLUDED.overall_risk,
                        updated_at = NOW()
                    """,
                    [kaizen_id, request.user.department_id, request.user.id, json.dumps(answers), overall_risk]
                )

        # 7️⃣ FETCH OTHER DEPARTMENTS COUNT
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) FROM departments_department WHERE id != %s",
                [kaizen_department_id]
            )
            other_departments_count = cursor.fetchone()[0]

        # 8️⃣ FETCH APPROVED CROSS_MANAGER COUNT
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM kaizen_requests_managerapproval
                WHERE kaizen_request_id = %s
                  AND stage_type = 'CROSS_MANAGER'
                  AND decision = 'APPROVED'
                """,
                [kaizen_id]
            )
            approved_count = cursor.fetchone()[0]

        # 9️⃣ UPDATE KAIZEN STATUS & INSERT AUDIT
        with connection.cursor() as cursor:
            if decision == 'REJECTED':
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by_id = %s,
                        rejected_by_department = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [remarks, request.user.id, request.user.department.name, kaizen_id]
                )
                action = 'CROSS_MANAGER_REJECTED'

            elif approved_count == other_departments_count:
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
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
                INSERT INTO audit_auditlog
                (
                    kaizen_request_id,
                    user_id,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [kaizen_id, request.user.id, action, json.dumps({'department': request.user.department.name}),
                 request.META.get('REMOTE_ADDR'), request.META.get('HTTP_USER_AGENT', '')[:500]]
            )

    # 10️⃣ RESPONSE
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, status, current_stage, updated_at
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
            """,
            [kaizen_id]
        )
        columns = [col[0] for col in cursor.description]
        data = dict(zip(columns, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def cross_hod_evaluation_by_request_id(request, request_id):

    # 1️⃣ ROLE CHECK
    if request.user.role != 'HOD':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # 2️⃣ MANUAL VALIDATION
    decision = request.data.get('decision')
    remarks = request.data.get('remarks', '')
    answers = request.data.get('answers', [])

    if decision not in ('APPROVED', 'REJECTED'):
        return Response({'decision': 'Must be APPROVED or REJECTED'}, status=status.HTTP_400_BAD_REQUEST)

    if answers and not isinstance(answers, list):
        return Response({'answers': 'Must be a list'}, status=status.HTTP_400_BAD_REQUEST)

    # 3️⃣ FETCH KAIZEN
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, department_id
            FROM kaizen_requests_kaizenrequest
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
                INSERT INTO kaizen_requests_hodapproval
                (
                    kaizen_request_id,
                    hod_id,
                    department_id,
                    stage_type,
                    decision,
                    remarks,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, 'CROSS_HOD', %s, %s, NOW(), NOW())
                ON CONFLICT (kaizen_request_id, department_id, stage_type)
                DO UPDATE SET
                    hod_id = EXCLUDED.hod_id,
                    decision = EXCLUDED.decision,
                    remarks = EXCLUDED.remarks,
                    updated_at = NOW()
                """,
                [kaizen_id, request.user.id, request.user.department_id, decision, remarks]
            )

        # 6️⃣ UPSERT DEPARTMENT EVALUATION
        if answers:
            overall_risk = _calculate_risk(answers)
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO kaizen_requests_departmentevaluation
                    (
                        kaizen_request_id,
                        department_id,
                        evaluator_role,
                        evaluator_id,
                        answers,
                        overall_risk,
                        created_at,
                        updated_at
                    )
                    VALUES (%s, %s, 'HOD', %s, %s, %s, NOW(), NOW())
                    ON CONFLICT (kaizen_request_id, department_id, evaluator_role)
                    DO UPDATE SET
                        evaluator_id = EXCLUDED.evaluator_id,
                        answers = EXCLUDED.answers,
                        overall_risk = EXCLUDED.overall_risk,
                        updated_at = NOW()
                    """,
                    [kaizen_id, request.user.department_id, request.user.id, json.dumps(answers), overall_risk]
                )

        # 7️⃣ FETCH OTHER DEPARTMENTS COUNT
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) FROM departments_department WHERE id != %s",
                [kaizen_department_id]
            )
            other_departments_count = cursor.fetchone()[0]

        # 8️⃣ FETCH APPROVED CROSS_HOD COUNT
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM kaizen_requests_hodapproval
                WHERE kaizen_request_id = %s
                  AND stage_type = 'CROSS_HOD'
                  AND decision = 'APPROVED'
                """,
                [kaizen_id]
            )
            approved_count = cursor.fetchone()[0]

        # 9️⃣ UPDATE KAIZEN STATUS & INSERT AUDIT
        with connection.cursor() as cursor:
            if decision == 'REJECTED':
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by_id = %s,
                        rejected_by_department = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [remarks, request.user.id, request.user.department.name, kaizen_id]
                )
                action = 'CROSS_HOD_REJECTED'

            else:
                # check if all other departments approved
                if approved_count >= other_departments_count:
                    if _requires_agm(kaizen_id):
                        cursor.execute(
                            """
                            UPDATE kaizen_requests_kaizenrequest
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
                            UPDATE kaizen_requests_kaizenrequest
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
                INSERT INTO audit_auditlog
                (
                    kaizen_request_id,
                    user_id,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [kaizen_id, request.user.id, action, json.dumps({'department': request.user.department.name}),
                 request.META.get('REMOTE_ADDR'), request.META.get('HTTP_USER_AGENT', '')[:500]]
            )

    # 10️⃣ RESPONSE
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, status, current_stage, updated_at
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
            """,
            [kaizen_id]
        )
        columns = [col[0] for col in cursor.description]
        data = dict(zip(columns, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def agm_decision_by_request_id(request, request_id):

    # 1️⃣ ROLE CHECK
    if request.user.role != 'AGM':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # 2️⃣ MANUAL VALIDATION
    approved = request.data.get('approved')
    comments = request.data.get('comments', '')
    cost_justification = request.data.get('cost_justification', '')

    if not isinstance(approved, bool):
        return Response({'approved': 'Must be a boolean'}, status=status.HTTP_400_BAD_REQUEST)

    # 3️⃣ FETCH KAIZEN
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id
            FROM kaizen_requests_kaizenrequest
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
                INSERT INTO kaizen_requests_agmapproval
                (
                    kaizen_request_id,
                    agm_id,
                    approved,
                    comments,
                    cost_justification,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, %s, %s, NOW(), NOW())
                """,
                [kaizen_id, request.user.id, approved, comments, cost_justification]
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
                    UPDATE kaizen_requests_kaizenrequest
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
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by_id = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [comments, request.user.id, kaizen_id]
                )
                action = 'AGM_REJECTED'

            # 7️⃣ INSERT AUDIT LOG
            cursor.execute(
                """
                INSERT INTO audit_auditlog
                (
                    kaizen_request_id,
                    user_id,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [kaizen_id, request.user.id, action, json.dumps({'comments': comments}),
                 request.META.get('REMOTE_ADDR'), request.META.get('HTTP_USER_AGENT', '')[:500]]
            )

    # 8️⃣ RETURN KAIZEN DATA
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, status, current_stage, updated_at
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
            """,
            [kaizen_id]
        )
        columns = [col[0] for col in cursor.description]
        data = dict(zip(columns, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def gm_decision_by_request_id(request, request_id):

    # 1️⃣ ROLE CHECK
    if request.user.role != 'GM':
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    # 2️⃣ MANUAL VALIDATION
    approved = request.data.get('approved')
    comments = request.data.get('comments', '')
    cost_justification = request.data.get('cost_justification', '')

    if not isinstance(approved, bool):
        return Response({'approved': 'Must be a boolean'}, status=status.HTTP_400_BAD_REQUEST)

    # 3️⃣ FETCH KAIZEN
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id
            FROM kaizen_requests_kaizenrequest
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
                INSERT INTO kaizen_requests_gmapproval
                (
                    kaizen_request_id,
                    gm_id,
                    approved,
                    comments,
                    cost_justification,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, %s, %s, NOW(), NOW())
                """,
                [kaizen_id, request.user.id, approved, comments, cost_justification]
            )

        # 6️⃣ UPDATE KAIZEN STATUS
        with connection.cursor() as cursor:
            if approved:
                cursor.execute(
                    """
                    UPDATE kaizen_requests_kaizenrequest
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
                    UPDATE kaizen_requests_kaizenrequest
                    SET status = 'REJECTED',
                        rejection_reason = %s,
                        rejected_by_id = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    [comments, request.user.id, kaizen_id]
                )
                action = 'GM_REJECTED'

            # 7️⃣ INSERT AUDIT LOG
            cursor.execute(
                """
                INSERT INTO audit_auditlog
                (
                    kaizen_request_id,
                    user_id,
                    action,
                    details,
                    ip_address,
                    user_agent,
                    created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """,
                [
                    kaizen_id,
                    request.user.id,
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
            FROM kaizen_requests_kaizenrequest
            WHERE id = %s
            """,
            [kaizen_id]
        )
        columns = [col[0] for col in cursor.description]
        data = dict(zip(columns, cursor.fetchone()))

    return Response(data, status=status.HTTP_200_OK)





