from django.utils import timezone
from django.http import HttpResponse
from rest_framework.views import APIView
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from datetime import timedelta
import csv
import io
from django.utils import timezone
from django.db import connection

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_role_filter(request):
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

    role_filter = ""
    
    if user.role == 'INITIATOR':
        role_filter = "AND kr.initiator_id = %s"
        params.append(user.id)

    elif user.role == 'MANAGER':
        # Own department OR PENDING_CROSS_MANAGER not approved yet by this department
        role_filter = f"""
            AND (
                kr.department_id = %s
                OR (
                    kr.status = 'PENDING_CROSS_MANAGER'
                    AND kr.id NOT IN (
                        SELECT kaizen_request_id
                        FROM approvals_managerapproval
                        WHERE department_id = %s AND stage_type = 'CROSS_MANAGER'
                    )
                    AND kr.department_id != %s
                )
            )
        """
        params.extend([user.department_id, user.department_id, user.department_id])

    elif user.role == 'HOD':
        # Own department OR PENDING_CROSS_HOD not approved yet by this department
        role_filter = f"""
            AND (
                kr.department_id = %s
                OR (
                    kr.status = 'PENDING_CROSS_HOD'
                    AND kr.id NOT IN (
                        SELECT kaizen_request_id
                        FROM approvals_hodapproval
                        WHERE department_id = %s AND stage_type = 'CROSS_HOD'
                    )
                    AND kr.department_id != %s
                )
            )
        """
        params.extend([user.department_id, user.department_id, user.department_id])

    elif user.role in ['AGM', 'GM', 'ADMIN']:
        role_filter = ""  # Full access, no filter

    else:
        # Default: Initiator only
        role_filter = "AND kr.initiator_id = %s"
        params.append(user.id)

    final_query = f"{base_query} {role_filter} ORDER BY kr.created_at DESC"

    with connection.cursor() as cursor:
        cursor.execute(final_query, params)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        results = [dict(zip(columns, row)) for row in rows]

    return Response(results)

def apply_role_filter(queryset, user):
    """
    Apply role-based filter to a KaizenRequest "queryset" using raw SQL.
    `queryset` here is a raw SQL base query string.
    Returns a tuple of (final_query, params) ready for execution.
    """
    params = []
    role_filter = ""

    if user.role == 'INITIATOR':
        role_filter = "AND kr.initiator_id = %s"
        params.append(user.id)

    elif user.role == 'MANAGER':
        role_filter = f"""
            AND (
                kr.department_id = %s
                OR (
                    kr.status = 'PENDING_CROSS_MANAGER'
                    AND kr.id NOT IN (
                        SELECT kaizen_request_id
                        FROM approvals_managerapproval
                        WHERE department_id = %s AND stage_type = 'CROSS_MANAGER'
                    )
                    AND kr.department_id != %s
                )
            )
        """
        params.extend([user.department_id, user.department_id, user.department_id])

    elif user.role == 'HOD':
        role_filter = f"""
            AND (
                kr.department_id = %s
                OR (
                    kr.status = 'PENDING_CROSS_HOD'
                    AND kr.id NOT IN (
                        SELECT kaizen_request_id
                        FROM approvals_hodapproval
                        WHERE department_id = %s AND stage_type = 'CROSS_HOD'
                    )
                    AND kr.department_id != %s
                )
            )
        """
        params.extend([user.department_id, user.department_id, user.department_id])

    elif user.role in ['AGM', 'GM', 'ADMIN']:
        role_filter = ""  # full access

    else:
        role_filter = "AND kr.initiator_id = %s"
        params.append(user.id)

    final_query = f"{queryset} {role_filter}"
    return final_query, params

def apply_common_filters(queryset, request):
    """
    Apply common filters like date range, department, status, cost, risk level using raw SQL.
    Returns a tuple of (final_query, params) ready for execution.
    """
    params = []

    filters = []
    query_params = request.query_params

    if query_params.get('date_from'):
        filters.append("kr.created_at::date >= %s")
        params.append(query_params.get('date_from'))

    if query_params.get('date_to'):
        filters.append("kr.created_at::date <= %s")
        params.append(query_params.get('date_to'))

    if query_params.get('department'):
        filters.append("kr.department_id = %s")
        params.append(query_params.get('department'))

    if query_params.get('status'):
        filters.append("kr.status = %s")
        params.append(query_params.get('status'))

    if query_params.get('cost_min'):
        filters.append("kr.cost_estimate >= %s")
        params.append(query_params.get('cost_min'))

    if query_params.get('cost_max'):
        filters.append("kr.cost_estimate <= %s")
        params.append(query_params.get('cost_max'))

    if query_params.get('risk_level'):
        filters.append("""
            kr.id IN (
                SELECT kaizen_request_id
                FROM approvals_departmentevaluation
                WHERE overall_risk = %s
            )
        """)
        params.append(query_params.get('risk_level'))

    if filters:
        common_filter_sql = " AND " + " AND ".join(filters)
        final_query = f"{queryset} {common_filter_sql}"
    else:
        final_query = queryset

    # DISTINCT to remove duplicates if joins are involved
    final_query = f"SELECT DISTINCT * FROM ({final_query}) AS kr"

    return final_query, params

