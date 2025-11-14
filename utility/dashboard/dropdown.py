from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection


class UserByPlant(APIView):
    def get(self, request):
        try:
            user_id = request.META.get("HTTP_X_USER_ID")

            if not user_id:
                return JsonResponse({
                    "status": False,
                    "message": "user_id is required"
                }, status=400)

            with connection.cursor() as cursor:
                # Get usertype first
                cursor.execute(
                    """
                    SELECT usertype 
                    FROM users_mst 
                    WHERE id = %s
                    """,
                    [user_id],
                )
                usertype_row = cursor.fetchone()

                if not usertype_row:
                    return JsonResponse({
                        "status": False,
                        "message": "User not found"
                    }, status=404)

                usertype = usertype_row[0]

                if usertype == 1:
                    # Admin (usertype=1) → show all plants
                    cursor.execute(
                        """
                        SELECT plant_id, plant_name
                        FROM plant_mst
                        ORDER BY plant_name ASC
                        """
                    )
                else:
                    # Normal user → only their plants
                    cursor.execute(
                        """
                        SELECT p.plant_id, p.plant_name
                        FROM users_plants up
                        JOIN plant_mst p ON up.plant_id = p.plant_id
                        WHERE up.user_id = %s
                        ORDER BY p.plant_name ASC;
                        """,
                        [user_id],
                    )

                rows = cursor.fetchall()

            # Build response list
            plants = [{"plant_id": r[0], "plant_name": r[1]} for r in rows]

            response_data = {
                "status": True,
                "message": "Success",
                "data": {
                    "user_id": user_id,
                    "usertype": usertype,
                    "plants": plants
                }
            }
            return JsonResponse(response_data, status=200, safe=False)

        except Exception as e:
            return JsonResponse({
                "status": False,
                "message": str(e)
            }, status=500)
