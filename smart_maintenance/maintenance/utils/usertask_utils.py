from django.db import connection




# def get_user_tasks_by_assignee(user_id,date_filter_sql):


#     with connection.cursor() as cursor:
#         print(user_id,'user_id-------')
#         print(date_filter_sql,'date_filter_sql-------')
#         # Fetch the usertype
#         cursor.execute("SELECT usertype FROM users_mst WHERE id = %s", [user_id])
#         print(cursor,'cursor-----')
#         row = cursor.fetchone()
#         if not row:
#             return []
#         usertype = row[0]

#         print(usertype,'usertype------')
#         print(row,'row-------')

#         order_by_col = "tb.task_id"  # replace with the real PK if different

#         date_filter_clause = date_filter_sql if date_filter_sql else ""

#         if usertype in(1, 4):  # Admin or Manager → fetch all tasks
#             cursor.execute(
#                 f"""
#                     SELECT 
#                         tb.task_id,
#                         tb.asset_master_id,
#                         tb.assigned_to,
#                         tb.assigned_at,
#                         tb.description,
#                         tb.is_active,
#                         tb.is_scheduled,
#                         tb.maintanence_type,
#                         tb.date,
#                         tb.status,
#                         mm.machine_name,
#                         um.username,
#                         mt.service_name,
#                         ut.user_type,
#                         COALESCE(json_agg(tn.note) FILTER (WHERE tn.id IS NOT NULL), '[]') AS notes
#                     FROM task_board tb
#                     INNER JOIN model_master mm ON tb.asset_master_id = mm.id
#                     INNER JOIN users_mst um ON tb.assigned_to = um.id
#                     INNER JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
#                     INNER JOIN user_type ut ON um.usertype = ut.id
#                     LEFT JOIN task_notes tn ON tb.task_id = tn.task_id
#                     {date_filter_clause}
#                     GROUP BY 
#                         tb.task_id, tb.asset_master_id, tb.assigned_to, tb.assigned_at,
#                         tb.description, tb.is_active, tb.is_scheduled, tb.maintanence_type,tb.date,tb.status,
#                         mm.machine_name, um.username, mt.service_name, ut.user_type
#                     ORDER BY tb.task_id DESC;
#                     """
#             )
#             print(cursor,'cursor')
#         else:  # Only fetch tasks assigned to that user
#             cursor.execute(
#                 f"""
#                 SELECT 
#                     tb.task_id,
#                     tb.asset_master_id,
#                     tb.assigned_to,
#                     tb.assigned_at,
#                     tb.description,
#                     tb.is_active,
#                     tb.is_scheduled,
#                     tb.maintanence_type,
#                     tb.date,
#                     tb.status,
#                     mm.machine_name,
#                     um.username,
#                     mt.service_name,
#                     ut.user_type,
#                     COALESCE(json_agg(tn.note) FILTER (WHERE tn.id IS NOT NULL), '[]') AS notes
#                 FROM task_board tb
#                 INNER JOIN model_master mm ON tb.asset_master_id = mm.id
#                 INNER JOIN users_mst um ON tb.assigned_to = um.id
#                 INNER JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
#                 INNER JOIN user_type ut ON um.usertype = ut.id
#                 LEFT JOIN task_notes tn ON tb.task_id = tn.task_id
#                 WHERE tb.assigned_to = %s
#                 {date_filter_clause}
#                 GROUP BY 
#                     tb.task_id, tb.asset_master_id, tb.assigned_to, tb.assigned_at,
#                     tb.description, tb.is_active, tb.is_scheduled, tb.maintanence_type,tb.date, tb.status,
#                     mm.machine_name, um.username, mt.service_name, ut.user_type
#                 ORDER BY tb.task_id DESC;

#                 """,
#                 [user_id],
#             )
#             print(cursor,'cursor')

#         columns = [col[0] for col in cursor.description]
#         print(columns,'columns-------')
#         return [dict(zip(columns, row)) for row in cursor.fetchall()]




def get_user_tasks_by_assignee(user_id,usertye, date_filter_sql, date_params):
    print(user_id, 'kkkk', date_filter_sql, 'aaaaaaa')
    with connection.cursor() as cursor:
        # Get user type
        cursor.execute("SELECT usertype FROM users_mst WHERE id = %s", [user_id])
        row = cursor.fetchone()
        if not row:
            return []

        usertype = row[0]
        print(f"User {user_id} type: {usertype}, Date filter: {date_filter_sql}")

        where_conditions = []
        params = []

        # If not admin → restrict to assigned_to
        if usertype not in (1, 4):
            where_conditions.append("tb.assigned_to = %s")
            params.append(user_id)

        # Add date filter (if any)
        if date_filter_sql:
            where_conditions.append(date_filter_sql)
            params.extend(date_params)

        where_clause = "WHERE " + " AND ".join(where_conditions) if where_conditions else ""

        query = f"""
            SELECT 
                tb.task_id,
                tb.asset_master_id,
                tb.assigned_to,
                tb.assigned_at,
                tb.description,
                tb.is_active,
                tb.is_scheduled,
                tb.maintanence_type,
                tb.date,
                tb.status,
                tb.updated_at,
                mm.machine_name,
                um.username,
                mt.service_name,
                ut.user_type,
                COALESCE(json_agg(tn.note) FILTER (WHERE tn.id IS NOT NULL), '[]') AS notes
            FROM task_board tb
            INNER JOIN model_master mm ON tb.asset_master_id = mm.id
            INNER JOIN users_mst um ON tb.assigned_to = um.id
            INNER JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
            INNER JOIN user_type ut ON um.usertype = ut.id
            LEFT JOIN task_notes tn ON tb.task_id = tn.task_id
            {where_clause}
            GROUP BY 
                tb.task_id, tb.asset_master_id, tb.assigned_to, tb.assigned_at,
                tb.description, tb.is_active, tb.is_scheduled, tb.maintanence_type,
                tb.date, tb.status,
                mm.machine_name, um.username, mt.service_name, ut.user_type
            ORDER BY tb.task_id DESC;
        """

        print("Executing Query:\n", query)
        print("Params:", params)

        cursor.execute(query, params)
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


