from django.db import connection
from django.utils.timezone import now
from django.http import JsonResponse

def user_log_activity(user_id,activity):
    with connection.cursor() as cursor:
        cursor.execute("""INSERT INTO user_activity_log(user_id,activity,updated_at)VALUES(%s,%s,%s) """,[user_id,activity,now()])