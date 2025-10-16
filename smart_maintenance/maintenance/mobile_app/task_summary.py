from rest_framework.views import APIView
from django.http import JsonResponse
from rest_framework import status
from django.db import connection
import datetime
from smart_maintenance.response import *

# class TaskSummary(APIView):
#     def post(self,request):
#         try:
#             data= request.data

#             task_id = data.get("task_id")
#             issue = data.get("issue")
#             action_taken = data.get("action_taken")
#             pending_action = data.get("pending_action")
#             inventory_used = data.get("inventory_used")
#             if not task_id or not issue:
#                 return JsonResponse({"error": "task_id and issue are required"}, status=status.HTTP_400_BAD_REQUEST)


#             with connection.cursor()as cursor:
#                 for inv_id in inventory_used:
#                     cursor.execute("""
#                        INSERT INTO task_summary_mst
#                         (task_id, issue, action_taken, pending_action, updated_at, inventory_used)
#                         VALUES (%s, %s, %s, %s, %s, %s)
#                     """, [
#                         task_id, issue, action_taken, pending_action, datetime.datetime.now(), inv_id
#                     ])
#             return JsonResponse({"message": "Task summary created successfully"}, status=status.HTTP_201_CREATED)

#         except Exception as e:
#             return JsonResponse({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


#     def get(self,request):
#         try:
#             with connection.cursor() as cursor:
#                 cursor.execute(""" SELECT ts.task_id, ts.issue, ts.action_taken, ts.pending_action, json_agg(
#                         json_build_object(
#                             'id', i.id,
#                             'name', i.inventory_name)) AS inventories
#                         FROM task_summary_mst ts
#                         INNER JOIN task_board tb ON ts.task_id=tb.task_id
#                         GROUP BY ts.task_id, tb.asset_master_id, ts.issue, ts.action_taken, ts.pending_action
#                         ORDER BY ts.task_id; """)

#             columns=[col[0] for col in cursor.description]
#             results = [dict(zip(columns, row))for row in cursor.fetchall()]

#             return JsonResponse(results, status=status.HTTP_200_OK)
#         except Exception as e:
#             return JsonResponse({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class TaskSummary(APIView):
    def post(self, request):
        try:
            data = request.data
            task_id = data.get("task_id")
            issue = data.get("issue")
            action_taken = data.get("action_taken")
            pending_action = data.get("pending_action")
            inventory_used = data.get("usedInventory", [])

            if isinstance(inventory_used, int):
                inventory_used = [inventory_used]
            elif not isinstance(inventory_used, list):
                inventory_used = []

            if not task_id or not issue:
                return ApiResponse.validation_error(
                    "False", "task_id and issue are required"
                )

            with connection.cursor() as cursor:

                cursor.execute(
                    """
                    INSERT INTO task_summary_mst
                    (task_id, issue, action_taken, pending_action, updated_at)
                    VALUES (%s, %s, %s, %s, %s)
                """,
                    [
                        task_id,
                        issue,
                        action_taken,
                        pending_action,
                        datetime.datetime.now(),
                    ],
                )

                for inv_id in inventory_used:
                    cursor.execute(
                        """
                        INSERT INTO inventory_for_task (task_id, inventory_id)
                        VALUES (%s, %s)
                    """,
                        [task_id, inv_id],
                    )

            response_data = {"message": "Task summary created successfully"}
            return ApiResponse.created("True", "type_2", response_data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))

    # def get(self, request):
    #     try:
    #       with connection.cursor() as cursor:
    #         cursor.execute("""
    #            SELECT
    #             ts.task_id,
    #             ts.issue,
    #             ts.action_taken,
    #             ts.pending_action,
    #             u.id AS user_id,
    #             u.username,
    #             mm.id AS machine_id,
    #             mm.model_id AS machine_number,
    #             mm.machine_name,
    #             COALESCE(JSON_AGG(
    #                 JSON_BUILD_OBJECT(
    #                     'inventory_id', it.inventory_id,
    #                     'part_name', im.part_name
    #                 )
    #             ) FILTER (WHERE it.inventory_id IS NOT NULL), '[]') AS inventory
    #             FROM task_summary_mst ts
    #             LEFT JOIN inventory_for_task it ON ts.task_id = it.task_id
    #             LEFT JOIN inventory_mst im ON it.inventory_id = im.id
    #             LEFT JOIN task_board tb ON ts.task_id = tb.task_id
    #             LEFT JOIN users_mst u ON tb.assigned_to = u.id
    #             LEFT JOIN model_master mm ON tb.asset_master_id = mm.id
    #             GROUP BY
    #                 ts.task_id, ts.issue, ts.action_taken, ts.pending_action,
    #                 u.id, u.username, mm.id, mm.model_id, mm.machine_name
    #             ORDER BY ts.task_id;
    #         """)

    #         columns = [col[0] for col in cursor.description]
    #         results = [dict(zip(columns, row)) for row in cursor.fetchall()]

    #         return JsonResponse(results, safe=False, status=status.HTTP_200_OK)

    #     except Exception as e:
    #       return JsonResponse({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def post(self, request):
        try:
            range_type = request.data.get("range", "all")
            date_filter_sql = ""

            if range_type == "today":
                date_filter_sql = "AND DATE(ts.updated_at) = CURRENT_DATE"
            elif range_type == "last7":
                date_filter_sql = "AND ts.updated_at >= NOW() - INTERVAL '7 days'"
            elif range_type == "last30":
                date_filter_sql = "AND ts.updated_at >= NOW() - INTERVAL '30 days'"

            with connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    SELECT 
                        ts.task_id,
                        ts.issue,
                        ts.action_taken,
                        ts.pending_action,
                        ts.updated_at,
                        u.id AS user_id,
                        u.username,
                        mm.id AS machine_id,
                        mm.model_id AS machine_number,
                        mm.machine_name,
                        COALESCE(JSON_AGG(
                            JSON_BUILD_OBJECT(
                                'inventory_id', it.inventory_id,
                                'part_name', im.part_name
                            )
                        ) FILTER (WHERE it.inventory_id IS NOT NULL), '[]') AS inventory
                    FROM task_summary_mst ts
                    LEFT JOIN inventory_for_task it ON ts.task_id = it.task_id
                    LEFT JOIN inventory_mst im ON it.inventory_id = im.id
                    LEFT JOIN task_board tb ON ts.task_id = tb.task_id
                    LEFT JOIN users_mst u ON tb.assigned_to = u.id
                    LEFT JOIN model_master mm ON tb.asset_master_id = mm.id
                    WHERE 1=1
                    {date_filter_sql}
                    GROUP BY 
                        ts.task_id, ts.issue, ts.action_taken, ts.pending_action, ts.updated_at,
                        u.id, u.username, mm.id, mm.model_id, mm.machine_name
                    ORDER BY ts.updated_at DESC;
                """
                )
                columns = [col[0] for col in cursor.description]
                results = [dict(zip(columns, row)) for row in cursor.fetchall()]

                return ApiResponse.success('True', 'type_2',results)
               
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))