def export_csv(data, filename, headers):
    """Export data to CSV."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in data:
        writer.writerow(row)
    
    response = HttpResponse(output.getvalue(), content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{filename}.csv"'
    return response

# My Kaizen Requests ::
class MyKaizenRequestsReport(APIView):
    def post(self, request):
        base_query = """
            SELECT
                kr.id,
                kr.request_id,
                kr.title,
                kr.station_name,
                kr.status,
                kr.created_at,
                kr.rejection_reason,
                d.department_name AS department_name
            FROM kaizen_request kr
            left JOIN department_mst d ON d.department_id = kr.department
            WHERE kr.initiator = %s
        """
        params = [request.data.get('initiator')]
        base_query, filter_params = apply_common_filters(base_query, request)
        params.extend(filter_params)

        with connection.cursor() as cursor:
            cursor.execute(base_query, params)
            columns = [col[0] for col in cursor.description]
            rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

        data = []
        for kr in rows:
            pending_with = self._get_pending_with(kr['status'])

            data.append({
                'id': kr['id'],
                'request_id': kr['request_id'],
                'title': kr['title'],
                'department': kr['department_name'],
                'station_name': kr['station_name'],
                'current_status': kr['status'],
                'pending_with': pending_with,
                'submission_date': kr['created_at'].isoformat(),
                'final_decision': (
                    'Approved' if kr['status'] == 'APPROVED'
                    else 'Rejected' if kr['status'] == 'REJECTED'
                    else 'Pending'
                ),
                'rejection_reason': kr['rejection_reason']
            })

        # CSV Export
        if request.query_params.get('export') == 'csv':
            headers = [
                'Kaizen ID', 'Title', 'Department', 'Station',
                'Status', 'Pending With', 'Submission Date',
                'Decision', 'Rejection Reason'
            ]

            rows = [
                [
                    d['request_id'],
                    d['title'],
                    d['department'],
                    d['station_name'],
                    d['current_status'],
                    d['pending_with'],
                    d['submission_date'],
                    d['final_decision'],
                    d['rejection_reason'] or ''
                ]
                for d in data
            ]
            return export_csv(rows, 'my_kaizen_requests', headers)

        return Response(data)

    def _get_pending_with(self, status):
        status_map = {
            'DRAFT': 'Draft',
            'PENDING_OWN_MANAGER': 'Own Manager',
            'PENDING_OWN_HOD': 'Own HOD',
            'PENDING_CROSS_MANAGER': 'Cross-Dept Managers',
            'PENDING_CROSS_HOD': 'Cross-Dept HODs',
            'PENDING_AGM': 'AGM',
            'PENDING_GM': 'GM',
            'APPROVED': 'Completed',
            'REJECTED': 'Completed'
        }
        return status_map.get(status, status)

class DepartmentKaizenSummaryReport(APIView):
    """4.1 Department Kaizen Summary Report - For Manager, HOD"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role not in ['MANAGER', 'HOD', 'AGM', 'GM', 'ADMIN']:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        # Base SQL
        base_query = """
            SELECT
                kr.id,
                kr.request_id,
                kr.title,
                kr.current_stage,
                kr.status,
                kr.cost_estimate,
                kr.created_at,
                d.name AS department_name,
                COALESCE(
                    MAX(
                        CASE
                            WHEN de.overall_risk = 'HIGH' THEN 3
                            WHEN de.overall_risk = 'MEDIUM' THEN 2
                            WHEN de.overall_risk = 'LOW' THEN 1
                            ELSE 0
                        END
                    ), 0
                ) AS risk_score
            FROM kaizen_requests_kaizenrequest kr
            INNER JOIN departments_department d ON d.id = kr.department_id
            LEFT JOIN evaluations_departmentevaluation de
                ON de.kaizen_request_id = kr.id
        """

        params = []

        # Apply role filter (raw SQL)
        base_query, role_params = apply_role_filter(base_query, user)
        params.extend(role_params)

        # Apply common filters (raw SQL)
        base_query, common_params = apply_common_filters(base_query, request)
        params.extend(common_params)

        base_query += """
            GROUP BY
                kr.id, kr.request_id, kr.title, kr.current_stage,
                kr.status, kr.cost_estimate, kr.created_at, d.name
            ORDER BY kr.created_at DESC
        """

        with connection.cursor() as cursor:
            cursor.execute(base_query, params)
            columns = [col[0] for col in cursor.description]
            rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

        now = timezone.now()
        data = []

        for kr in rows:
            # Risk mapping
            if kr['risk_score'] == 3:
                risk_level = 'HIGH'
            elif kr['risk_score'] == 2:
                risk_level = 'MEDIUM'
            else:
                risk_level = 'LOW'

            days_in_workflow = (now - kr['created_at']).days

            data.append({
                'id': kr['id'],
                'request_id': kr['request_id'],
                'title': kr['title'],
                'department': kr['department_name'],
                'current_stage': kr['current_stage'],
                'status': kr['status'],
                'cost_estimate': float(kr['cost_estimate']),
                'risk_level': risk_level,
                'days_in_workflow': days_in_workflow,
                'created_at': kr['created_at'].isoformat()
            })

        # CSV Export
        if request.query_params.get('export') == 'csv':
            headers = [
                'Kaizen ID', 'Title', 'Department', 'Stage',
                'Status', 'Cost', 'Risk', 'Days in Workflow'
            ]

            rows = [
                [
                    d['request_id'],
                    d['title'],
                    d['department'],
                    d['current_stage'],
                    d['status'],
                    d['cost_estimate'],
                    d['risk_level'],
                    d['days_in_workflow']
                ]
                for d in data
            ]
            return export_csv(rows, 'department_kaizen_summary', headers)

        return Response(data)

class DepartmentEvaluationDetailReport(APIView):
    """4.2 Department Evaluation Detail Report - For Manager, HOD, AGM"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role not in ['MANAGER', 'HOD', 'AGM', 'GM', 'ADMIN']:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        # Base SQL
        sql = """
            SELECT
                de.id AS evaluation_id,
                kr.request_id AS kaizen_id,
                de.evaluator_role,
                CONCAT(u.first_name, ' ', u.last_name) AS evaluator_name,
                d.name AS evaluator_department,
                de.answers,
                de.created_at
            FROM evaluations_departmentevaluation de
            INNER JOIN kaizen_requests_kaizenrequest kr
                ON kr.id = de.kaizen_request_id
            INNER JOIN departments_department d
                ON d.id = de.department_id
            INNER JOIN auth_user u
                ON u.id = de.evaluator_id
            WHERE 1=1
        """

        params = []

        # Role-based department restriction
        if user.role in ['MANAGER', 'HOD'] and user.department_id:
            sql += " AND de.department_id = %s"
            params.append(user.department_id)

        # Date filters
        date_from = request.query_params.get('date_from')
        if date_from:
            sql += " AND DATE(de.created_at) >= %s"
            params.append(date_from)

        date_to = request.query_params.get('date_to')
        if date_to:
            sql += " AND DATE(de.created_at) <= %s"
            params.append(date_to)

        sql += " ORDER BY de.created_at DESC"

        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            columns = [col[0] for col in cursor.description]
            rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

        data = []

        # Expand JSON answers (same logic as ORM loop)
        for eval in rows:
            answers = eval['answers'] or []

            for answer in answers:
                data.append({
                    'kaizen_id': eval['kaizen_id'],
                    'evaluator_role': eval['evaluator_role'],
                    'evaluator_name': eval['evaluator_name'],
                    'evaluator_department': eval['evaluator_department'],
                    'question_id': answer.get('questionId', ''),
                    'question_text': answer.get('questionText', ''),
                    'answer': answer.get('answer', ''),
                    'risk_level': answer.get('riskLevel', 'LOW'),
                    'remarks': answer.get('remarks', ''),
                    'evaluation_date': eval['created_at'].isoformat()
                })

        # CSV Export
        if request.query_params.get('export') == 'csv':
            headers = [
                'Kaizen ID', 'Evaluator Role', 'Evaluator',
                'Department', 'Question', 'Answer',
                'Risk', 'Remarks', 'Date'
            ]

            rows = [
                [
                    d['kaizen_id'],
                    d['evaluator_role'],
                    d['evaluator_name'],
                    d['evaluator_department'],
                    d['question_text'][:50],
                    d['answer'],
                    d['risk_level'],
                    d['remarks'][:50] if d['remarks'] else '',
                    d['evaluation_date']
                ]
                for d in data
            ]

            return export_csv(rows, 'evaluation_details', headers)

        return Response(data)

class EvaluationRiskHeatmapReport(APIView):
    """4.3 Evaluation Risk Heatmap - For HOD, AGM, GM"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role not in ['HOD', 'AGM', 'GM', 'ADMIN']:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        # Base SQL
        sql = """
            SELECT
                de.answers,
                de.created_at,
                d.name AS department_name
            FROM evaluations_departmentevaluation de
            INNER JOIN departments_department d
                ON d.id = de.department_id
            WHERE 1=1
        """

        params = []

        # Date filters
        date_from = request.query_params.get('date_from')
        if date_from:
            sql += " AND DATE(de.created_at) >= %s"
            params.append(date_from)

        date_to = request.query_params.get('date_to')
        if date_to:
            sql += " AND DATE(de.created_at) <= %s"
            params.append(date_to)

        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            columns = [col[0] for col in cursor.description]
            rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

        # Aggregation containers (same as ORM version)
        dept_risk_counts = {}
        question_risk_counts = {}
        monthly_trends = {}

        for eval in rows:
            dept_name = eval['department_name']
            month_key = eval['created_at'].strftime('%Y-%m')

            if dept_name not in dept_risk_counts:
                dept_risk_counts[dept_name] = {'HIGH': 0, 'MEDIUM': 0, 'LOW': 0}

            if month_key not in monthly_trends:
                monthly_trends[month_key] = {'HIGH': 0, 'MEDIUM': 0, 'LOW': 0}

            answers = eval['answers'] or []

            for answer in answers:
                risk = answer.get('riskLevel', 'LOW')
                q_id = answer.get('questionId', 'unknown')

                dept_risk_counts[dept_name][risk] += 1
                monthly_trends[month_key][risk] += 1

                if q_id not in question_risk_counts:
                    question_risk_counts[q_id] = {
                        'HIGH': 0,
                        'MEDIUM': 0,
                        'LOW': 0,
                        'text': answer.get('questionText', '')
                    }

                question_risk_counts[q_id][risk] += 1

        # Top 10 high-risk questions
        high_risk_questions = sorted(
            [
                {
                    'id': qid,
                    'text': qdata['text'],
                    'high_count': qdata['HIGH'],
                    'medium_count': qdata['MEDIUM']
                }
                for qid, qdata in question_risk_counts.items()
            ],
            key=lambda x: x['high_count'],
            reverse=True
        )[:10]

        return Response({
            'department_risk': dept_risk_counts,
            'high_risk_questions': high_risk_questions,
            'monthly_trends': monthly_trends
        })

