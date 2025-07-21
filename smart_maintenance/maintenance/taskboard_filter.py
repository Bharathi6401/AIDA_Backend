from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.taskboard_filter_util import get_taskboard_filter_data


class TaskBoardFilterView(APIView):
    def post(self, request):
        try:
            data = request.data

            def extract_ids_and_names(key):
                items = data.get(key, [])
                ids = [item.get("id") for item in items if "id" in item]
                names = [item.get("name") for item in items if "name" in item]
                return ids, names

            status_ids, _ = extract_ids_and_names("Status")
            reason_ids, reason_names = extract_ids_and_names("Reason")
            plant_ids, plant_names = extract_ids_and_names("Plant")
            line_ids, line_names = extract_ids_and_names("Line")
            user_ids, _ = extract_ids_and_names("User")
            machine_ids, machine_names = extract_ids_and_names("Machine") 

            result = get_taskboard_filter_data(
                status_ids,
                reason_ids,
                reason_names,
                plant_ids,
                plant_names,
                line_ids,
                line_names,
                user_ids,
                machine_ids,
                machine_names
            )
            return JsonResponse(result, safe=False)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)