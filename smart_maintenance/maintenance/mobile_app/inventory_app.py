from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.inventory_utils import *
from rest_framework import status
from django.db import connection, DatabaseError
from django.utils import timezone
from smart_maintenance.response import *
from django.core.mail import send_mail
from django.conf import settings


class InvView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    id, 
                    part_id, 
                    part_name, 
                    quantity,
                    maximum_qty,
                    minimum_qty
                FROM inventory_mst
            """
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class InventoryStatusAPI(APIView):
    def post(self, request):
        try:
            filter_type = request.data.get("filter", "all")

            with connection.cursor() as cursor:
                if filter_type == "critical":
                    cursor.execute(
                        """
                        SELECT id, part_id, part_name, quantity AS quantity
                        FROM inventory_mst
                        WHERE is_active = TRUE AND quantity <= minimum_qty
                    """
                    )
                elif filter_type == "low":
                    cursor.execute(
                        """
                        SELECT id, part_id, part_name, quantity AS quantity
                        FROM inventory_mst
                        WHERE is_active = TRUE AND quantity = 0
                    """
                    )
                else:
                    cursor.execute(
                        """
                        SELECT id, part_id, part_name, quantity AS quantity
                        FROM inventory_mst
                        WHERE is_active = TRUE
                    """
                    )

                columns = [col[0] for col in cursor.description]
                results = [dict(zip(columns, row)) for row in cursor.fetchall()]

                return ApiResponse.success("True", "type_2", results)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))



class InventoryReorderRequestAPI(APIView):
    
    def post(self, request):
        item_id = request.data.get("item_id")
    

        user_id = request.META.get("HTTP_X_USER_ID")
        username = request.META.get("HTTP_X_USERNAME", "unknown")

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT part_name, quantity FROM inventory_mst WHERE id = %s", [item_id]
            )
            data = cursor.fetchone()
        if not data:
            return JsonResponse({"error": "No inventory found"}, status=400)
        
        part_name,quantity = data
    

        

        subject = f"Inventory Reorder Request: Item {item_id}"
        plain_message = (
            f"User: {username}  has requested a reorder.\n{part_name}\n"
            f"Item: {item_id}"
        )
        html_message = f"""
            <html><body>
            <h2>Inventory Reorder Request</h2>
            <p><b>User:</b> {username} </p>
            <p><b>Item name:</b> {part_name}</p>
            <p><b>Item id:</b> {item_id}</p>
            <p><a href='https://yourdomain.com/inventory/{item_id}'>Open Item in Inventory</a></p>
            </body></html>
        """

        manager_email = getattr(settings, "MANAGER_EMAIL", "5792aravind@gmail.com")
        email_status = "not_sent"
        try:
            send_mail(
                subject,
                plain_message,
                settings.DEFAULT_FROM_EMAIL,
                [manager_email],
                html_message=html_message,
            )
            email_status = "sent"
        except Exception as e:
            # keep light-weight logging consistent with rest of file
            print("Reorder email sending failed:", str(e))
            email_status = f"failed: {str(e)}"

        # optional: record user activity if helper exists in utils
        try:
            log_msg = f"{username} requested reorder for item {item_id} qty {quantity}"
            user_log_activity(user_id, log_msg)
        except Exception:
            pass

        return JsonResponse({
         
            "message": "Reorder request submitted",
            "email_status": email_status,
           
        }, status=200)