class CrossDepartmentApprovalStatusReport(APIView):
    """5.1 Cross-Department Approval Status Report - For Manager, HOD, AGM"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role not in ['MANAGER', 'HOD', 'AGM', 'GM', 'ADMIN']:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        # ---- Load all departments ----
        with connection.cursor() as cursor:
            cursor.execute("SELECT name FROM departments_department")
            departments = [row[0] for row in cursor.fetchall()]

        total_depts = len(departments)

        # ---- Base SQL for Kaizen Requests ----
        sql = """
            SELECT
                kr.id,
                kr.request_id,
                kr.title,
                kr.status,
                d.name AS initiator_department
            FROM kaizen_requests_kaizenrequest kr
            INNER JOIN departments_department d
                ON d.id = kr.department_id
            WHERE kr.status IN (
                'PENDING_CROSS_MANAGER',
                'PENDING_CROSS_HOD',
                'PENDING_AGM',
                'PENDING_GM',
                'APPROVED',
                'REJECTED'
            )
        """

        params = []

        # ---- Apply role filter (raw SQL version) ----
        sql, role_params = apply_role_filter(sql, user)
        params.extend(role_params)

        # ---- Apply common filters (raw SQL version) ----
        sql, common_params = apply_common_filters(sql, request)
        params.extend(common_params)

        sql += " ORDER BY kr.created_at DESC"

        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            columns = [col[0] for col in cursor.description]
            kaizens = [dict(zip(columns, row)) for row in cursor.fetchall()]

        data = []

        for kr in kaizens:
            kaizen_id = kr['id']
            initiator_dept = kr['initiator_department']

            # ---- Manager approvals ----
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT d.name
                    FROM approvals_managerapproval ma
                    INNER JOIN departments_department d
                        ON d.id = ma.department_id
                    WHERE ma.kaizen_request_id = %s
                      AND ma.stage_type = 'CROSS_MANAGER'
                      AND ma.decision = 'APPROVED'
                """, [kaizen_id])
                mgr_approved = [row[0] for row in cursor.fetchall()]

            # ---- HOD approvals ----
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT d.name
                    FROM approvals_hodapproval ha
                    INNER JOIN departments_department d
                        ON d.id = ha.department_id
                    WHERE ha.kaizen_request_id = %s
                      AND ha.stage_type = 'CROSS_HOD'
                      AND ha.decision = 'APPROVED'
                """, [kaizen_id])
                hod_approved = [row[0] for row in cursor.fetchall()]

            pending_mgr = [
                d for d in departments
                if d != initiator_dept and d not in mgr_approved
            ]

            pending_hod = [
                d for d in departments
                if d != initiator_dept and d not in hod_approved
            ]

            mgr_completion = (
                (len(mgr_approved) / (total_depts - 1)) * 100
                if total_depts > 1 else 100
            )

            hod_completion = (
                (len(hod_approved) / (total_depts - 1)) * 100
                if total_depts > 1 else 100
            )

            data.append({
                'id': kaizen_id,
                'request_id': kr['request_id'],
                'title': kr['title'],
                'initiator_department': initiator_dept,
                'pending_manager_depts': pending_mgr,
                'pending_hod_depts': pending_hod,
                'manager_completion': round(mgr_completion, 1),
                'hod_completion': round(hod_completion, 1),
                'status': kr['status']
            })

        # ---- CSV Export ----
        if request.query_params.get('export') == 'csv':
            headers = [
                'Kaizen ID', 'Title', 'Department',
                'Pending Managers', 'Pending HODs',
                'Mgr %', 'HOD %', 'Status'
            ]

            rows = [
                [
                    d['request_id'],
                    d['title'],
                    d['initiator_department'],
                    ','.join(d['pending_manager_depts']),
                    ','.join(d['pending_hod_depts']),
                    d['manager_completion'],
                    d['hod_completion'],
                    d['status']
                ]
                for d in data
            ]

            return export_csv(rows, 'cross_dept_approval_status', headers)

        return Response(data)

class CrossDepartmentRejectionAnalysisReport(APIView):
    """5.2 Cross-Department Rejection Analysis - For HOD, AGM, GM"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role not in ['HOD', 'AGM', 'GM', 'ADMIN']:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        # ---- Base SQL ----
        sql = """
            SELECT
                kr.request_id,
                COALESCE(ru.role, 'Unknown') AS rejected_by_role,
                COALESCE(CONCAT(ru.first_name, ' ', ru.last_name), 'Unknown') AS rejected_by_name,
                COALESCE(kr.rejected_by_department, 'Unknown') AS rejected_department,
                COALESCE(kr.rejection_reason, 'No reason provided') AS rejection_reason,
                d.name AS initiator_department,
                kr.updated_at
            FROM kaizen_requests_kaizenrequest kr
            INNER JOIN departments_department d
                ON d.id = kr.department_id
            LEFT JOIN auth_user ru
                ON ru.id = kr.rejected_by_id
            WHERE kr.status = 'REJECTED'
        """

        params = []

        # ---- Apply role-based filter (raw SQL version) ----
        sql, role_params = apply_role_filter(sql, user)
        params.extend(role_params)

        # ---- Date filters ----
        date_from = request.query_params.get('date_from')
        if date_from:
            sql += " AND DATE(kr.created_at) >= %s"
            params.append(date_from)

        date_to = request.query_params.get('date_to')
        if date_to:
            sql += " AND DATE(kr.created_at) <= %s"
            params.append(date_to)

        sql += " ORDER BY kr.updated_at DESC"

        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            columns = [col[0] for col in cursor.description]
            rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

        # ---- Detailed rejection data ----
        rejection_data = []
        for r in rows:
            rejection_data.append({
                'request_id': r['request_id'],
                'rejected_by_role': r['rejected_by_role'],
                'rejected_by_name': r['rejected_by_name'],
                'rejected_department': r['rejected_department'],
                'rejection_reason': r['rejection_reason'],
                'initiator_department': r['initiator_department'],
                'rejected_at': r['updated_at'].isoformat()
            })

        # ---- Summary aggregations (same logic as ORM) ----
        by_role = {}
        by_dept = {}
        by_reason = {}

        for item in rejection_data:
            role = item['rejected_by_role']
            dept = item['rejected_department']
            reason = item['rejection_reason'][:50] if item['rejection_reason'] else 'Unknown'

            by_role[role] = by_role.get(role, 0) + 1
            by_dept[dept] = by_dept.get(dept, 0) + 1
            by_reason[reason] = by_reason.get(reason, 0) + 1

        # ---- CSV Export ----
        if request.query_params.get('export') == 'csv':
            headers = [
                'Kaizen ID', 'Rejected By Role',
                'Rejected By', 'Department', 'Reason'
            ]

            rows = [
                [
                    d['request_id'],
                    d['rejected_by_role'],
                    d['rejected_by_name'],
                    d['rejected_department'],
                    d['rejection_reason'][:100]
                ]
                for d in rejection_data
            ]

            return export_csv(rows, 'rejection_analysis', headers)

        return Response({
            'rejections': rejection_data,
            'summary': {
                'by_role': by_role,
                'by_department': by_dept,
                'by_reason': dict(
                    sorted(by_reason.items(), key=lambda x: x[1], reverse=True)[:10]
                )
            }
        })

