from rest_framework.views import APIView
from django.http import JsonResponse
from django.db import connection


class LinebyMachine(APIView):
    def post(self,request):
        try:
            line=request.data.get("line",[])


            if not line:
                return JsonResponse([],safe=False)
            query="SELECT id, model_id, machine_name,department, department_name FROM model_master mm INNER JOIN department_mst dm  ON dm.department_id=mm.department" 
            params=[]

            if line:
                query+=f" WHERE mm.model_line IN  ({','.join(['%s']*len(line))})"
                params.extend(line)
            
            with connection.cursor() as cursor:
                cursor.execute(query,params)
                columns=[col[0] for col in cursor.description]
                rows=cursor.fetchall()
            
            result=[dict(zip(columns,row)) for row in rows]
            return JsonResponse(result,safe=False)
        except Exception as e:
            return JsonResponse({"error":str(e)},status=500)

