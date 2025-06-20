from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection


class UserURLAccessView(APIView):
    def post(self, request):
        data = request.data
        user_id = data.get("user_id")
        access_list = data.get("access", [])

        if not user_id:
            return JsonResponse({"error": "user_id is required"}, status=400)

        input_access_map = {item["url_id"]: item for item in access_list}

        with connection.cursor() as cursor:
            for url_id, access in input_access_map.items():
                read = access.get("read", False)
                edit = access.get("edit", False)

                cursor.execute(
                    """
                    SELECT id FROM user_url_access WHERE user_id = %s AND url_id = %s
                """,
                    [user_id, url_id],
                )
                exists = cursor.fetchone()

                if exists:
                    cursor.execute(
                        """
                        UPDATE user_url_access
                        SET read = %s, edit = %s
                        WHERE user_id = %s AND url_id = %s
                    """,
                        [read, edit, user_id, url_id],
                    )
                else:
                    cursor.execute(
                        """
                        INSERT INTO user_url_access (user_id, url_id, read, edit)
                        VALUES (%s, %s, %s, %s)
                    """,
                        [user_id, url_id, read, edit],
                    )

            cursor.execute(
                """
                SELECT bum.id, bum.base_url, bum.url_name,
                    COALESCE(uua.read, false) AS read,
                    COALESCE(uua.edit, false) AS edit
                FROM base_url_master bum
                LEFT JOIN user_url_access uua 
                    ON uua.url_id = bum.id AND uua.user_id = %s
            """,
                [user_id],
            )
            all_access = cursor.fetchall()

        access_response = []
        for row in all_access:
            url_id, base_url, url_name, read, edit = row
            access_response.append(
                {
                    "url_id": url_id,
                    "base_url": base_url,
                    "url_name": url_name,
                    "read": read,
                    "edit": edit,
                }
            )

        return JsonResponse({"user_id": user_id, "access": access_response}, status=200)