class KaizenPipelineReport(APIView):
    """6.1 Kaizen Pipeline / Funnel Report - For AGM, GM"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role not in ['AGM', 'GM', 'ADMIN']:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        # ---- Base SQL ----
        sql = """
            SELECT
                kr.status,
                COUNT(kr.id) AS count
            FROM kaizen_requests_kaizenrequest kr
            WHERE 1=1
        """

        params = []

        # ---- Apply common filters (raw SQL version) ----
        sql, common_params = apply_common_filters(sql, request)
        params.extend(common_params)

        sql += " GROUP BY kr.status"

        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()

        # ---- Status order (same as ORM version) ----
        status_order = [
            'DRAFT',
            'PENDING_OWN_MANAGER',
            'PENDING_OWN_HOD',
            'PENDING_CROSS_MANAGER',
            'PENDING_CROSS_HOD',
            'PENDING_AGM',
            'PENDING_GM',
            'APPROVED',
            'REJECTED'
        ]

        pipeline_data = {s: 0 for s in status_order}

        for status, count in rows:
            if status in pipeline_data:
                pipeline_data[status] = count

        total = sum(pipeline_data.values())

        funnel = []
        for s in status_order:
            funnel.append({
                'stage': s.replace('PENDING_', '').replace('_', ' ').title(),
                'count': pipeline_data[s],
                'percentage': round(
                    (pipeline_data[s] / total) * 100, 1
                ) if total > 0 else 0
            })

        return Response({
            'total': total,
            'approved': pipeline_data['APPROVED'],
            'rejected': pipeline_data['REJECTED'],
            'pending': total - pipeline_data['APPROVED'] - pipeline_data['REJECTED'],
            'funnel': funnel,
            'pipeline': pipeline_data
        })

class CostImpactReport(APIView):
    """6.2 Cost Impact & Approval Limit Report - For Accounts, AGM, GM"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role not in ['AGM', 'GM', 'ADMIN']:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        # ---- Base SQL ----
        sql = """
            SELECT
                kr.id,
                kr.request_id,
                kr.title,
                d.name AS department,
                COALESCE(kr.cost_estimate, 0) AS cost_estimate,
                kr.status,
                kr.requires_process_addition,
                kr.requires_manpower_addition
            FROM kaizen_requests_kaizenrequest kr
            JOIN departments_department d ON d.id = kr.department_id
            WHERE 1=1
        """

        params = []

        # ---- Apply common filters (RAW SQL version) ----
        sql, filter_params = apply_common_filters(sql, request)
        params.extend(filter_params)

        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()

        data = []
        total_cost = 0.0
        approved_cost = 0.0

        hod_count = agm_count = gm_count = 0

        for row in rows:
            (
                kr_id,
                request_id,
                title,
                department,
                cost_estimate,
                status,
                requires_process,
                requires_manpower
            ) = row

            cost = float(cost_estimate or 0)

            # ---- Approval level logic (same as ORM) ----
            if cost > 100000:
                approval_level = 'GM'
                gm_count += 1
            elif cost > 50000 or requires_process or requires_manpower:
                approval_level = 'AGM'
                agm_count += 1
            else:
                approval_level = 'HOD'
                hod_count += 1

            total_cost += cost
            if status == 'APPROVED':
                approved_cost += cost

            data.append({
                'id': kr_id,
                'request_id': request_id,
                'title': title,
                'department': department,
                'cost_estimate': cost,
                'approval_level_required': approval_level,
                'status': status,
                'requires_process': requires_process,
                'requires_manpower': requires_manpower
            })

        # ---- CSV Export ----
        if request.query_params.get('export') == 'csv':
            headers = [
                'Kaizen ID',
                'Title',
                'Department',
                'Cost',
                'Approval Level',
                'Status',
                'Process Change',
                'Manpower'
            ]
            rows = [
                [
                    d['request_id'],
                    d['title'],
                    d['department'],
                    d['cost_estimate'],
                    d['approval_level_required'],
                    d['status'],
                    d['requires_process'],
                    d['requires_manpower']
                ]
                for d in data
            ]
            return export_csv(rows, 'cost_impact', headers)

        return Response({
            'requests': data,
            'summary': {
                'total_cost': total_cost,
                'approved_cost': approved_cost,
                'pending_cost': total_cost - approved_cost,
                'by_level': {
                    'hod': hod_count,
                    'agm': agm_count,
                    'gm': gm_count
                }
            }
        })

