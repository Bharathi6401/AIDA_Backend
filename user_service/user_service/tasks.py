from celery import shared_task
from django.db import connection, DatabaseError
import logging

logger = logging.getLogger(__name__)


@shared_task
def delete_expired_refresh_tokens():
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                DELETE FROM refresh_tokens
                WHERE created_at < NOW() - INTERVAL '2 hour'
                """
            )
        logger.info("Expired refresh tokens deleted successfully.")
    except DatabaseError as e:
        logger.error(f"Error deleting expired refresh tokens: {e}")
        raise

@shared_task
def move_extract_maintenance_procedures():
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                WITH user_info AS (
                    SELECT ud.user_id
                    FROM public.department_mst AS dm
                    INNER JOIN public.user_department AS ud ON dm.department_id = ud.dept_id
                    INNER JOIN public.users_mst AS um ON ud.user_id = um.id
                    WHERE dm.department_id = 1
                    AND um.usertype = 4
                    ORDER BY um.id ASC
                    LIMIT 1
                ),
                ins AS (
                    INSERT INTO task_board (
                        asset_master_id,
                        assigned_to,
                        assigned_at,
                        description,
                        is_active,
                        is_scheduled,
                        maintanence_type,
                        date,
                        status,
                        created_at,
                        created_by,
                        priority
                    )
                    SELECT
                        mp.machine_id,
                        u.user_id,
                        NOW(),
                        mp.description,
                        TRUE,
                        TRUE,
                        1,
                        CURRENT_DATE,
                        0,
                        NOW(),
                        1,
                        'High'
                    FROM maintenance_procedures mp
                    CROSS JOIN user_info u
                    WHERE mp.is_active IS NOT FALSE
                    AND mp.last_schedule IS NOT NULL
                    AND mp.next_schedule <= CURRENT_DATE
                    AND NOT EXISTS (
                        SELECT 1
                        FROM task_board tb
                        WHERE tb.description = mp.description
                            AND tb.created_at >= NOW() - INTERVAL '1 day'
                    )
                    RETURNING 1
                )
                SELECT COUNT(*) AS rows_inserted FROM ins;
                """
            )
        logger.info("Extracted maintenance procedures moved successfully.")
    except DatabaseError as e:
        logger.error(f"Error moving procedures: {e}")
        raise