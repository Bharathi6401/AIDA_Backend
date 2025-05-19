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
                WHERE created_at < NOW() - INTERVAL '1 hour'
                """
            )
        logger.info("Expired refresh tokens deleted successfully.")
    except DatabaseError as e:
        logger.error(f"Error deleting expired refresh tokens: {e}")
        raise