class BudgetUtilizationReport(APIView):
    """6.3 Budget Utilization Report - For Accounts, AGM, GM"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role not in ['AGM', 'GM', 'ADMIN']:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        params = []

        # -------------------------------
        # 1️⃣ By Department (Approved)
        # -------------------------------
        dept_sql = """
            SELECT
                d.name AS department,
                COALESCE(SUM(kr.cost_estimate), 0) AS total_cost,
                COUNT(kr.id) AS count
            FROM kaizen_requests_kaizenrequest kr
            JOIN departments_department d ON d.id = kr.department_id
            WHERE kr.status = 'APPROVED'
        """

        if request.query_params.get('date_from'):
            dept_sql += " AND DATE(kr.created_at) >= %s"
            params.append(request.query_params.get('date_from'))

        if request.query_params.get('date_to'):
            dept_sql += " AND DATE(kr.created_at) <= %s"
            params.append(request.query_params.get('date_to'))

        dept_sql += " GROUP BY d.name ORDER BY d.name"

        with connection.cursor() as cursor:
            cursor.execute(dept_sql, params)
            dept_rows = cursor.fetchall()

        by_department = [
            {
                'department__name': row[0],
                'total_cost': float(row[1]),
                'count': row[2]
            }
            for row in dept_rows
        ]

        # -------------------------------
        # 2️⃣ Monthly Spend (Approved)
        # -------------------------------
        month_sql = """
            SELECT
                DATE_TRUNC('month', kr.created_at) AS month,
                COALESCE(SUM(kr.cost_estimate), 0) AS total,
                COUNT(kr.id) AS count
            FROM kaizen_requests_kaizenrequest kr
            WHERE kr.status = 'APPROVED'
        """

        month_params = []

        if request.query_params.get('date_from'):
            month_sql += " AND DATE(kr.created_at) >= %s"
            month_params.append(request.query_params.get('date_from'))

        if request.query_params.get('date_to'):
            month_sql += " AND DATE(kr.created_at) <= %s"
            month_params.append(request.query_params.get('date_to'))

        month_sql += " GROUP BY month ORDER BY month"

        with connection.cursor() as cursor:
            cursor.execute(month_sql, month_params)
            month_rows = cursor.fetchall()

        monthly_spend = [
            {
                'month': row[0].strftime('%Y-%m') if row[0] else '',
                'total': float(row[1]),
                'count': row[2]
            }
            for row in month_rows
        ]

        # -------------------------------
        # 3️⃣ Totals (Approved)
        # -------------------------------
        total_sql = """
            SELECT
                COALESCE(SUM(cost_estimate), 0) AS total_cost,
                COUNT(id) AS total_count
            FROM kaizen_requests_kaizenrequest
            WHERE status = 'APPROVED'
        """

        total_params = []

        if request.query_params.get('date_from'):
            total_sql += " AND DATE(created_at) >= %s"
            total_params.append(request.query_params.get('date_from'))

        if request.query_params.get('date_to'):
            total_sql += " AND DATE(created_at) <= %s"
            total_params.append(request.query_params.get('date_to'))

        with connection.cursor() as cursor:
            cursor.execute(total_sql, total_params)
            total_cost, total_count = cursor.fetchone()

        return Response({
            'by_department': by_department,
            'monthly_spend': monthly_spend,
            'total_approved_cost': float(total_cost or 0),
            'total_approved_count': total_count
        })

class ManpowerProcessImpactReport(APIView):
    """6.4 Manpower & Process Impact Report - For AGM, GM"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role not in ['AGM', 'GM', 'ADMIN']:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        sql = """
            SELECT
                kr.id,
                kr.request_id,
                kr.title,
                d.name AS department,
                kr.requires_manpower_addition,
                kr.requires_process_addition,
                kr.cost_estimate,
                kr.status
            FROM kaizen_requests_kaizenrequest kr
            JOIN departments_department d ON d.id = kr.department_id
            WHERE
                (kr.requires_process_addition = TRUE
                 OR kr.requires_manpower_addition = TRUE)
        """

        params = []

        # -------------------------------
        # Apply common filters (RAW SQL)
        # -------------------------------
        qp = request.query_params

        if qp.get('date_from'):
            sql += " AND DATE(kr.created_at) >= %s"
            params.append(qp.get('date_from'))

        if qp.get('date_to'):
            sql += " AND DATE(kr.created_at) <= %s"
            params.append(qp.get('date_to'))

        if qp.get('department'):
            sql += " AND kr.department_id = %s"
            params.append(qp.get('department'))

        if qp.get('status'):
            sql += " AND kr.status = %s"
            params.append(qp.get('status'))

        if qp.get('cost_min'):
            sql += " AND kr.cost_estimate >= %s"
            params.append(qp.get('cost_min'))

        if qp.get('cost_max'):
            sql += " AND kr.cost_estimate <= %s"
            params.append(qp.get('cost_max'))

        sql += " ORDER BY kr.created_at DESC"

        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()

        data = []
        for row in rows:
            data.append({
                'id': row[0],
                'request_id': row[1],
                'title': row[2],
                'department': row[3],
                'requires_manpower': row[4],
                'requires_process': row[5],
                'cost_estimate': float(row[6]),
                'status': row[7]
            })

        # -------------------------------
        # Summary Calculation
        # -------------------------------
        summary = {
            'manpower_only': len([
                d for d in data
                if d['requires_manpower'] and not d['requires_process']
            ]),
            'process_only': len([
                d for d in data
                if d['requires_process'] and not d['requires_manpower']
            ]),
            'both': len([
                d for d in data
                if d['requires_process'] and d['requires_manpower']
            ]),
            'total': len(data)
        }

        # -------------------------------
        # CSV Export
        # -------------------------------
        if request.query_params.get('export') == 'csv':
            headers = [
                'Kaizen ID', 'Title', 'Department',
                'Manpower', 'Process', 'Cost', 'Status'
            ]
            rows = [
                [
                    d['request_id'], d['title'], d['department'],
                    d['requires_manpower'], d['requires_process'],
                    d['cost_estimate'], d['status']
                ]
                for d in data
            ]
            return export_csv(rows, 'manpower_process_impact', headers)

        return Response({
            'requests': data,
            'summary': summary
        })

class HighRiskKaizenReport(APIView):
    """7.1 High-Risk Kaizen Report - For HOD, AGM, GM"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role not in ['HOD', 'AGM', 'GM', 'ADMIN']:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        params = []

        # ---------------------------------------------------
        # Base SQL: High-risk OR rejected-for-risk Kaizens
        # ---------------------------------------------------
        sql = """
            SELECT DISTINCT
                kr.id,
                kr.request_id,
                kr.title,
                d.name AS department,
                kr.status,
                kr.rejection_reason
            FROM kaizen_requests_kaizenrequest kr
            JOIN departments_department d ON d.id = kr.department_id
            LEFT JOIN department_evaluation_departmentevaluation de
                   ON de.kaizen_request_id = kr.id
            WHERE
                de.overall_risk = 'HIGH'
                OR (
                    kr.status = 'REJECTED'
                    AND kr.rejection_reason ILIKE '%risk%'
                )
        """

        # ---------------------------------------------------
        # Role-based filter (RAW SQL version)
        # ---------------------------------------------------
        if user.role == 'INITIATOR':
            sql += " AND kr.initiator_id = %s"
            params.append(user.id)

        elif user.role == 'MANAGER':
            sql += """
                AND (
                    kr.department_id = %s
                    OR (
                        kr.status = 'PENDING_CROSS_MANAGER'
                        AND kr.department_id <> %s
                        AND kr.id NOT IN (
                            SELECT kaizen_request_id
                            FROM approvals_managerapproval
                            WHERE department_id = %s
                              AND stage_type = 'CROSS_MANAGER'
                        )
                    )
                )
            """
            params.extend([user.department_id, user.department_id, user.department_id])

        elif user.role == 'HOD':
            sql += """
                AND (
                    kr.department_id = %s
                    OR (
                        kr.status = 'PENDING_CROSS_HOD'
                        AND kr.department_id <> %s
                        AND kr.id NOT IN (
                            SELECT kaizen_request_id
                            FROM approvals_hodapproval
                            WHERE department_id = %s
                              AND stage_type = 'CROSS_HOD'
                        )
                    )
                )
            """
            params.extend([user.department_id, user.department_id, user.department_id])

        # AGM / GM / ADMIN → full access (no extra filter)

        # ---------------------------------------------------
        # Common filters (RAW SQL)
        # ---------------------------------------------------
        qp = request.query_params

        if qp.get('date_from'):
            sql += " AND DATE(kr.created_at) >= %s"
            params.append(qp.get('date_from'))

        if qp.get('date_to'):
            sql += " AND DATE(kr.created_at) <= %s"
            params.append(qp.get('date_to'))

        if qp.get('department'):
            sql += " AND kr.department_id = %s"
            params.append(qp.get('department'))

        if qp.get('status'):
            sql += " AND kr.status = %s"
            params.append(qp.get('status'))

        if qp.get('cost_min'):
            sql += " AND kr.cost_estimate >= %s"
            params.append(qp.get('cost_min'))

        if qp.get('cost_max'):
            sql += " AND kr.cost_estimate <= %s"
            params.append(qp.get('cost_max'))

        sql += " ORDER BY kr.created_at DESC"

        # ---------------------------------------------------
        # Execute main query
        # ---------------------------------------------------
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            kaizen_rows = cursor.fetchall()

        # ---------------------------------------------------
        # Fetch high-risk departments per Kaizen (bulk)
        # ---------------------------------------------------
        kaizen_ids = [row[0] for row in kaizen_rows]
        high_risk_map = {}

        if kaizen_ids:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        de.kaizen_request_id,
                        dept.name
                    FROM department_evaluation_departmentevaluation de
                    JOIN departments_department dept
                      ON dept.id = de.department_id
                    WHERE
                        de.overall_risk = 'HIGH'
                        AND de.kaizen_request_id IN %s
                    """,
                    [tuple(kaizen_ids)]
                )
                for kid, dept_name in cursor.fetchall():
                    high_risk_map.setdefault(kid, []).append(dept_name)

        # ---------------------------------------------------
        # Build response
        # ---------------------------------------------------
        data = []
        for row in kaizen_rows:
            data.append({
                'id': row[0],
                'request_id': row[1],
                'title': row[2],
                'department': row[3],
                'high_risk_departments': high_risk_map.get(row[0], []),
                'status': row[4],
                'rejection_reason': row[5] if row[4] == 'REJECTED' else None
            })

        # ---------------------------------------------------
        # CSV Export
        # ---------------------------------------------------
        if request.query_params.get('export') == 'csv':
            headers = [
                'Kaizen ID', 'Title', 'Department',
                'High Risk Depts', 'Status', 'Rejection Reason'
            ]
            rows = [
                [
                    d['request_id'],
                    d['title'],
                    d['department'],
                    ','.join(d['high_risk_departments']),
                    d['status'],
                    d['rejection_reason'] or ''
                ]
                for d in data
            ]
            return export_csv(rows, 'high_risk_kaizen', headers)

        return Response(data)

class ComplianceDocumentationReport(APIView):
    """7.2 Compliance & Documentation Report - For Admin, AGM"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role not in ['AGM', 'GM', 'ADMIN']:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        params = []

        # --------------------------------------------------
        # Base SQL (Kaizen + Department + Attachments)
        # --------------------------------------------------
        sql = """
            SELECT
                kr.id,
                kr.request_id,
                kr.title,
                d.name AS department,
                kr.status,
                COALESCE(
                    ARRAY_AGG(ka.file_name)
                    FILTER (WHERE ka.file_name IS NOT NULL),
                    '{}'
                ) AS attachments
            FROM kaizen_requests_kaizenrequest kr
            JOIN departments_department d
              ON d.id = kr.department_id
            LEFT JOIN kaizen_requests_kaizenattachment ka
              ON ka.kaizen_request_id = kr.id
            WHERE 1=1
        """

        # --------------------------------------------------
        # Common Filters (RAW SQL version)
        # --------------------------------------------------
        qp = request.query_params

        if qp.get('date_from'):
            sql += " AND DATE(kr.created_at) >= %s"
            params.append(qp.get('date_from'))

        if qp.get('date_to'):
            sql += " AND DATE(kr.created_at) <= %s"
            params.append(qp.get('date_to'))

        if qp.get('department'):
            sql += " AND kr.department_id = %s"
            params.append(qp.get('department'))

        if qp.get('status'):
            sql += " AND kr.status = %s"
            params.append(qp.get('status'))

        if qp.get('cost_min'):
            sql += " AND kr.cost_estimate >= %s"
            params.append(qp.get('cost_min'))

        if qp.get('cost_max'):
            sql += " AND kr.cost_estimate <= %s"
            params.append(qp.get('cost_max'))

        sql += """
            GROUP BY
                kr.id,
                kr.request_id,
                kr.title,
                d.name,
                kr.status
            ORDER BY kr.created_at DESC
        """

        # --------------------------------------------------
        # Execute SQL
        # --------------------------------------------------
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()

        # --------------------------------------------------
        # Build Response Data
        # --------------------------------------------------
        data = []

        for row in rows:
            attachments = [a.lower() for a in row[5]]

            has_pfmea = any('pfmea' in a for a in attachments)
            has_crr = any('crr' in a for a in attachments)
            has_checksheet = any('check' in a for a in attachments)

            missing_docs = []
            if not has_pfmea:
                missing_docs.append('PFMEA')
            if not has_crr:
                missing_docs.append('CRR')
            if not has_checksheet:
                missing_docs.append('Checksheet')

            data.append({
                'id': row[0],
                'request_id': row[1],
                'title': row[2],
                'department': row[3],
                'status': row[4],
                'has_pfmea': has_pfmea,
                'has_crr': has_crr,
                'has_checksheet': has_checksheet,
                'attachment_count': len(row[5]),
                'missing_docs': missing_docs
            })

        incomplete = [d for d in data if d['missing_docs']]

        # --------------------------------------------------
        # CSV Export
        # --------------------------------------------------
        if request.query_params.get('export') == 'csv':
            headers = [
                'Kaizen ID', 'Title', 'Department',
                'Status', 'PFMEA', 'CRR', 'Checksheet', 'Missing'
            ]
            rows = [
                [
                    d['request_id'],
                    d['title'],
                    d['department'],
                    d['status'],
                    d['has_pfmea'],
                    d['has_crr'],
                    d['has_checksheet'],
                    ','.join(d['missing_docs'])
                ]
                for d in data
            ]
            return export_csv(rows, 'compliance_documentation', headers)

        # --------------------------------------------------
        # Final Response
        # --------------------------------------------------
        return Response({
            'requests': data,
            'summary': {
                'total': len(data),
                'complete': len(data) - len(incomplete),
                'incomplete': len(incomplete),
                'missing_pfmea': len([d for d in data if not d['has_pfmea']]),
                'missing_crr': len([d for d in data if not d['has_crr']]),
                'missing_checksheet': len([d for d in data if not d['has_checksheet']])
            }
        })