# def get_breakdown_tasks_by_user(user_id):
#     with connection.cursor() as cursor:
#         cursor.execute(
#             """
#             SELECT 
#                 tb.task_id,
#                 mm.id AS asset_master_id,
#                 u.username AS assigned_to,
#                 u.id AS assigned_to_id,
#                 assigned_at,
#                 description,
#                 tb.is_active,
#                 is_scheduled,
#                 mt.service_id AS maintanence_type_id,
#                 mt.service_name AS maintanence_type,
#                 mm.machine_name,
#                 date,
#                 tb.status
#             FROM task_board tb
#             INNER JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
#             INNER JOIN users_mst u ON tb.assigned_to = u.id
#             INNER JOIN model_master mm ON tb.asset_master_id = mm.id
#             WHERE tb.assigned_to = %s
#               AND tb.is_active = true
#               AND mt.service_name = 'Breakdown'
#             ORDER BY tb.assigned_at DESC
#             """,
#             [user_id],
#         )
#         columns = [col[0] for col in cursor.description]
#         return [dict(zip(columns, row)) for row in cursor.fetchall()]


# def get_user_task_summary_counts(user_id):
#     with connection.cursor() as cursor:
#         cursor.execute(
#             """
#             SELECT
#                 SUM(CASE WHEN tb.status = 3 THEN 1 ELSE 0 END) AS completed,
#                 SUM(CASE WHEN tb.status IN (0, 1) THEN 1 ELSE 0 END) AS pending
#             FROM task_board tb
#             WHERE tb.is_active = true
#             """,
#             [int(user_id)]   # 👈 cast to int
#         )
#         row = cursor.fetchone()
#         return {
#             "completed": row[0] or 0,
#             "pending": row[1] or 0
#         }
def get_breakdown_tasks_by_user(user_id, usertype):
    with connection.cursor() as cursor:
        # If usertype 1 or 4 → show all breakdown tasks
        if usertype in [1, 4]:
            cursor.execute(
                """
                SELECT 
                    tb.task_id,
                    mm.id AS asset_master_id,
                    u.username AS assigned_to,
                    u.id AS assigned_to_id,
                    assigned_at,
                    description,
                    tb.is_active,
                    is_scheduled,
                    mt.service_id AS maintanence_type_id,
                    mt.service_name AS maintanence_type,
                    mm.machine_name,
                    date,
                    tb.status
                FROM task_board tb
                INNER JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
                INNER JOIN users_mst u ON tb.assigned_to = u.id
                INNER JOIN model_master mm ON tb.asset_master_id = mm.id
                WHERE tb.is_active = true
                  AND mt.service_name = 'Breakdown'
                ORDER BY tb.assigned_at DESC
                """
            )
        else:  # Otherwise → show only logged in user’s breakdown
            cursor.execute(
                """
                SELECT 
                    tb.task_id,
                    mm.id AS asset_master_id,
                    u.username AS assigned_to,
                    u.id AS assigned_to_id,
                    assigned_at,
                    description,
                    tb.is_active,
                    is_scheduled,
                    mt.service_id AS maintanence_type_id,
                    mt.service_name AS maintanence_type,
                    mm.machine_name,
                    date,
                    tb.status
                FROM task_board tb
                INNER JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
                INNER JOIN users_mst u ON tb.assigned_to = u.id
                INNER JOIN model_master mm ON tb.asset_master_id = mm.id
                WHERE tb.assigned_to = %s
                  AND tb.is_active = true
                  AND mt.service_name = 'Breakdown'
                ORDER BY tb.assigned_at DESC
                """,
                [user_id],
            )

        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


def get_user_task_summary_counts(user_id, usertype):
    with connection.cursor() as cursor:

        if usertype in [1, 4]:
            cursor.execute(
                """
                SELECT
                    SUM(CASE WHEN tb.status = 3 THEN 1 ELSE 0 END) AS completed,
                    SUM(CASE WHEN tb.status IN (0, 1) THEN 1 ELSE 0 END) AS pending
                FROM task_board tb
                WHERE tb.is_active = true
                """
            )
        else: 
            cursor.execute(
                """
                SELECT
                    SUM(CASE WHEN tb.status = 3 THEN 1 ELSE 0 END) AS completed,
                    SUM(CASE WHEN tb.status IN (0, 1) THEN 1 ELSE 0 END) AS pending
                FROM task_board tb
                WHERE tb.is_active = true
                  AND tb.assigned_to = %s
                """,
                [int(user_id)]
            )

        row = cursor.fetchone()
        return {
            "completed": row[0] or 0,
            "pending": row[1] or 0
        }