class AuditTrailReport(APIView):
    """7.3 Audit Trail Report - For Admin, AGM, GM"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role not in ['AGM', 'GM', 'ADMIN']:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        params = []

        # --------------------------------------------------
        # Base SQL (AuditLog + User + Department)
        # --------------------------------------------------
        sql = """
            SELECT
                al.id,
                al.action,
                al.details,
                al.created_at,
                u.first_name,
                u.last_name,
                u.role,
                d.name AS department
            FROM audit_auditlog al
            LEFT JOIN users_user u
              ON u.id = al.user_id
            LEFT JOIN departments_department d
              ON d.id = u.department_id
            WHERE 1=1
        """

        # --------------------------------------------------
        # Filters (RAW SQL)
        # --------------------------------------------------
        qp = request.query_params

        if qp.get('date_from'):
            sql += " AND DATE(al.created_at) >= %s"
            params.append(qp.get('date_from'))

        if qp.get('date_to'):
            sql += " AND DATE(al.created_at) <= %s"
            params.append(qp.get('date_to'))

        if qp.get('kaizen_id'):
            # JSON contains request_id
            sql += " AND al.details::jsonb @> %s::jsonb"
            params.append(
                '{"request_id": "%s"}' % qp.get('kaizen_id')
            )

        if qp.get('action'):
            sql += " AND al.action ILIKE %s"
            params.append(f"%{qp.get('action')}%")

        # --------------------------------------------------
        # Ordering & Limit
        # --------------------------------------------------
        sql += """
            ORDER BY al.created_at DESC
            LIMIT 500
        """

        # --------------------------------------------------
        # Execute SQL
        # --------------------------------------------------
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()

        # --------------------------------------------------
        # Build Response Data
        # --------------------------------------------------
        data = []

        for row in rows:
            first_name = row[4] or ''
            last_name = row[5] or ''
            full_name = (first_name + ' ' + last_name).strip() or 'System'

            role = row[6] or 'System'
            department = row[7] or ''

            details = row[2] or {}
            kaizen_id = details.get('request_id', '') if isinstance(details, dict) else ''

            data.append({
                'id': row[0],
                'kaizen_id': kaizen_id,
                'action': row[1],
                'user': full_name,
                'role': role,
                'department': department,
                'timestamp': row[3].isoformat(),
                'remarks': str(details)[:100] if details else ''
            })

        # --------------------------------------------------
        # CSV Export
        # --------------------------------------------------
        if request.query_params.get('export') == 'csv':
            headers = [
                'Kaizen ID', 'Action', 'User',
                'Role', 'Department', 'Timestamp', 'Remarks'
            ]
            rows = [
                [
                    d['kaizen_id'],
                    d['action'],
                    d['user'],
                    d['role'],
                    d['department'],
                    d['timestamp'],
                    d['remarks']
                ]
                for d in data
            ]
            return export_csv(rows, 'audit_trail', headers)

        return Response(data)

class SLADelayReport(APIView):
    """8.1 SLA & Delay Report - For HOD, AGM, GM"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role not in ['HOD', 'AGM', 'GM', 'ADMIN']:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        sla_targets = {
            'PENDING_OWN_MANAGER': 24,
            'PENDING_OWN_HOD': 24,
            'PENDING_CROSS_MANAGER': 48,
            'PENDING_CROSS_HOD': 48,
            'PENDING_AGM': 48,
            'PENDING_GM': 72
        }

        params = []

        # --------------------------------------------------
        # Base SQL (Pending Kaizens only)
        # --------------------------------------------------
        sql = """
            SELECT
                kr.id,
                kr.request_id,
                kr.title,
                d.name AS department,
                kr.status,
                kr.updated_at
            FROM kaizen_requests_kaizenrequest kr
            JOIN departments_department d
              ON d.id = kr.department_id
            WHERE kr.status IN %s
        """

        params.append(tuple(sla_targets.keys()))

        # --------------------------------------------------
        # Role-based filtering (RAW SQL)
        # --------------------------------------------------
        if user.role == 'INITIATOR':
            sql += " AND kr.initiator_id = %s"
            params.append(user.id)

        elif user.role == 'MANAGER':
            sql += """
                AND (
                    kr.department_id = %s
                    OR (
                        kr.status = 'PENDING_CROSS_MANAGER'
                        AND kr.department_id <> %s
                        AND kr.id NOT IN (
                            SELECT kaizen_request_id
                            FROM approvals_managerapproval
                            WHERE department_id = %s
                              AND stage_type = 'CROSS_MANAGER'
                        )
                    )
                )
            """
            params.extend([user.department_id, user.department_id, user.department_id])

        elif user.role == 'HOD':
            sql += """
                AND (
                    kr.department_id = %s
                    OR (
                        kr.status = 'PENDING_CROSS_HOD'
                        AND kr.department_id <> %s
                        AND kr.id NOT IN (
                            SELECT kaizen_request_id
                            FROM approvals_hodapproval
                            WHERE department_id = %s
                              AND stage_type = 'CROSS_HOD'
                        )
                    )
                )
            """
            params.extend([user.department_id, user.department_id, user.department_id])

        # AGM / GM / ADMIN → full access

        # --------------------------------------------------
        # Common Filters (RAW SQL)
        # --------------------------------------------------
        qp = request.query_params

        if qp.get('date_from'):
            sql += " AND DATE(kr.created_at) >= %s"
            params.append(qp.get('date_from'))

        if qp.get('date_to'):
            sql += " AND DATE(kr.created_at) <= %s"
            params.append(qp.get('date_to'))

        if qp.get('department'):
            sql += " AND kr.department_id = %s"
            params.append(qp.get('department'))

        if qp.get('status'):
            sql += " AND kr.status = %s"
            params.append(qp.get('status'))

        if qp.get('cost_min'):
            sql += " AND kr.cost_estimate >= %s"
            params.append(qp.get('cost_min'))

        if qp.get('cost_max'):
            sql += " AND kr.cost_estimate <= %s"
            params.append(qp.get('cost_max'))

        sql += " ORDER BY kr.updated_at ASC"

        # --------------------------------------------------
        # Execute SQL
        # --------------------------------------------------
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()

        now = timezone.now()
        data = []

        # --------------------------------------------------
        # SLA Computation (Python logic preserved)
        # --------------------------------------------------
        for row in rows:
            status = row[4]
            updated_at = row[5]

            hours_elapsed = (now - updated_at).total_seconds() / 3600
            target = sla_targets.get(status, 24)
            delay_hours = max(0, hours_elapsed - target)

            data.append({
                'id': row[0],
                'request_id': row[1],
                'title': row[2],
                'department': row[3],
                'current_stage': status.replace('PENDING_', '').replace('_', ' ').title(),
                'sla_target_hours': target,
                'actual_hours': round(hours_elapsed, 1),
                'delay_hours': round(delay_hours, 1),
                'is_delayed': delay_hours > 0,
                'last_updated': updated_at.isoformat()
            })

        delayed = [d for d in data if d['is_delayed']]

        # --------------------------------------------------
        # CSV Export
        # --------------------------------------------------
        if request.query_params.get('export') == 'csv':
            headers = [
                'Kaizen ID', 'Title', 'Department',
                'Stage', 'SLA Target (hrs)',
                'Actual (hrs)', 'Delay (hrs)', 'Delayed'
            ]
            rows = [
                [
                    d['request_id'],
                    d['title'],
                    d['department'],
                    d['current_stage'],
                    d['sla_target_hours'],
                    d['actual_hours'],
                    d['delay_hours'],
                    d['is_delayed']
                ]
                for d in data
            ]
            return export_csv(rows, 'sla_delay', headers)

        # --------------------------------------------------
        # Final Response
        # --------------------------------------------------
        return Response({
            'requests': data,
            'summary': {
                'total_pending': len(data),
                'delayed': len(delayed),
                'on_track': len(data) - len(delayed),
                'avg_delay_hours': round(
                    sum(d['delay_hours'] for d in delayed) / len(delayed),
                    1
                ) if delayed else 0
            }
        })

class ApprovalTATReport(APIView):
    """8.2 Approval Turnaround Time (TAT) Report - For AGM, GM"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role not in ['AGM', 'GM', 'ADMIN']:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        params = []

        # --------------------------------------------------
        # Base SQL – Completed Kaizens only
        # --------------------------------------------------
        sql = """
            SELECT
                kr.request_id,
                kr.status,
                kr.created_at,
                kr.updated_at,
                EXTRACT(EPOCH FROM (kr.updated_at - kr.created_at)) / 3600 AS total_hours
            FROM kaizen_requests_kaizenrequest kr
            WHERE kr.status IN ('APPROVED', 'REJECTED')
        """

        # --------------------------------------------------
        # Date Filters (RAW SQL)
        # --------------------------------------------------
        qp = request.query_params

        if qp.get('date_from'):
            sql += " AND DATE(kr.created_at) >= %s"
            params.append(qp.get('date_from'))

        if qp.get('date_to'):
            sql += " AND DATE(kr.created_at) <= %s"
            params.append(qp.get('date_to'))

        # --------------------------------------------------
        # Execute SQL
        # --------------------------------------------------
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()

        tat_data = []

        # --------------------------------------------------
        # Build Response Data
        # --------------------------------------------------
        for row in rows:
            total_hours = round(row[4], 1)

            tat_data.append({
                'request_id': row[0],
                'status': row[1],
                'total_hours': total_hours,
                'total_days': round(total_hours / 24, 1)
            })

        # --------------------------------------------------
        # Empty Result Handling
        # --------------------------------------------------
        if not tat_data:
            return Response({
                'requests': [],
                'summary': {
                    'avg_hours': 0,
                    'min_hours': 0,
                    'max_hours': 0
                }
            })

        # --------------------------------------------------
        # Summary Calculations
        # --------------------------------------------------
        hours_list = [d['total_hours'] for d in tat_data]

        avg_hours = sum(hours_list) / len(hours_list)
        min_hours = min(hours_list)
        max_hours = max(hours_list)

        fastest = sorted(tat_data, key=lambda x: x['total_hours'])[:5]
        slowest = sorted(tat_data, key=lambda x: x['total_hours'], reverse=True)[:5]

        # --------------------------------------------------
        # Final Response
        # --------------------------------------------------
        return Response({
            'summary': {
                'avg_hours': round(avg_hours, 1),
                'avg_days': round(avg_hours / 24, 1),
                'min_hours': round(min_hours, 1),
                'max_hours': round(max_hours, 1),
                'total_completed': len(tat_data)
            },
            'fastest': fastest,
            'slowest': slowest
        })

class NotificationDeliveryReport(APIView):
    """9.1 Notification Delivery Report - For System Admin"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != 'ADMIN':
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        params = []

        # --------------------------------------------------
        # Raw SQL Query
        # --------------------------------------------------
        sql = """
            SELECT id, action, details, created_at
            FROM audit_auditlog
            WHERE action IN (
                'EMAIL_SENT', 'EMAIL_FAILED', 
                'WHATSAPP_SENT', 'WHATSAPP_FAILED', 
                'EMAIL_TEST_SENT', 'WHATSAPP_TEST_SENT'
            )
            ORDER BY created_at DESC
            LIMIT 200
        """

        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()

        data = []
        for row in rows:
            log_id = row[0]
            action = row[1]
            details = row[2] or {}
            created_at = row[3]

            is_email = 'EMAIL' in action
            status_str = 'Sent' if 'SENT' in action and 'FAILED' not in action else 'Failed'
            failure_reason = details.get('error', '') if 'FAILED' in action and details else ''

            data.append({
                'id': log_id,
                'notification_type': 'Email' if is_email else 'WhatsApp',
                'trigger_event': action,
                'status': status_str,
                'failure_reason': failure_reason,
                'timestamp': created_at.isoformat()
            })

        return Response(data)

class UserActivityReport(APIView):
    """9.2 User Activity Report - For System Admin"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != 'ADMIN':
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        data = []

        # --------------------------------------------------
        # Raw SQL to get users and their department
        # --------------------------------------------------
        user_sql = """
            SELECT u.id, u.username, u.first_name, u.last_name, u.role, u.department_id, u.last_login, u.is_active, d.name
            FROM auth_user u
            LEFT JOIN departments_department d ON u.department_id = d.id
        """

        with connection.cursor() as cursor:
            cursor.execute(user_sql)
            users = cursor.fetchall()

        for row in users:
            user_id = row[0]
            username = row[1]
            first_name = row[2]
            last_name = row[3]
            role = row[4]
            department_name = row[8] or ''
            last_login = row[6].isoformat() if row[6] else 'Never'
            is_active = row[7]

            # --------------------------------------------------
            # Count Manager approvals (APPROVED/REJECTED)
            # --------------------------------------------------
            cursor.execute("""
                SELECT COUNT(*) FROM approvals_managerapproval
                WHERE manager_id = %s AND decision IN ('APPROVED', 'REJECTED')
            """, [user_id])
            mgr_approvals = cursor.fetchone()[0]

            # --------------------------------------------------
            # Count HOD approvals (APPROVED/REJECTED)
            # --------------------------------------------------
            cursor.execute("""
                SELECT COUNT(*) FROM approvals_hodapproval
                WHERE hod_id = %s AND decision IN ('APPROVED', 'REJECTED')
            """, [user_id])
            hod_approvals = cursor.fetchone()[0]

            approval_count = mgr_approvals + hod_approvals

            # --------------------------------------------------
            # Count Audit actions
            # --------------------------------------------------
            cursor.execute("""
                SELECT COUNT(*) FROM audit_auditlog
                WHERE user_id = %s
            """, [user_id])
            actions_count = cursor.fetchone()[0]

            data.append({
                'id': user_id,
                'username': username,
                'full_name': f"{first_name} {last_name}".strip(),
                'role': role,
                'department': department_name,
                'actions_count': actions_count,
                'approval_count': approval_count,
                'last_login': last_login,
                'is_active': is_active
            })

        if request.query_params.get('export') == 'csv':
            headers = ['Username', 'Name', 'Role', 'Department', 'Actions', 'Approvals', 'Last Login', 'Active']
            rows = [[d['username'], d['full_name'], d['role'], d['department'], d['actions_count'], d['approval_count'], d['last_login'], d['is_active']] for d in data]
            return export_csv(rows, 'user_activity', headers)

        return Response(data)

@api_view(['POST'])
# @permission_classes([IsAuthenticated])
def report_dashboard(request):
    """Dashboard summary for the current user's role."""
    designation_id = request.data.get('designation_id')
    department = request.data.get('department')
    user_id = request.data.get('user_id')
    data = {}
    total = 0
    approved = 0
    rejected = 0
    pending = 0
    by_status = []
    recent = []

    # --------------------------------------------------
    # Build base filter SQL using get_role_filter logic
    # --------------------------------------------------
    base_filter_sql = ""
    params = []

    with connection.cursor() as cursor:
        cursor.execute("SELECT designation_name FROM designation_mst WHERE designation_id = %s", [designation_id])
        designation = cursor.fetchone()[0]

    if designation == 'Initiator':
        base_filter_sql = "WHERE initiator = %s"
        params = [user_id]
    elif designation == 'MANAGER':
        base_filter_sql = """
        WHERE (department_id = %s AND status = 'PENDING_OWN_MANAGER')
           OR status = 'PENDING_CROSS_MANAGER'
           OR status IN ('APPROVED', 'REJECTED')
           OR initiator_id = %s
        """
        params = [department, user_id]
    elif designation == 'HOD':
        base_filter_sql = """
        WHERE (department_id = %s AND status = 'PENDING_OWN_HOD')
           OR status = 'PENDING_CROSS_HOD'
           OR status IN ('APPROVED', 'REJECTED')
           OR initiator_id = %s
        """
        params = [department, user_id]
    elif designation == 'AGM':
        base_filter_sql = """
        WHERE status IN ('PENDING_AGM', 'PENDING_GM', 'APPROVED', 'REJECTED')
           OR initiator_id = %s
        """
        params = [user_id]
    elif designation == 'GM':
        base_filter_sql = """
        WHERE status IN ('PENDING_GM', 'APPROVED', 'REJECTED')
           OR initiator_id = %s
        """
        params = [user_id]
    elif designation == 'ADMIN':
        base_filter_sql = ""  # No filter, admin sees all

    with connection.cursor() as cursor:
        # --------------------------------------------------
        # Total count
        # --------------------------------------------------
        cursor.execute(f"SELECT COUNT(*) FROM kaizen_request {base_filter_sql}", params)
        total = cursor.fetchone()[0]

        # --------------------------------------------------
        # Approved count
        # --------------------------------------------------
        cursor.execute(f"SELECT COUNT(*) FROM kaizen_request {base_filter_sql} AND status = 'APPROVED'", params)
        approved = cursor.fetchone()[0]

        # --------------------------------------------------
        # Rejected count
        # --------------------------------------------------
        cursor.execute(f"SELECT COUNT(*) FROM kaizen_request {base_filter_sql} AND status = 'REJECTED'", params)
        rejected = cursor.fetchone()[0]

        # --------------------------------------------------
        # Pending count
        # --------------------------------------------------
        pending = total - approved - rejected

        # --------------------------------------------------
        # Count by status
        # --------------------------------------------------
        cursor.execute(f"""
            SELECT status, COUNT(*) 
            FROM kaizen_request
            {base_filter_sql}
            GROUP BY status
        """, params)
        by_status = [{'status': row[0], 'count': row[1]} for row in cursor.fetchall()]

        # --------------------------------------------------
        # Recent 5 requests
        # --------------------------------------------------
        cursor.execute(f"""
            SELECT request_id, title, status, created_at
            FROM kaizen_request
            {base_filter_sql}
            ORDER BY created_at DESC
            LIMIT 5
        """, params)
        recent = [
            {'request_id': row[0], 'title': row[1], 'status': row[2], 'created_at': row[3].isoformat()}
            for row in cursor.fetchall()
        ]

    # --------------------------------------------------
    # Available reports by role
    # --------------------------------------------------
    available_reports = []

    if designation == 'Initiator':
        available_reports = ['my-requests']
    elif designation == 'MANAGER':
        available_reports = ['my-requests', 'department-summary', 'evaluation-details', 'cross-dept-status']
    elif designation == 'HOD':
        available_reports = ['my-requests', 'department-summary', 'evaluation-details', 'risk-heatmap',
                             'cross-dept-status', 'rejection-analysis', 'high-risk', 'sla-delay']
    elif designation in ['AGM', 'GM']:
        available_reports = ['my-requests', 'department-summary', 'evaluation-details', 'risk-heatmap',
                             'cross-dept-status', 'rejection-analysis', 'pipeline', 'cost-impact', 'budget',
                             'manpower-process', 'high-risk', 'compliance', 'audit-trail', 'sla-delay', 'tat']
    elif designation == 'ADMIN':
        available_reports = ['my-requests', 'department-summary', 'evaluation-details', 'risk-heatmap',
                             'cross-dept-status', 'rejection-analysis', 'pipeline', 'cost-impact', 'budget',
                             'manpower-process', 'high-risk', 'compliance', 'audit-trail',
                             'sla-delay', 'tat', 'notifications', 'user-activity']

    return Response({
        'summary': {
            'total': total,
            'approved': approved,
            'rejected': rejected,
            'pending': pending
        },
        'by_status': by_status,
        'recent': recent,
        'available_reports': available_reports
    })
