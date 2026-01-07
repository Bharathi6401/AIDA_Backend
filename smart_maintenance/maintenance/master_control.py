from django.db import connection, DatabaseError, IntegrityError
from rest_framework.views import APIView
from django.http import JsonResponse
from django.utils import timezone
from maintenance.utils.master_control_util import *
from datetime import datetime
from smart_maintenance.response import *
from datetime import datetime, time


class DepartmentView(APIView):
    def post(self, request):
        data = request.data

        department_id = data.get("department_id")
        department_name = data.get("department_name")
        is_active = data.get("is_active")
        if isinstance(is_active, str):
            if is_active.strip() == "":
                is_active = True
            else:
                is_active = is_active.lower() in ["true", "1", "t", "yes"]
        elif is_active in [None]:
            is_active = True
        created_by = data.get("created_by")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        created_by = user_id

        if not department_name or created_by is None:
            return ApiResponse.response_data(
                "Missing required fields", status.HTTP_400_BAD_REQUEST
            )
            # return JsonResponse({"status": "error", "message": "Missing required fields"}, status=400)

        updated_at = timezone.now()

        try:
            with connection.cursor() as cursor:
                if department_id:
                    cursor.execute(
                        """
                        SELECT department_id FROM department_mst
                        WHERE LOWER(department_name)=LOWER(%s)
                        AND department_id != %s
                    """,
                        [department_name, department_id],
                    )
                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f"Department '{department_name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                        # return JsonResponse(
                        #     {"status": "error", "message": f"Department '{department_name}' already exists"},
                        #     status=409
                        # )
                    cursor.execute(
                        "SELECT department_name FROM department_mst WHERE department_id=%s",
                        [department_id],
                    )
                    result = cursor.fetchone()
                    if result:
                        old_dept_name = result[0]
                        cursor.execute(
                            """
                            UPDATE department_mst
                            SET department_name=%s,
                                is_active=%s,
                                updated_at=%s
                            WHERE department_id=%s
                        """,
                            [department_name, is_active, updated_at, department_id],
                        )
                        log_msg = f"{username} updated department from '{old_dept_name}' to '{department_name}'"
                        user_activity_log(user_id, log_msg)
                        response_data = {
                            "status": "success",
                            "message": "Department updated successfully",
                        }
                        return ApiResponse.success("True", "type_2", response_data)
                        # return JsonResponse({"status": "success", "message": "Department updated"}, status=200)
                    else:
                        message = "Department ID not found"
                        return ApiResponse.response_data(
                            message, status.HTTP_404_NOT_FOUND
                        )
                        # return JsonResponse(
                        #     {"status": "error", "message": "Department ID not found"},
                        #     status=404,
                        # )
                else:
                    created_at = timezone.now()

                    cursor.execute(
                        """ 
                          SELECT department_id FROM department_mst
                          WHERE LOWER(department_name)=LOWER(%s)""",
                        [department_name],
                    )
                    duplicate = cursor.fetchone()

                    if duplicate:
                        message = f"Department '{department_name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )
                        # return JsonResponse(
                        #     {
                        #         "status": "error",
                        #         "message": f"Department '{department_name}' already exists",
                        #     },
                        #     status=409,
                        # )

                    cursor.execute(
                        """
                        INSERT INTO department_mst (department_name, is_active, created_at, created_by, updated_at)
                        VALUES (%s, %s, %s, %s, %s)
                        RETURNING department_id
                    """,
                        [
                            department_name,
                            is_active,
                            created_at,
                            created_by,
                            updated_at,
                        ],
                    )
                    new_id = cursor.fetchone()[0]
                    log_msg = f"{username} created new department '{department_name}'"
                    user_activity_log(user_id, log_msg)
                    response_data = {
                        "status": "success",
                        "message": "Department created successfully",
                    }
                    return ApiResponse.created("True", "type_2", response_data)
                    # return JsonResponse(
                    #     {
                    #         "status": "success",
                    #         "message": "Department created successfully",
                    #     },
                    #     status=201,
                    # )

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))
            # return JsonResponse(
            #     {"status": "error", "message": "Database error", "data": str(e)},
            #     status=500,
            # )

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class DesignationView(APIView):
    def post(self, request):
        data = request.data

        designation_id = data.get("designation_id")
        designation_name = data.get("designation_name")
        user_type_id = data.get("user_type_id")
        is_active = data.get("is_active")
        created_by = data.get("created_by")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        if not designation_name or created_by is None:

            return ApiResponse.response_data(
                "Missing required fields", status.HTTP_400_BAD_REQUEST
            )
            # return JsonResponse(
            #     {
            #         "status": "error",
            #         "message": "Missing required fields",
            #     },
            #     status=400,
            # )

        updated_at = timezone.now()

        try:
            with connection.cursor() as cursor:
                if designation_id:
                    cursor.execute(
                        """
                        SELECT designation_id FROM designation_mst
                        WHERE LOWER(designation_name)=LOWER(%s)
                        AND designation_id != %s
                    """,
                        [designation_name, designation_id],
                    )
                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f"Designation '{designation_name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )
                        # return JsonResponse(
                        #     {
                        #         "status": "error",
                        #         "message": f"Designation '{designation_name}' already exists",
                        #     },
                        #     status=409,
                        # )
                    cursor.execute(
                        "SELECT designation_name FROM designation_mst WHERE designation_id=%s",
                        [designation_id],
                    )
                    result = cursor.fetchone()
                    if result:
                        old_designation = result[0]
                        cursor.execute(
                            """
                             UPDATE designation_mst
                            SET designation_name = %s,
                                is_active = %s,
                                user_type_id = %s,
                                updated_at = %s
                            WHERE designation_id = %s
                        """,
                            [
                                designation_name,
                                is_active,
                                user_type_id,
                                updated_at,
                                designation_id,
                            ],
                        )
                        log_msg = f"{username} updated designation from '{old_designation}' to '{designation_name}'"
                        user_activity_log(user_id, log_msg)
                        response_data = {
                            "status": "success",
                            "message": "Designation updated successfully",
                        }
                        return ApiResponse.success("True", "type_2", response_data)
                        # return JsonResponse(
                        #     {"status": "success", "message": "Designation updated"},
                        #     status=200,
                        # )
                    else:
                        return ApiResponse.response_data(
                            "Designation ID not found", status.HTTP_404_NOT_FOUND
                        )
                        # return JsonResponse(
                        #     {"status": "error", "message": "Designation ID not found"},
                        #     status=404,
                        # )
                else:
                    created_at = timezone.now()
                    cursor.execute(
                        """ 
                            SELECT designation_id FROM designation_mst
                            WHERE LOWER(designation_name)=LOWER(%s)""",
                        [designation_name],
                    )
                    duplicate = cursor.fetchone()

                    if duplicate:
                        message = f"Designation '{designation_name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )
                        # return JsonResponse(
                        #     {
                        #         "status": "error",
                        #         "message": f"Designation '{designation_name}' already exists",
                        #     },
                        #     status=409,
                        # )

                    cursor.execute(
                        """
                        INSERT INTO designation_mst 
                        (designation_name, is_active, user_type_id, created_by, created_at, updated_at)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        RETURNING designation_id
                    """,
                        [
                            designation_name,
                            is_active,
                            user_type_id,
                            created_by,
                            created_at,
                            updated_at,
                        ],
                    )
                    new_id = cursor.fetchone()[0]
                    log_msg = f"{username} created new designation'{designation_name}'"
                    user_activity_log(user_id, log_msg)

                    response_data = {
                        "status": "success",
                        "message": "Department created successfully",
                    }
                    return ApiResponse.created("True", "type_2", response_data)
                    # return JsonResponse(
                    #     {
                    #         "status": "success",
                    #         "message": "Department created successfully",
                    #     },
                    #     status=201,
                    # )

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class EmploymentView(APIView):
    def post(self, request):
        data = request.data

        employment_id = data.get("employment_id")
        employment_type = data.get("employment_type")
        is_active = data.get("is_active")
        if isinstance(is_active, str):
            if is_active.strip() == "":
                is_active = True
            else:
                is_active = is_active.lower() in ["true", "1", "t", "yes"]
        elif is_active in [None]:
            is_active = True
        created_by = data.get("created_by")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        if not employment_type or created_by is None:
            return ApiResponse.response_data(
                "Missing required fields", status.HTTP_400_BAD_REQUEST
            )
            # return JsonResponse(
            #     {"status": "error", "message": "Missing required fields"}, status=400
            # )

        updated_at = timezone.now()

        try:
            with connection.cursor() as cursor:
                if employment_id:
                    cursor.execute(
                        """
                        SELECT employment_id FROM employment_mst
                        WHERE LOWER(employment_type)=LOWER(%s)
                        AND employment_id != %s
                    """,
                        [employment_type, employment_id],
                    )
                    duplicate = cursor.fetchone()
                    if duplicate:
                        # response_data = {
                        #     "status": "error",
                        #     "message": f"Employment Type '{employment_type}' already exists",
                        # },
                        message = f"Employment Type '{employment_type}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        "SELECT employment_type FROM employment_mst WHERE employment_id = %s",
                        [employment_id],
                    )
                    result = cursor.fetchone()
                    if result:
                        old_employment = result[0]
                        cursor.execute(
                            """
                            UPDATE employment_mst
                            SET employment_type = %s,
                                is_active = %s,
                                updated_at = %s
                            WHERE employment_id = %s
                        """,
                            [employment_type, is_active, updated_at, employment_id],
                        )
                        log_msg = (
                            f"{username} updated {old_employment} to {employment_type}"
                        )
                        user_activity_log(user_id, log_msg)
                        response_data = {
                            "status": "success",
                            "message": "Employment updated successfully",
                        }
                        return ApiResponse.success("true", "type_2", response_data)
                    else:
                        return ApiResponse.response_data(
                            "Employment ID not found", status.HTTP_400_BAD_REQUEST
                        )
                else:
                    created_at = timezone.now()

                    cursor.execute(
                        """ 
                          SELECT employment_id FROM employment_mst WHERE LOWER(employment_type)=LOWER(%s)""",
                        [employment_type],
                    )
                    duplicate = cursor.fetchone()

                    if duplicate:
                        # return JsonResponse(
                        #     {
                        #         "status": "error",
                        #         "message": f"EmploymentType '{employment_type}'already exists",
                        #     },
                        #     status=409,
                        # )
                        message = f"EmploymentType '{employment_type}'already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        """
                        INSERT INTO employment_mst (employment_type, is_active, created_at, created_by, updated_at)
                        VALUES (%s, %s, %s, %s, %s)
                        RETURNING employment_id
                    """,
                        [
                            employment_type,
                            is_active,
                            created_at,
                            created_by,
                            updated_at,
                        ],
                    )
                    new_id = cursor.fetchone()[0]
                    log_msg = (
                        f"{username} created new employment_type {employment_type}"
                    )
                    user_activity_log(user_id, log_msg)
                    response_data = {
                        "status": "success",
                        "message": "Employment created successfully",
                    }
                    return ApiResponse.created("True", "type_2", response_data)

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))


class GenderView(APIView):
    def post(self, request):
        data = request.data

        gender_id = data.get("gender_id")
        gender = data.get("gender")
        is_active = data.get("is_active")
        if isinstance(is_active, str):
            if is_active.strip() == "":
                is_active = True
            else:
                is_active = is_active.lower() in ["true", "1", "t", "yes"]
        elif is_active in [None]:
            is_active = True
        created_by = data.get("created_by")

        if not gender or created_by is None:
            return ApiResponse.response_data(
                "Missing required fields", status.HTTP_400_BAD_REQUEST
            )

        updated_at = timezone.now()

        try:
            with connection.cursor() as cursor:
                if gender_id:
                    cursor.execute(
                        """
                        SELECT gender_id FROM gender_mst
                        WHERE LOWER(gender) = LOWER(%s)
                        AND gender_id != %s
                    """,
                        [gender, gender_id],
                    )
                    duplicate = cursor.fetchone()
                    if duplicate:
                        # return JsonResponse(
                        #     {
                        #         "status": "error",
                        #         "message": f"Gender '{gender}' already exists",
                        #     },
                        #     status=409,
                        # )
                        message = f"Gender '{gender}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )
                    cursor.execute(
                        "SELECT 1 FROM gender_mst WHERE gender_id = %s", [gender_id]
                    )
                    if cursor.fetchone():

                        cursor.execute(
                            """
                            UPDATE gender_mst
                            SET gender = %s,
                                is_active = %s,
                                updated_at = %s
                            WHERE gender_id = %s
                        """,
                            [gender, is_active, updated_at, gender_id],
                        )
                        response_data = {
                            "status": "success",
                            "message": "Gender updated successfully",
                        }
                        return ApiResponse.success("true", "type_2", response_data)
                    else:
                        return ApiResponse.response_data(
                            "Gender ID not found", status.HTTP_404_NOT_FOUND
                        )
                else:

                    created_at = timezone.now()
                    cursor.execute(
                        """SELECT gender_id FROM gender_mst WHERE LOWER(gender)=LOWER(%s)""",
                        [gender],
                    )
                    duplicate = cursor.fetchone()

                    if duplicate:
                        # return JsonResponse(
                        #     {
                        #         "status": "error",
                        #         "message": f"Gender '{gender}'already exists",
                        #     },
                        #     status=409,
                        # )

                        message = f"Gender '{gender}'already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        """
                        INSERT INTO gender_mst (gender, is_active, created_by, updated_at, created_at)
                        VALUES (%s, %s, %s, %s, %s)
                        RETURNING gender_id
                    """,
                        [gender, is_active, created_by, updated_at, created_at],
                    )
                    new_id = cursor.fetchone()[0]
                    response_data = {
                        "status": "success",
                        "message": "Gender created successfully",
                    }
                    return ApiResponse.success("true", "type_2", response_data)

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class LineView(APIView):
    def post(self, request):
        data = request.data
        line_id = data.get("line_id")
        line_name = data.get("line_name")
        is_active = data.get("is_active")
        if isinstance(is_active, str):
            if is_active.strip() == "":
                is_active = True
            else:
                is_active = is_active.lower() in ["true", "1", "t", "yes"]
        elif is_active in [None]:
            is_active = True
        created_by = data.get("created_by")
        line_supervisor = data.get("line_supervisor")
        area_id = data.get("area_id")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        if not line_name or created_by in [None, ""]:
            return ApiResponse.response_data(
                "Missing required fields", status.HTTP_400_BAD_REQUEST
            )

        if not area_id:
            return ApiResponse.response_data(
                "Area is required", status.HTTP_400_BAD_REQUEST
            )

        updated_at = timezone.now()

        try:
            with connection.cursor() as cursor:
                if line_id:
                    cursor.execute(
                        """
                        SELECT line_id 
                        FROM line_mst 
                        WHERE LOWER(line_name) =LOWER(%s)
                          AND line_id != %s
                        """,
                        [line_name, line_id],
                    )
                    duplicate = cursor.fetchone()
                    if duplicate:
                        # return JsonResponse(
                        #     {
                        #         "status": "error",
                        #         "message": f"Line '{line_name}' already exists",
                        #     },
                        #     status=409,
                        # )
                        message = f"Line '{line_name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        "SELECT line_name FROM line_mst WHERE line_id = %s", [line_id]
                    )
                    result = cursor.fetchone()
                    if result:
                        old_line = result[0]
                        cursor.execute(
                            """
                            UPDATE line_mst
                            SET line_name = %s,
                                is_active = %s,
                                updated_at = %s,
                                line_supervisor=%s,
                                area_id=%s
                            WHERE line_id = %s 
                        """,
                            [
                                line_name,
                                is_active,
                                updated_at,
                                line_supervisor,
                                area_id,
                                line_id,
                            ],
                        )
                        log_msg = f"{username} updated line from '{old_line}' to '{line_name}'"
                        user_activity_log(user_id, log_msg)
                        response_data = {
                            "status": "success",
                            "message": "Line updated successfully",
                        }
                        return ApiResponse.success("true", "type_2", response_data)
                    else:
                        return ApiResponse.response_data(
                            "Line ID not found", status.HTTP_404_NOT_FOUND
                        )
                else:
                    created_at = timezone.now()
                    cursor.execute(
                        """
                            SELECT line_id 
                            FROM line_mst 
                            WHERE LOWER(line_name) = LOWER(%s)
                            """,
                        [line_name],
                    )
                    duplicate = cursor.fetchone()

                    if duplicate:
                        message = f"Line '{line_name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )
                        # return JsonResponse(
                        #     {
                        #         "status": "error",
                        #         "message": f"Line '{line_name}'already exists",
                        #     },
                        #     status=409,
                        # )
                    cursor.execute(
                        """
                        INSERT INTO line_mst (line_name, is_active, created_by, updated_at, created_at,line_supervisor, area_id)
                        VALUES (%s, %s, %s, %s, %s,%s, %s)
                        RETURNING line_id
                    """,
                        [
                            line_name,
                            is_active,
                            created_by,
                            updated_at,
                            created_at,
                            line_supervisor,
                            area_id,
                        ],
                    )
                    new_id = cursor.fetchone()[0]
                    log_msg = f"{username} created new line'{line_name}'"
                    user_activity_log(user_id, log_msg)
                    response_data = {
                        "status": "success",
                        "message": "Line created successfully",
                    }
                    return ApiResponse.success("True", "type_2", response_data)

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class MaintenanceTypeView(APIView):
    def post(self, request):
        data = request.data

        service_id = data.get("service_id")
        service_name = data.get("service_name")
        is_active = data.get("is_active")
        if isinstance(is_active, str):
            if is_active.strip() == "":
                is_active = True
            else:
                is_active = is_active.lower() in ["true", "1", "t", "yes"]
        elif is_active in [None]:
            is_active = True
        created_by = data.get("created_by")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        if not service_name or created_by is None:
            return ApiResponse.response_data(
                "Missing required fields", status.HTTP_400_BAD_REQUEST
            )

        updated_at = timezone.now()

        try:
            with connection.cursor() as cursor:
                if service_id:
                    cursor.execute(
                        """
                        SELECT service_id FROM maintanence_type_mst
                        WHERE LOWER(service_name) = LOWER(%s)
                          AND service_id != %s
                    """,
                        [service_name, service_id],
                    )
                    duplicate = cursor.fetchone()
                    if duplicate:
                        # return JsonResponse(
                        #     {
                        #         "status": "error",
                        #         "message": f"Maintenance '{service_name}' already exists",
                        #     },
                        #     status=409,
                        # )
                        message = f"Maintenance '{service_name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )
                    cursor.execute(
                        "SELECT service_name FROM maintanence_type_mst WHERE service_id = %s",
                        [service_id],
                    )
                    result = cursor.fetchone()
                    if result:
                        old_main_type = result[0]
                        cursor.execute(
                            """
                            UPDATE maintanence_type_mst
                            SET service_name = %s,
                                is_active = %s,
                                updated_at = %s
                            WHERE service_id = %s
                        """,
                            [service_name, is_active, updated_at, service_id],
                        )
                        log_msg = f"{username} updated service type from '{old_main_type}' to '{service_name}'"
                        user_activity_log(user_id, log_msg)
                        response_data = {
                            "status": "success",
                            "message": "Service updated successfully",
                        }
                        return ApiResponse.success("true", "type_2", response_data)
                    else:
                        return ApiResponse.response_data(
                            "Service ID not found", status.HTTP_404_NOT_FOUND
                        )

                else:
                    created_at = timezone.now()
                    cursor.execute(
                        """
                                   SELECT service_id FROM maintanence_type_mst WHERE LOWER(service_name)=LOWER(%s)""",
                        [service_name],
                    )

                    duplicate = cursor.fetchone()
                    if duplicate:
                        # return JsonResponse(
                        #     {
                        #         "status": "error",
                        #         "message": f"Maintenance '{service_name}'already exists",
                        #     },
                        #     status=409,
                        # )
                        message = f"Maintenance '{service_name}'already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        """
                        INSERT INTO maintanence_type_mst (
                            service_name, is_active, created_by, updated_at, created_at
                        ) VALUES (%s, %s, %s, %s, %s)
                        RETURNING service_id
                    """,
                        [service_name, is_active, created_by, updated_at, created_at],
                    )
                    new_id = cursor.fetchone()[0]
                    log_msg = f"{username} created new  service type '{service_name}'"
                    user_activity_log(user_id, log_msg)
                    response_data = {
                        "status": "success",
                        "message": "Service created successfully",
                    }
                    return ApiResponse.success("True", "type_2", response_data)

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class ModuleMasterView(APIView):
    def post(self, request):
        data = request.data

        module_id = data.get("id")
        module_name = data.get("module_name")
        is_active = data.get("is_active")
        if isinstance(is_active, str):
            if is_active.strip() == "":
                is_active = True
            else:
                is_active = is_active.lower() in ["true", "1", "t", "yes"]
        elif is_active in [None]:
            is_active = True

        created_by = data.get("created_by")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        if not module_name or created_by is None:
            return ApiResponse.response_data(
                "Missing required fields", status.HTTP_400_BAD_REQUEST
            )

        updated_at = timezone.now()

        try:
            with connection.cursor() as cursor:
                if module_id:
                    cursor.execute(
                        """
                        SELECT id FROM module_master 
                        WHERE LOWER(module_name)=LOWER(%s) AND id != %s
                    """,
                        [module_name, module_id],
                    )
                    duplicate = cursor.fetchone()
                    if duplicate:
                        # return JsonResponse(
                        #     {
                        #         "status": "error",
                        #         "message": f"Module '{module_name}' already exists",
                        #     },
                        #     status=409,
                        # )
                        message = f"Module '{module_name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        "SELECT module_name FROM module_master WHERE id = %s",
                        [module_id],
                    )
                    result = cursor.fetchone()
                    if result:
                        old_module = result[0]
                        cursor.execute(
                            """
                            UPDATE module_master
                            SET module_name = %s,
                                is_active = %s,
                                updated_at = %s
                            WHERE id = %s
                        """,
                            [module_name, is_active, updated_at, module_id],
                        )
                        log_msg = f"{username} updated module from '{old_module}' to '{module_name}'"
                        user_activity_log(user_id, log_msg)
                        response_data = {
                            "status": "success",
                            "message": "Module updated successfully",
                        }
                        return ApiResponse.success("True", "type_1", response_data)
                    else:
                        return ApiResponse.response_data(
                            "False", "Module ID not found", status.HTTP_404_NOT_FOUND
                        )
                else:
                    created_at = timezone.now()

                    cursor.execute(
                        """
                                   SELECT id FROM module_master WHERE LOWER(module_name)=LOWER(%s)""",
                        [module_name],
                    )

                    duplicate = cursor.fetchone()
                    if duplicate:
                        # return JsonResponse(
                        #     {
                        #         "status": "error",
                        #         "message": f"EmploymentType '{module_name}'already exists",
                        #     },
                        #     status=409,
                        # )
                        message = f"EmploymentType '{module_name}'already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        """
                        INSERT INTO module_master (
                            module_name, is_active, created_by, created_at, updated_at
                        ) VALUES (%s, %s, %s, %s, %s)
                        RETURNING id
                    """,
                        [module_name, is_active, created_by, created_at, updated_at],
                    )
                    new_id = cursor.fetchone()[0]
                    log_msg = f"{username} created new module '{module_name}'"
                    user_activity_log(user_id, log_msg)

                    response_data = {
                        "status": "success",
                        "message": "Module created successfully",
                    }
                    return ApiResponse.created("true", "type_2", data)

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class ShiftMasterView(APIView):
    def post(self, request):

        data = request.data
        shift_id = data.get("id")
        shift_name = data.get("shift_name")
        start_time = data.get("start_time")
        end_time = data.get("end_time")
        created_by = data.get("created_by")
        is_active = data.get("is_active", True)
        plant = data.get("plant")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        from datetime import datetime, time

        if not all([shift_name, start_time, end_time, created_by]):
            return ApiResponse.response_data(
                "Missing required fields", status.HTTP_400_BAD_REQUEST
            )

        def normalize_to_hhmmss(t_str):
            if not isinstance(t_str, str):
                raise ValueError("Time must be a string")
            parts = t_str.strip().split(":")
            if len(parts) == 2:
                h, m = parts
                s = "00"
            elif len(parts) == 3:
                h, m, s = parts
            else:
                raise ValueError("Invalid time format")
            return f"{int(h):02d}:{int(m):02d}:{int(s):02d}"

        try:
            start_norm = normalize_to_hhmmss(start_time)
            end_norm = normalize_to_hhmmss(end_time)

        except (ValueError, AttributeError, TypeError):
            return ApiResponse.response_data(
                "Invalid time format, expected HH:MM or HH:MM:SS",
                status.HTTP_400_BAD_REQUEST,
            )

        if start_norm == end_norm:
            return ApiResponse.response_data(
                "End time must be different from Start time",
                status.HTTP_400_BAD_REQUEST,
            )

        try:
            start_dt = datetime.strptime(start_norm, "%H:%M:%S").time()
            end_dt = datetime.strptime(end_norm, "%H:%M:%S").time()
        except ValueError:
            return ApiResponse.response_data(
                "Invalid time values (hour or minute out of range)",
                status.HTTP_400_BAD_REQUEST,
            )

        if not (time(0, 0, 0) <= start_dt <= time(23, 59, 59)):
            return ApiResponse.response_data(
                "Start time must be within 24 hours", status.HTTP_400_BAD_REQUEST
            )
        if not (time(0, 0, 0) <= end_dt <= time(23, 59, 59)):
            return ApiResponse.response_data(
                "End time must be within 24 hours", status.HTTP_400_BAD_REQUEST
            )

        updated_at = timezone.now()
        try:
            with connection.cursor() as cursor:

                if shift_id:
                    # ======================
                    #       UPDATE LOGIC
                    # ======================

                    cursor.execute(
                        "SELECT shift_name FROM shift_mst WHERE id = %s", [shift_id]
                    )
                    result = cursor.fetchone()
                    if result:
                        old_shift = result[0]

                        # Get the first shift against the plant
                        cursor.execute(
                            """
                            SELECT s.id, s.shift_name, s.plant, p.day_start_time
                            FROM shift_mst s
                            INNER JOIN plant_mst p ON s.plant = p.plant_id
                            WHERE s.plant = %s
                            ORDER BY s.id ASC
                            LIMIT 1
                        """,
                            (plant,),
                        )

                        first_record = cursor.fetchone()
                        if first_record:
                            first_shift_id = first_record[0]
                            plant_with_day_start_time = first_record[3]
                        else:
                            first_shift_id = None
                            plant_with_day_start_time = None

                        # Compare two shift_ids is equal or not
                        if first_shift_id is not None and int(first_shift_id) == int(
                            shift_id
                        ):
                            if start_dt != plant_with_day_start_time:
                                expected = plant_with_day_start_time.strftime(
                                    "%H:%M:%S"
                                )
                                return ApiResponse.response_data(
                                    f"First shift for this plant must start at {expected} -update",
                                    status.HTTP_400_BAD_REQUEST,
                                )

                        cursor.execute(
                            "SELECT COUNT(*) FROM shift_mst WHERE shift_name = %s AND plant = %s AND id != %s",
                            [shift_name, plant, shift_id],
                        )
                        duplicate_count = cursor.fetchone()[0]
                        if duplicate_count > 0:
                            return ApiResponse.response_data(
                                "Shift name already exists in this plant",
                                status.HTTP_400_BAD_REQUEST,
                            )

                        # 1. Start time must be unique
                        cursor.execute(
                            """
                            SELECT 1 FROM shift_mst 
                            WHERE plant = %s AND start_time = %s AND id != %s
                        """,
                            [plant, start_time, shift_id],
                        )
                        if cursor.fetchone():
                            return ApiResponse.response_data(
                                "Another shift with this start time already exists in this plant-update",
                                status.HTTP_400_BAD_REQUEST,
                            )

                        # 2. End time must be unique
                        cursor.execute(
                            """
                            SELECT 1 FROM shift_mst 
                            WHERE plant = %s AND start_time = %s
                        """,
                            [plant, end_time],
                        )
                        if cursor.fetchone():
                            return ApiResponse.response_data(
                                "End time conflicts with another shift's start time in this plant",
                                status.HTTP_400_BAD_REQUEST,
                            )

                        updated_at = timezone.now()
                        cursor.execute(
                            """
                            UPDATE shift_mst
                            SET shift_name = %s, start_time = %s, end_time = %s,is_active=%s,updated_at = %s, plant= %s
                            WHERE id = %s
                        """,
                            [
                                shift_name,
                                start_time,
                                end_time,
                                is_active,
                                updated_at,
                                plant,
                                shift_id,
                            ],
                        )
                        log_msg = f"{username} updated shift from '{old_shift}' to '{shift_name}'"
                        user_activity_log(user_id, log_msg)
                        response_data = {
                            "status": "success",
                            "message": "Shift updated successfully",
                        }
                        return ApiResponse.success("true", "type_2", response_data)

                    else:
                        return ApiResponse.response_data(
                            "Shift ID not found", status.HTTP_404_NOT_FOUND
                        )

                else:
                    # ======================
                    #       CREATE LOGIC
                    # ======================
                    cursor.execute(
                        """
                        SELECT p.day_start_time, COUNT(s.id) AS shift_count
                        FROM plant_mst p
                        LEFT JOIN shift_mst s ON s.plant = p.plant_id
                        WHERE p.plant_id = %s
                        GROUP BY p.day_start_time
                    """,
                        [plant],
                    )
                    row = cursor.fetchone()

                    if not row:
                        return ApiResponse.response_data(
                            "Plant ID not found", status.HTTP_404_NOT_FOUND
                        )

                    plant_day_start_time, shift_count = row

                    # --- First Shift Rules ---
                    if shift_count == 0:
                        if start_dt != plant_day_start_time:
                            expected = plant_day_start_time.strftime("%H:%M:%S")
                            return ApiResponse.response_data(
                                f"First shift for this plant must start at {expected}",
                                status.HTTP_400_BAD_REQUEST,
                            )

                    # --- Subsequent Shift Rules ---
                    else:
                        # 1. Start time must be unique
                        cursor.execute(
                            """
                            SELECT id FROM shift_mst 
                            WHERE plant = %s AND start_time = %s
                        """,
                            [plant, start_time],
                        )

                        duplicate_start = cursor.fetchone()
                        if duplicate_start:
                            return ApiResponse.response_data(
                                "A shift with this start time already exists for this plant",
                                status.HTTP_400_BAD_REQUEST,
                            )

                        # if end_time matches ANY OTHER shift's START time
                        cursor.execute(
                            """
                            SELECT 1 FROM shift_mst 
                            WHERE plant = %s AND start_time = %s
                        """,
                            [plant, end_time],
                        )
                        if cursor.fetchone():
                            return ApiResponse.response_data(
                                "End time conflicts with another shift's start time in this plant",
                                status.HTTP_400_BAD_REQUEST,
                            )

                    created_at = timezone.now()

                    cursor.execute(
                        """
                        INSERT INTO shift_mst (shift_name, start_time, end_time, is_active, created_by, created_at, updated_at, plant)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                    """,
                        [
                            shift_name,
                            start_time,
                            end_time,
                            is_active,
                            created_by,
                            created_at,
                            updated_at,
                            plant,
                        ],
                    )

                    new_id = cursor.fetchone()[0]
                    log_msg = f"{username} created new shift '{shift_name}'"

                    user_activity_log(user_id, log_msg)
                    response_data = {
                        "status": "success",
                        "message": "Shift created successfully",
                    }
                    return ApiResponse.success("true", "type_2", response_data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class PlantMasterView(APIView):
    def post(self, request):
        data = request.data

        plant_id = data.get("plant_id")
        plant_name = data.get("plant_name")
        is_active = data.get("is_active")
        if isinstance(is_active, str):
            if is_active.strip() == "":
                is_active = True
            else:
                is_active = is_active.lower() in ["true", "1", "t", "yes"]
        elif is_active in [None]:
            is_active = True
        created_by = data.get("created_by")
        plant_location = data.get("plant_location")
        plant_type = data.get("plant_type")
        address = data.get("address")
        pincode = data.get("pincode")
        gst_number = data.get("gst_number")
        business_registration_number = data.get("business_registration_number")
        plant_manager = data.get("plant_manager")
        day_start_time = data.get("day_start_time")
        # start_time = data.get("start_time")
        # end_time = data.get("end_time")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        if not plant_name or created_by is None:
            return ApiResponse.response_data(
                "Missing required fields", status.HTTP_400_BAD_REQUEST
            )

        # if start_time and end_time:
        #     try:
        #         fmt = "%H:%M:%S" if len(start_time.split(":")) == 3 else "%H:%M"
        #         start_dt = datetime.strptime(start_time, fmt).time()
        #         end_dt = datetime.strptime(end_time, fmt).time()
        #     except ValueError:
        #         return ApiResponse.response_data('Start time and End time must be within 24 hours (00:00:00 - 23:59:59)', status.HTTP_400_BAD_REQUEST)

        #     if not (
        #         datetime.strptime("00:00:00", "%H:%M:%S").time()
        #         <= start_dt
        #         <= datetime.strptime("23:59:59", "%H:%M:%S").time()
        #     ):

        #         return ApiResponse.response_data('Start time must be within 24 hours', status.HTTP_400_BAD_REQUEST)

        #     if not (
        #         datetime.strptime("00:00:00", "%H:%M:%S").time()
        #         <= end_dt
        #         <= datetime.strptime("23:59:59", "%H:%M:%S").time()
        #     ):

        #         return ApiResponse.response_data('End time must be within 24 hours', status.HTTP_400_BAD_REQUEST)

        updated_at = timezone.now()

        try:
            with connection.cursor() as cursor:
                if plant_id:
                    cursor.execute(
                        "SELECT plant_name FROM plant_mst WHERE plant_id = %s",
                        [plant_id],
                    )
                    result = cursor.fetchone()
                    if result:
                        old_plant = result[0]
                        if plant_name.lower() != old_plant.lower():
                            cursor.execute(
                                """
                                SELECT COUNT(*) FROM plant_mst
                                WHERE LOWER(plant_name) = LOWER(%s) AND plant_id != %s
                            """,
                                [plant_name, plant_id],
                            )
                            if cursor.fetchone()[0] > 0:
                                message = f"Plant '{plant_name}' already exists"
                                return ApiResponse.response_data(
                                    message, status.HTTP_409_CONFLICT
                                )

                        cursor.execute(
                            """
                            UPDATE plant_mst
                            SET plant_name = %s, is_active = %s, updated_at = %s, plant_location=%s, plant_type=%s, address=%s, pincode=%s, gst_number=%s, business_registration_number=%s,
                                plant_manager=%s, day_start_time=%s
                            WHERE plant_id = %s
                        """,
                            [
                                plant_name,
                                is_active,
                                updated_at,
                                plant_location,
                                plant_type,
                                address,
                                pincode,
                                gst_number,
                                business_registration_number,
                                plant_manager,
                                day_start_time,
                                # end_time,
                                plant_id,
                            ],
                        )
                        log_msg = f"{username} updated plant from '{old_plant}' to '{plant_name}'"
                        user_activity_log(user_id, log_msg)
                        response_data = {
                            "status": "success",
                            "message": "Plant updated successfully",
                        }
                        return ApiResponse.success("true", "type_2", response_data)

                    else:
                        return ApiResponse.response_data(
                            "Plant ID not found", status.HTTP_404_NOT_FOUND
                        )

                else:
                    created_at = timezone.now()
                    cursor.execute(
                        """
                                   SELECT plant_id FROM plant_mst WHERE LOWER(plant_name)=LOWER(%s)""",
                        [plant_name],
                    )

                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f"Plant '{plant_name}'already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        """
                        INSERT INTO plant_mst (plant_name, is_active, created_by, created_at, updated_at, plant_location, plant_type, address, pincode, gst_number, business_registration_number, plant_manager,day_start_time)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING plant_id
                    """,
                        [
                            plant_name,
                            is_active,
                            created_by,
                            created_at,
                            updated_at,
                            plant_location,
                            plant_type,
                            address,
                            pincode,
                            gst_number,
                            business_registration_number,
                            plant_manager,
                            day_start_time,
                        ],
                    )
                    new_id = cursor.fetchone()[0]
                    log_msg = f"{username} created new plant'{plant_name}'"
                    user_activity_log(user_id, log_msg)
                    response_data = {
                        "status": "success",
                        "message": "Plant created successfully",
                    }
                    return ApiResponse.success("true", "type_2", response_data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class BaseUrlMasterView(APIView):
    def post(self, request):
        data = request.data

        base_id = data.get("id")
        base_url = data.get("base_url")
        url_name = data.get("url_name")
        is_active = data.get("is_active")
        if isinstance(is_active, str):
            if is_active.strip() == "":
                is_active = True
            else:
                is_active = is_active.lower() in ["true", "1", "t", "yes"]
        elif is_active in [None]:
            is_active = True
        module_id = data.get("module_id")
        created_by = data.get("created_by")
        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        if not all([base_url, url_name, module_id, created_by]):
            return ApiResponse.response_data(
                "Missing required fields", status.HTTP_400_BAD_REQUEST
            )

        now = timezone.now()

        try:
            with connection.cursor() as cursor:
                if base_id:

                    cursor.execute(
                        "SELECT base_url FROM base_url_master WHERE id = %s", [base_id]
                    )
                    result = cursor.fetchone()
                    if result:
                        old_baseurl = result[0]

                        if base_url.lower() != old_baseurl.lower():
                            cursor.execute(
                                """
                                SELECT COUNT(*) FROM base_url_master 
                                WHERE LOWER(base_url) = LOWER(%s) AND id != %s
                            """,
                                [base_url, base_id],
                            )
                            if cursor.fetchone()[0] > 0:
                                message = f"Base URL '{base_url}' already exists"
                                return ApiResponse.response_data(
                                    message, status.HTTP_409_CONFLICT
                                )

                        cursor.execute(
                            """
                            UPDATE base_url_master
                            SET base_url = %s,
                                url_name = %s,
                                is_active = %s,
                                module_id = %s,
                                updated_at = %s
                            WHERE id = %s
                        """,
                            [base_url, url_name, is_active, module_id, now, base_id],
                        )
                        log_msg = f"{username} updated baseURL from '{old_baseurl}' to '{base_url}'"
                        user_activity_log(user_id, log_msg)
                        response_data = {
                            "status": "success",
                            "message": "Base URL updated successfully",
                        }
                        return ApiResponse.success("true", "type_2", response_data)
                    else:
                        return ApiResponse.response_data(
                            "ID not found", status.HTTP_404_NOT_FOUND
                        )
                else:

                    cursor.execute(
                        """
                                   SELECT id FROM base_url_master WHERE LOWER(base_url)=LOWER(%s)""",
                        [base_url],
                    )

                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f"Base URL '{base_url}'already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        """
                        INSERT INTO base_url_master (
                            base_url, url_name, is_active, module_id, created_by, created_at, updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                    """,
                        [
                            base_url,
                            url_name,
                            is_active,
                            module_id,
                            created_by,
                            now,
                            now,
                        ],
                    )
                    new_id = cursor.fetchone()[0]
                    log_msg = f"{username} created new base_url '{base_url}'"
                    user_activity_log(user_id, log_msg)

                    response_data = {
                        "status": "success",
                        "message": "Base URL created successfully",
                    }
                    return ApiResponse.success("true", "type_2", response_data)

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class FaultView(APIView):
    def post(self, request):
        data = request.data

        fault_id = data.get("fault_id")
        fault_name = data.get("fault_name")
        is_active = data.get("is_active")
        user_id = data.get("user_id")

        username = request.META.get("HTTP_X_USERNAME", "unknown")

        if not fault_name or not user_id:
            return ApiResponse.response_data(
                "Missing required fields", status.HTTP_400_BAD_REQUEST
            )

        now = timezone.now()

        try:
            with connection.cursor() as cursor:

                cursor.execute(
                    "SELECT usertype FROM users_mst WHERE id = %s", [user_id]
                )
                usertype_result = cursor.fetchone()
                if not usertype_result or usertype_result[0] != 2:
                    return ApiResponse.response_data(
                        "Invalid user_id. Only employees (usertype 2) can be assigned to faults.",
                        status.HTTP_403_FORBIDDEN,
                    )

                if fault_id:
                    cursor.execute(
                        "SELECT fault_name FROM fault_mst WHERE fault_id = %s",
                        [fault_id],
                    )
                    result = cursor.fetchone()

                    if result:
                        old_fault = result[0]
                        if fault_name.lower() != old_fault.lower():
                            cursor.execute(
                                """
                                SELECT COUNT(*) FROM fault_mst
                                WHERE LOWER(fault_name) = LOWER(%s) AND fault_id != %s
                            """,
                                [fault_name, fault_id],
                            )
                            if cursor.fetchone()[0] > 0:
                                message = f"Fault '{fault_name}' already exists"
                                return ApiResponse.response_data(
                                    message, status.HTTP_409_CONFLICT
                                )
                        cursor.execute(
                            """
                            UPDATE fault_mst
                            SET fault_name = %s,
                                is_active = %s,
                                updated_on = %s,
                                user_id=%s
                            WHERE fault_id = %s
                        """,
                            [fault_name, is_active, now, user_id, fault_id],
                        )

                        log_msg = f"{username} updated fault from '{old_fault}' to '{fault_name}'"
                        user_activity_log(user_id, log_msg)

                        response_data = {
                            "status": "success",
                            "message": "Fault updated successfully",
                        }
                        return ApiResponse.success("true", "type_2", response_data)
                    else:
                        return ApiResponse.response_data(
                            "Fault ID not found", status.HTTP_404_NOT_FOUND
                        )
                else:

                    cursor.execute(
                        """
                        SELECT fault_id FROM fault_mst WHERE LOWER(fault_name) = LOWER(%s)
                    """,
                        [fault_name],
                    )

                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f"Fault '{fault_name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        """
                        INSERT INTO fault_mst (fault_name, is_active, user_id, created_on, updated_on)
                        VALUES (%s, %s, %s, %s, %s)
                        RETURNING fault_id
                    """,
                        [fault_name, is_active, user_id, now, now],
                    )

                    new_id = cursor.fetchone()[0]

                    log_msg = f"{username} created new fault '{fault_name}'"
                    user_activity_log(user_id, log_msg)

                    response_data = {
                        "status": "success",
                        "message": "Fault created successfully",
                        "fault_id": new_id,
                    }
                    return ApiResponse.success("true", "type_2", response_data)

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class PlanttypeView(APIView):
    def post(self, request):
        data = request.data
        type_id = data.get("id")
        plant_type = data.get("plant_type")
        is_active = data.get("is_active")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        if not plant_type:
            return ApiResponse.response_data(
                "Missing required fields", status.HTTP_400_BAD_REQUEST
            )

        now = timezone.now()

        try:
            with connection.cursor() as cursor:
                if type_id:
                    cursor.execute(
                        "SELECT plant_type FROM plant_type WHERE id = %s", [type_id]
                    )
                    result = cursor.fetchone()
                    if result:
                        old_type = result[0]
                        if plant_type.lower() != old_type.lower():
                            cursor.execute(
                                """
                                SELECT COUNT(*) FROM plant_type
                                WHERE LOWER(plant_type) = LOWER(%s) AND id != %s
                            """,
                                [plant_type, type_id],
                            )
                            if cursor.fetchone()[0] > 0:
                                message = f"Plant type '{plant_type}' already exists"
                                return ApiResponse.response_data(
                                    message, status.HTTP_409_CONFLICT
                                )

                        cursor.execute(
                            """
                            UPDATE plant_type
                            SET plant_type= %s,
                                updated_at = %s,
                                is_active=%s
                            WHERE id = %s
                        """,
                            [plant_type, now, is_active, type_id],
                        )
                        log_msg = f"{username} updated plant type from'{old_type}'to '{plant_type}'"
                        user_activity_log(user_id, log_msg)

                        response_data = {
                            "status": "success",
                            "message": "Plant type updated successfully",
                        }
                        return ApiResponse.success("true", "type_2", response_data)
                    else:
                        return ApiResponse.response_data(
                            "Plant type ID not found", status.HTTP_404_NOT_FOUND
                        )
                else:

                    now = timezone.now()
                    cursor.execute(
                        """SELECT id FROM plant_type WHERE LOWER(plant_type)=LOWER(%s)""",
                        [plant_type],
                    )
                    duplicate = cursor.fetchone()

                    if duplicate:
                        message = f"Plant type'{plant_type}'already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        """
                        INSERT INTO plant_type (plant_type, created_at, updated_at, is_active)
                        VALUES (%s, %s, %s, %s)
                        RETURNING id
                    """,
                        [plant_type, now, now, is_active],
                    )
                    new_id = cursor.fetchone()[0]
                    log_msg = f"{username} created new plant type'{plant_type}'"
                    user_activity_log(user_id, log_msg)

                    response_data = {
                        "status": "success",
                        "message": "Plant type created successfully",
                    }
                    return ApiResponse.created("true", "type_2", response_data)

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class AreaView(APIView):
    def post(self, request):
        data = request.data
        area_id = data.get("area_id")
        area_name = data.get("area_name")
        is_active = data.get("is_active")
        plant_id = data.get("plant_id")
        area_supervisor = data.get("area_supervisor")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        if not area_name or not plant_id:
            return ApiResponse.response_data(
                "Missing required fields (area_name and plant_id are required)",
                status.HTTP_400_BAD_REQUEST,
            )

        now = timezone.now()

        try:
            with connection.cursor() as cursor:
                if area_id:

                    cursor.execute(
                        "SELECT area_name, plant FROM area_mst WHERE area_id = %s",
                        [area_id],
                    )
                    result = cursor.fetchone()
                    if result:
                        old_name, old_plant_id = result[0], result[1]

                        if (
                            area_name.lower() != old_name.lower()
                            or plant_id != old_plant_id
                        ):
                            cursor.execute(
                                """
                                SELECT COUNT(*) FROM area_mst
                                WHERE LOWER(area_name) = LOWER(%s) AND plant = %s AND area_id != %s
                            """,
                                [area_name, plant_id, area_id],
                            )
                            if cursor.fetchone()[0] > 0:
                                message = f"Area '{area_name}' already exists for plant"
                                return ApiResponse.response_data(
                                    message, status.HTTP_409_CONFLICT
                                )

                        cursor.execute(
                            """
                            UPDATE area_mst
                            SET area_name = %s,
                                plant = %s,
                                area_supervisor = %s,
                                updated_at = %s,
                                is_active = %s
                            WHERE area_id = %s
                        """,
                            [
                                area_name,
                                plant_id,
                                area_supervisor,
                                now,
                                is_active,
                                area_id,
                            ],
                        )

                        log_msg = f"{username} updated area from '{old_name}' (plant {old_plant_id}) to '{area_name}' (plant {plant_id})"
                        if area_supervisor:
                            log_msg += f" with supervisor {area_supervisor}"
                        user_activity_log(user_id, log_msg)

                        response_data = {
                            "status": "success",
                            "message": "Area updated successfully",
                        }
                        return ApiResponse.success("true", "type_2", response_data)
                    else:
                        return ApiResponse.response_data(
                            "Area ID not found", status.HTTP_404_NOT_FOUND
                        )
                else:

                    cursor.execute(
                        """
                        SELECT area_name FROM area_mst 
                        WHERE LOWER(area_name) = LOWER(%s) AND plant = %s
                    """,
                        [area_name, plant_id],
                    )
                    duplicate = cursor.fetchone()

                    if duplicate:
                        cursor.execute(
                            """
                            SELECT plant_name 
                            FROM plant_mst 
                            WHERE plant_id = %s
                            """,
                            [plant_id],
                        )
                        plant_row = cursor.fetchone()
                        if plant_row:
                            plant_name = plant_row[0]
                        else:
                            plant_name = None

                        message = f"The area '{area_name}' already exists for this {plant_name}"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        "SELECT plant_id FROM plant_mst WHERE plant_id = %s", [plant_id]
                    )
                    plant_exists = cursor.fetchone()
                    if not plant_exists:
                        message = f"Plant ID {plant_id} does not exist"
                        return ApiResponse.response_data(
                            message, status.HTTP_404_NOT_FOUND
                        )

                    cursor.execute(
                        """
                        INSERT INTO area_mst (area_name, plant, area_supervisor, created_at, updated_at, is_active)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        RETURNING area_id
                    """,
                        [area_name, plant_id, area_supervisor, now, now, is_active],
                    )

                    new_id = cursor.fetchone()[0]
                    log_msg = f"{username} created new area '{area_name}' for plant ID {plant_id}"
                    if area_supervisor:
                        log_msg += f" with supervisor {area_supervisor}"
                    user_activity_log(user_id, log_msg)

                    response_data = {
                        "status": "success",
                        "message": "Area created successfully",
                        "area_id": new_id,
                    }
                    return ApiResponse.created("true", "type_2", response_data)

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class AssetCategoryView(APIView):
    def post(self, request):
        data = request.data

        print(data, "data-----")

        asset_id = data.get("asset_id")
        asset_name = data.get("asset_name")
        is_active = data.get("is_active")
        created_by = data.get("created_by")
        updated_by = data.get("updated_by")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        print(username, "username")
        print(user_id, "user_id")

        if not asset_name:
            return ApiResponse.response_data(
                "Missing required fields", status.HTTP_400_BAD_REQUEST
            )

        updated_at = timezone.now()
        now = timezone.now()

        try:
            with connection.cursor() as cursor:
                if asset_id:
                    cursor.execute(
                        "SELECT name FROM asset_category WHERE id=%s", [asset_id]
                    )
                    result = cursor.fetchone()
                    if result:
                        old_assetCatg = result[0]
                        if asset_name.lower() != old_assetCatg.lower():
                            cursor.execute(
                                """
                                    SELECT COUNT(*) FROM asset_category
                                    WHERE LOWER(name) = LOWER(%s) AND id != %s
                                """,
                                [asset_name, asset_id],
                            )
                            if cursor.fetchone()[0] > 0:
                                message = f"Asset '{asset_name}' already exists"
                                return ApiResponse.response_data(
                                    message, status.HTTP_409_CONFLICT
                                )

                        cursor.execute(
                            """
                             UPDATE asset_category
                            SET name = %s,
                                is_active = %s,
                                updated_at = %s,
                                updated_by = %s
                            WHERE id = %s
                        """,
                            [asset_name, is_active, updated_at, user_id, asset_id],
                        )
                        log_msg = f"{username} updated designation from '{old_assetCatg}' to '{asset_name}'"
                        user_activity_log(user_id, log_msg)
                        response_data = {
                            "status": "success",
                            "message": "Asset Category updated successfully",
                        }
                        return ApiResponse.success("true", "type_2", response_data)
                    else:
                        return ApiResponse.response_data(
                            "Asset ID not found", status.HTTP_404_NOT_FOUND
                        )
                else:
                    print("jjjjjjjjj")
                    created_at = timezone.now()
                    updated_at = timezone.now()
                    cursor.execute(
                        """ 
                            SELECT id FROM asset_category
                            WHERE LOWER(name)=LOWER(%s)""",
                        [asset_name],
                    )
                    duplicate = cursor.fetchone()

                    if duplicate:
                        message = f"Asset'{asset_name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        """
                        INSERT INTO asset_category 
                        (name, is_active, created_at, updated_at,created_by)
                        VALUES (%s, %s, %s, %s,%s)
                        RETURNING id
                    """,
                        [asset_name, is_active, created_at, updated_at, user_id],
                    )
                    print(cursor, "cursor--------")
                    new_id = cursor.fetchone()[0]
                    log_msg = f"{username} created new Asset Category'{asset_name}'"
                    user_activity_log(user_id, log_msg)

                    response_data = {
                        "status": "success",
                        "message": "Asset Category created successfully",
                        "asset_id": new_id,
                    }
                    return ApiResponse.created("true", "type_2", response_data)

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class StationView(APIView):
    def post(self, request):
        data = request.data

        station_id = data.get("station_id")
        station_name = data.get("station_name")
        assembly_id = data.get("assembly_id")
        is_active = data.get("is_active")
        is_sub_assembly = data.get("is_sub_assembly")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        def to_bool(val, default=True):
            if isinstance(val, str):
                val = val.strip().lower()
                if val == "":
                    return default
                return val in ["true", "1", "yes", "t"]
            return val if val is not None else default

        is_active = to_bool(is_active)
        is_sub_assembly = to_bool(is_sub_assembly)

        if not station_name:
            return ApiResponse.response_data(
                "Missing required fields", status.HTTP_400_BAD_REQUEST
            )

        updated_at = timezone.now()

        try:
            with connection.cursor() as cursor:

                if station_id:

                    cursor.execute(
                        """
                        SELECT s.id, a.main_assembly
                        FROM station_mst s
                        JOIN main_assembly_mst a ON s.assembly_id = a.id
                        WHERE LOWER(s.station_name) = LOWER(%s)
                        AND s.assembly_id = %s
                        AND s.id != %s
                        """,
                        [station_name, assembly_id, station_id],
                    )
                    duplicate = cursor.fetchone()

                    if duplicate:
                        _, assembly_name = duplicate
                        return ApiResponse.response_data(
                            f"Station '{station_name}' already exists under Main Assembly '{assembly_name}'",
                            status.HTTP_409_CONFLICT,
                        )

                    cursor.execute(
                        "SELECT station_name FROM station_mst WHERE id = %s",
                        [station_id],
                    )
                    result = cursor.fetchone()
                    if not result:
                        return ApiResponse.response_data(
                            "Station ID not found", status.HTTP_404_NOT_FOUND
                        )

                    old_name = result[0]

                    cursor.execute(
                        """
                        UPDATE station_mst
                        SET station_name = %s,
                            assembly_id = %s,
                            is_active = %s,
                            updated_at = %s,
                            is_sub_assembly = %s
                        WHERE id = %s
                        """,
                        [
                            station_name,
                            assembly_id,
                            is_active,
                            updated_at,
                            is_sub_assembly,
                            station_id,
                        ],
                    )

                    log_msg = f"{username} updated station from '{old_name}' to '{station_name}'"
                    user_activity_log(user_id, log_msg)

                    return ApiResponse.success(
                        "True",
                        "type_2",
                        {
                            "status": "success",
                            "message": "Station updated successfully",
                        },
                    )

                else:
                    created_at = timezone.now()

                    cursor.execute(
                        """
                        SELECT s.id, a.main_assembly
                        FROM station_mst s
                        JOIN main_assembly_mst a ON s.assembly_id = a.id
                        WHERE LOWER(s.station_name) = LOWER(%s)
                        AND s.assembly_id = %s
                        """,
                        [station_name, assembly_id],
                    )
                    duplicate = cursor.fetchone()

                    if duplicate:
                        _, assembly_name = duplicate
                        return ApiResponse.response_data(
                            f"Station '{station_name}' already exists under Main Assembly '{assembly_name}'",
                            status.HTTP_409_CONFLICT,
                        )

                    cursor.execute(
                        """
                        INSERT INTO station_mst 
                        (station_name, assembly_id, is_active, created_at, updated_at, is_sub_assembly)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        RETURNING id
                        """,
                        [
                            station_name,
                            assembly_id,
                            is_active,
                            created_at,
                            updated_at,
                            is_sub_assembly,
                        ],
                    )

                    new_id = cursor.fetchone()[0]

                    log_msg = f"{username} created new station '{station_name}'"
                    user_activity_log(user_id, log_msg)

                    return ApiResponse.created(
                        "True",
                        "type_2",
                        {
                            "status": "success",
                            "message": "Station created successfully",
                        },
                    )

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class AssemblyView(APIView):
    def post(self, request):
        data = request.data

        assembly_id = data.get("id")
        assembly_name = data.get("assembly_name")
        is_active = data.get("is_active")
        plant = data.get("plant")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        def str_to_bool(value, default=True):
            if isinstance(value, str):
                value = value.strip().lower()
                if value == "":
                    return default
                return value in ["true", "1", "t", "yes"]
            return value if value is not None else default

        is_active = str_to_bool(is_active)

        if not assembly_name:
            return ApiResponse.response_data(
                "Missing required field: assembly_name", status.HTTP_400_BAD_REQUEST
            )

        updated_at = timezone.now()

        try:
            with connection.cursor() as cursor:

                if assembly_id:

                    cursor.execute(
                        """
                                    SELECT a.id, p.plant_name
                FROM main_assembly_mst a
                JOIN plant_mst p ON a.plant = p.plant_id
                WHERE a.plant = %s
                AND LOWER(TRIM(a.main_assembly)) = LOWER(TRIM(%s))
                AND a.id != %s;

                    """,
                        [plant, assembly_name, assembly_id],
                    )
                    duplicate = cursor.fetchone()

                    if duplicate:
                        return ApiResponse.response_data(
                            f"Assembly name '{assembly_name}' already exists for this Plant.",
                            status.HTTP_409_CONFLICT,
                        )

                    cursor.execute(
                        """
                        UPDATE main_assembly_mst
                        SET main_assembly = %s,
                            is_active = %s,
                            plant = %s,
                            updated_at = %s
                        WHERE id = %s
                    """,
                        [assembly_name, is_active, plant, updated_at, assembly_id],
                    )

                    log_msg = f"{username} updated Assembly '{assembly_name}'"
                    user_activity_log(user_id, log_msg)

                    return ApiResponse.success(
                        "True",
                        "type_2",
                        {
                            "status": "success",
                            "message": "Assembly updated successfully",
                        },
                    )

                else:
                    cursor.execute(
                        """
                        SELECT id 
                        FROM main_assembly_mst
                        WHERE plant = %s 
                        AND LOWER(TRIM(main_assembly)) = LOWER(TRIM(%s))
                    """,
                        [plant, assembly_name],
                    )
                    duplicate = cursor.fetchone()

                    if duplicate:
                        return ApiResponse.response_data(
                            f"Assembly name '{assembly_name}' already exists for this Plant.",
                            status.HTTP_409_CONFLICT,
                        )

                    created_at = timezone.now()
                    cursor.execute(
                        """
                        INSERT INTO main_assembly_mst
                        (main_assembly, is_active, plant, created_at, updated_at)
                        VALUES (%s, %s, %s, %s, %s)
                        RETURNING id
                    """,
                        [assembly_name, is_active, plant, created_at, updated_at],
                    )

                    new_id = cursor.fetchone()[0]

                    log_msg = f"{username} created new Assembly '{assembly_name}'"
                    user_activity_log(user_id, log_msg)

                    return ApiResponse.created(
                        "True",
                        "type_2",
                        {
                            "status": "success",
                            "message": "Assembly created successfully",
                            "id": new_id,
                        },
                    )

        except IntegrityError:
            return ApiResponse.response_data(
                f"Assembly '{assembly_name}' already exists for this Plant.",
                status.HTTP_409_CONFLICT,
            )

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class VehicleTypeView(APIView):
    def post(self, request):
        data = request.data

        vehicle_type_id = data.get("vehicle_type_id")
        name = data.get("name")
        is_active = data.get("is_active")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        # Handle is_active conversion
        if isinstance(is_active, str):
            if is_active.strip() == "":
                is_active = True
            else:
                is_active = is_active.lower() in ["true", "1", "t", "yes"]
        elif is_active in [None]:
            is_active = True

        if not name:
            return ApiResponse.response_data(
                "Missing required field: name", status.HTTP_400_BAD_REQUEST
            )

        updated_at = timezone.now()

        try:
            with connection.cursor() as cursor:
                if vehicle_type_id:
                    # Check for duplicate name (excluding current record)
                    cursor.execute(
                        """
                        SELECT id FROM vehicle_type
                        WHERE LOWER(name) = LOWER(%s)
                        AND id != %s
                        """,
                        [name, vehicle_type_id],
                    )
                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f"Vehicle type '{name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    # Get current vehicle type name for logging
                    cursor.execute(
                        "SELECT name FROM vehicle_type WHERE id = %s",
                        [vehicle_type_id],
                    )
                    result = cursor.fetchone()
                    if result:
                        old_name = result[0]
                        cursor.execute(
                            """
                            UPDATE vehicle_type
                            SET name = %s,
                                is_active = %s,
                                updated_at = %s
                            WHERE id = %s
                            """,
                            [
                                name,
                                is_active,
                                updated_at,
                                vehicle_type_id,
                            ],
                        )
                        log_msg = f"{username} updated vehicle type from '{old_name}' to '{name}'"
                        user_activity_log(user_id, log_msg)
                        response_data = {
                            "status": "success",
                            "message": "Vehicle type updated successfully",
                        }
                        return ApiResponse.success("True", "type_2", response_data)
                    else:
                        return ApiResponse.response_data(
                            "Vehicle type ID not found", status.HTTP_404_NOT_FOUND
                        )

                else:
                    # Insert new vehicle type
                    created_at = timezone.now()

                    # Check for duplicate name
                    cursor.execute(
                        """
                        SELECT id FROM vehicle_type
                        WHERE LOWER(name) = LOWER(%s)
                        """,
                        [name],
                    )
                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f"Vehicle type '{name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        """
                        INSERT INTO vehicle_type (name, is_active, created_at, updated_at)
                        VALUES (%s, %s, %s, %s)
                        RETURNING id
                        """,
                        [
                            name,
                            is_active,
                            created_at,
                            updated_at,
                        ],
                    )
                    new_id = cursor.fetchone()[0]
                    log_msg = f"{username} created new vehicle type '{name}'"
                    user_activity_log(user_id, log_msg)
                    response_data = {
                        "status": "success",
                        "message": "Vehicle type created successfully",
                        "id": new_id,
                    }
                    return ApiResponse.created("True", "type_2", response_data)

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class EnergySource(APIView):
    def post(self, request):
        data = request.data

        id = data.get("id")
        name = data.get("name")
        unit = data.get("unit")
        cost_per_unit = data.get("cost_per_unit")
        currency = data.get("currency")
        is_active = data.get("is_active", True)
        is_renewable = data.get("is_renewable")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        # Handle cost_per_unit conversion (can be null)
        if cost_per_unit is not None and cost_per_unit != "":
            try:
                cost_per_unit = float(cost_per_unit)
            except (TypeError, ValueError):
                return ApiResponse.response_data(
                    "Invalid cost_per_unit value", status.HTTP_400_BAD_REQUEST
                )
        else:
            cost_per_unit = None

        # Validate required fields
        if not name:
            return ApiResponse.response_data(
                "Missing required field: name", status.HTTP_400_BAD_REQUEST
            )

        if not unit:
            return ApiResponse.response_data(
                "Missing required field: unit", status.HTTP_400_BAD_REQUEST
            )

        updated_at = timezone.now()

        try:
            with connection.cursor() as cursor:
                if id:
                    # Check for duplicate name (excluding current record)
                    cursor.execute(
                        """
                        SELECT id FROM energy_sources
                        WHERE LOWER(name) = LOWER(%s)
                        AND id != %s
                        """,
                        [name, id],
                    )
                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f"Energy source '{name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    # Get current energy source name for logging
                    cursor.execute(
                        "SELECT name FROM energy_sources WHERE id = %s",
                        [id],
                    )
                    result = cursor.fetchone()
                    if result:
                        old_name = result[0]
                        cursor.execute(
                            """
                            UPDATE energy_sources
                            SET name = %s,
                                unit = %s,
                                cost_per_unit = %s,
                                updated_at = %s,
                                currency=%s,
                                is_active=%s,
                                is_renewable=%s
                            WHERE id = %s
                            """,
                            [
                                name,
                                unit,
                                cost_per_unit,
                                updated_at,
                                currency,
                                is_active,
                                is_renewable,
                                id,
                            ],
                        )
                        log_msg = f"{username} updated energy source from '{old_name}' to '{name}'"
                        user_activity_log(user_id, log_msg)
                        response_data = {
                            "status": "success",
                            "message": "Energy source updated successfully",
                        }
                        return ApiResponse.success("True", "type_2", response_data)
                    else:
                        return ApiResponse.response_data(
                            "Energy source ID not found", status.HTTP_404_NOT_FOUND
                        )

                else:
                    # Insert new energy source
                    created_at = timezone.now()

                    # Check for duplicate name
                    cursor.execute(
                        """
                        SELECT id FROM energy_sources
                        WHERE LOWER(name) = LOWER(%s)
                        """,
                        [name],
                    )
                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f"Energy source '{name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        """
                        INSERT INTO energy_sources (name, unit, cost_per_unit,updated_at,currency,is_active,is_renewable)
                        VALUES (%s, %s, %s, %s,%s,%s,%s)
                        RETURNING id
                        """,
                        [
                            name,
                            unit,
                            cost_per_unit,
                            updated_at,
                            currency,
                            is_active,
                            is_renewable,
                        ],
                    )
                    new_id = cursor.fetchone()[0]
                    log_msg = f"{username} created new energy source '{name}'"
                    user_activity_log(user_id, log_msg)
                    response_data = {
                        "status": "success",
                        "message": "Energy source created successfully",
                        "id": new_id,
                    }
                    return ApiResponse.created("True", "type_2", response_data)

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class MTTRMTBFView(APIView):
    def post(self, request):
        data = request.data

        record_id = data.get("id")
        mttr = data.get("mttr")
        mtbf = data.get("mtbf")
        is_active = data.get("is_active", True)
        plant = data.get("plant")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        if not mttr or not mtbf or not plant:
            return ApiResponse.response_data(
                "Missing required fields (MTTR, MTBF, PLANT are required)",
                status.HTTP_400_BAD_REQUEST,
            )

        now = timezone.now()

        try:
            with connection.cursor() as cursor:

                if record_id:
                    cursor.execute(
                        """
                        SELECT m.id, p.plant_name
                        FROM mttr_mtbf_limits m
                        JOIN plant_mst p ON p.plant_id = m.plant
                        WHERE m.plant=%s
                        AND m.id != %s
                        """,
                        [plant, record_id],
                    )
                    duplicate = cursor.fetchone()

                    if duplicate:
                        _, plant_name = duplicate
                        return ApiResponse.response_data(
                            f"'{plant_name}' already has MTTR-MTBF limits",
                            status.HTTP_409_CONFLICT,
                        )

                    cursor.execute(
                        "SELECT mttr, mtbf, plant FROM mttr_mtbf_limits WHERE id=%s",
                        [record_id],
                    )
                    existing = cursor.fetchone()

                    if not existing:
                        return ApiResponse.response_data(
                            "Record ID not found", status.HTTP_404_NOT_FOUND
                        )

                    old_mttr, old_mtbf, old_plant = existing

                    cursor.execute(
                        """
                        UPDATE mttr_mtbf_limits
                        SET mttr=%s,
                            mtbf=%s,
                            plant=%s,
                            is_active=%s,
                            updated_at=%s
                        WHERE id=%s
                        """,
                        [mttr, mtbf, plant, is_active, now, record_id],
                    )

                    log_msg = (
                        f"{username} updated MTTR/MTBF record ID {record_id} "
                        f"from (mttr={old_mttr}, mtbf={old_mtbf}, plant={old_plant}) "
                        f"to (mttr={mttr}, mtbf={mtbf}, plant={plant})"
                    )
                    user_activity_log(user_id, log_msg)

                    return ApiResponse.success(
                        "True",
                        "type_2",
                        {"message": "MTTR-MTBF updated successfully"},
                    )

                else:
                    created_at = timezone.now()

                    cursor.execute(
                        """
                        SELECT m.id, p.plant_name 
                        FROM mttr_mtbf_limits m
                        JOIN plant_mst p ON p.plant_id = m.plant
                        WHERE m.plant=%s
                        """,
                        [plant],
                    )
                    duplicate = cursor.fetchone()

                    if duplicate:
                        _, plant_name = duplicate
                        return ApiResponse.response_data(
                            f"MTTR-MTBF limits for'{plant_name}' already exist",
                            status.HTTP_409_CONFLICT,
                        )

                    cursor.execute(
                        """
                        INSERT INTO mttr_mtbf_limits
                        (mttr, mtbf, plant, is_active, created_at, updated_at)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        RETURNING id
                        """,
                        [mttr, mtbf, plant, is_active, created_at, now],
                    )
                    new_id = cursor.fetchone()[0]

                    log_msg = (
                        f"{username} created MTTR/MTBF limits for plant {plant} "
                        f"(mttr={mttr}, mtbf={mtbf})"
                    )
                    user_activity_log(user_id, log_msg)

                    return ApiResponse.created(
                        "True",
                        "type_2",
                        {"message": "MTTR-MTBF created successfully", "id": new_id},
                    )

        except DatabaseError as e:
            return ApiResponse.exception_error("False", str(e))

        except Exception as e:
            return ApiResponse.exception_error("False", str(e))


class SubAssemblyView(APIView):
    def post(self, request):
        data = request.data

        sub_id = data.get("id")
        name = data.get("name")
        station_id = data.get("station_id")
        is_station = data.get("is_station", True)
        is_active = data.get("is_active", True)

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        if not name or not station_id:
            return ApiResponse.response_data("Name and Station are required", 400)

        try:
            with connection.cursor() as cursor:

                cursor.execute(
                    """
                    SELECT station_name, is_sub_assembly 
                    FROM station_mst 
                    WHERE id = %s
                    """,
                    [station_id],
                )
                station = cursor.fetchone()

                if not station:
                    return ApiResponse.response_data("Station not found", 404)

                station_name, sub_flag = station

                if not sub_flag:
                    return ApiResponse.response_data(
                        f"Station '{station_name}' does not allow sub assemblies", 400
                    )

                if sub_id:
                    cursor.execute(
                        """
                        SELECT id FROM sub_assembly_mst 
                        WHERE LOWER(name) = LOWER(%s)
                        AND station = %s
                        AND id != %s
                        """,
                        [name, station_id, sub_id],
                    )
                    duplicate = cursor.fetchone()
                    if duplicate:
                        return ApiResponse.response_data(
                            f"Sub assembly '{name}' already exists under this station",
                            409,
                        )

                    cursor.execute(
                        """
                        UPDATE sub_assembly_mst
                        SET name=%s, station=%s, is_active=%s,is_station=%s, updated_at=NOW()
                        WHERE id=%s
                        """,
                        [name, station_id, is_active, is_station, sub_id],
                    )

                    user_activity_log(
                        user_id, f"{username} updated sub assembly '{name}'"
                    )

                    return ApiResponse.success(
                        "True",
                        "type_2",
                        {"message": "Sub Assembly updated successfully"},
                    )

                else:
                    cursor.execute(
                        """
                        SELECT id FROM sub_assembly_mst 
                        WHERE LOWER(name) = LOWER(%s)
                        AND station = %s
                        """,
                        [name, station_id],
                    )
                    duplicate = cursor.fetchone()

                    if duplicate:
                        return ApiResponse.response_data(
                            f"Sub assembly '{name}' already exists for this station",
                            409,
                        )

                    cursor.execute(
                        """
                        INSERT INTO sub_assembly_mst (name, station, is_active, is_station, created_at, updated_at)
                        VALUES (%s, %s, %s, %s, NOW(), NOW())
                        RETURNING id
                        """,
                        [name, station_id, is_active, is_station],
                    )

                    new_id = cursor.fetchone()[0]

                    user_activity_log(
                        user_id, f"{username} created sub assembly '{name}'"
                    )

                    return ApiResponse.created(
                        "True",
                        "type_2",
                        {"message": "Sub Assembly created successfully", "id": new_id},
                    )

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class Subassemblystation(APIView):
    def post(self, request):
        data = request.data

        sub_station_id = data.get("id")
        name = data.get("name")
        sub_assembly_id = data.get("sub_assembly_id")
        is_active = data.get("is_active", True)

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        if not name or not sub_assembly_id:
            return ApiResponse.response_data(
                "Station name and Sub Assembly are required", 400
            )

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT name, is_station 
                    FROM sub_assembly_mst 
                    WHERE id = %s
                """,
                    [sub_assembly_id],
                )

                row = cursor.fetchone()

                if not row:
                    return ApiResponse.response_data("Sub Assembly not found", 404)

                sub_assembly_name, is_station = row

                if not is_station:
                    return ApiResponse.response_data(
                        f"Sub Assembly '{sub_assembly_name}' does not allow stations",
                        400,
                    )
                if sub_station_id:

                    cursor.execute(
                        """
                        SELECT id FROM sub_assembly_station
                        WHERE LOWER(name) = LOWER(%s)
                        AND sub_assembly_id = %s 
                        AND id != %s
                    """,
                        [name, sub_assembly_id, sub_station_id],
                    )

                    duplicate = cursor.fetchone()
                    if duplicate:
                        return ApiResponse.response_data(
                            f"Station '{name}' already exists under this Sub Assembly",
                            409,
                        )

                    cursor.execute(
                        """
                        UPDATE sub_assembly_station
                        SET name = %s,
                            sub_assembly_id = %s,
                            is_active = %s,
                            updated_at = NOW()
                        WHERE id = %s
                    """,
                        [name, sub_assembly_id, is_active, sub_station_id],
                    )

                    user_activity_log(user_id, f"{username} updated station '{name}'")

                    return ApiResponse.success(
                        "True", "type_2", {"message": "Station updated successfully"}
                    )
                cursor.execute(
                    """
                    SELECT id FROM sub_assembly_station
                    WHERE LOWER(name) = LOWER(%s)
                    AND sub_assembly_id = %s
                """,
                    [name, sub_assembly_id],
                )

                duplicate = cursor.fetchone()
                if duplicate:
                    return ApiResponse.response_data(
                        f"Station '{name}' already exists for this Sub Assembly", 409
                    )

                cursor.execute(
                    """
                    INSERT INTO sub_assembly_station 
                    (name, sub_assembly_id, is_active, created_at, updated_at)
                    VALUES (%s, %s, %s, NOW(), NOW())
                    RETURNING id
                """,
                    [name, sub_assembly_id, is_active],
                )

                new_id = cursor.fetchone()[0]

                user_activity_log(user_id, f"{username} created station '{name}'")

                return ApiResponse.created(
                    "True",
                    "type_2",
                    {"message": "Station created successfully", "id": new_id},
                )

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class VehicleModelView(APIView):
    def post(self, request):
        data = request.data

        vehicle_model_id = data.get("vehicle_model_id")
        name = data.get("name")
        is_active = data.get("is_active")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        # Handle is_active conversion
        if isinstance(is_active, str):
            if is_active.strip() == "":
                is_active = True
            else:
                is_active = is_active.lower() in ["true", "1", "t", "yes"]
        elif is_active in [None]:
            is_active = True

        if not name:
            return ApiResponse.response_data(
                "Missing required field: name", status.HTTP_400_BAD_REQUEST
            )

        updated_at = timezone.now()

        try:
            with connection.cursor() as cursor:
                if vehicle_model_id:
                    cursor.execute(
                        """
                        SELECT id FROM vehicle_model
                        WHERE LOWER(name)=LOWER(%s)
                        AND id!=%s
                        """,
                        [name, vehicle_model_id],
                    )
                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f"vehicle model '{name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )
                    cursor.execute(
                        "SELECT name FROM vehicle_model WHERE id=%s",
                        [vehicle_model_id],
                    )
                    result = cursor.fetchone()
                    if result:
                        old_name = result[0]
                        cursor.execute(
                            """
                            UPDATE vehicle_model SET name=%s,
                            is_active=%s,
                            updated_at=%s
                            WHERE id=%s
                            """,
                            [
                                name,
                                is_active,
                                updated_at,
                                vehicle_model_id,
                            ],
                        )
                        log_msg = f"{username} updated vehicle model from '{old_name}' to '{name}'"
                        user_activity_log(user_id, log_msg)
                        response_data = {
                            "status": "success",
                            "message": "Vehicle model updated successfully",
                        }
                        return ApiResponse.success("True", "type_2", response_data)
                    else:
                        return ApiResponse.response_data(
                            "Vehicle model ID not found", status.HTTP_404_NOT_FOUND
                        )
                else:
                    created_at = timezone.now()
                    cursor.execute(
                        """
                         SELECT id FROM vehicle_model
                         WHERE LOWER(name)=LOWER(%s)
                         """,
                        [name],
                    )
                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f"Vehicle model '{name}' already exists"
                        return ApiResponse.response_data(
                            message, status.HTTP_409_CONFLICT
                        )

                    cursor.execute(
                        """INSERT INTO vehicle_model(name,is_active,created_at,updated_at)
                           VALUES(%s,%s,%s,%s)
                           RETURNING id
                           """,
                        [
                            name,
                            is_active,
                            created_at,
                            updated_at,
                        ],
                    )
                    new_id = cursor.fetchone()[0]
                    log_msg = f"{username} created new vehicle type '{name}'"
                    user_activity_log(user_id, log_msg)
                    response_data = {
                        "status": "success",
                        "message": "Vehicle model created successfully",
                        "id": new_id,
                    }
                    return ApiResponse.created("True", "type_2", response_data)

        except DatabaseError as e:
            return ApiResponse.exception_error("false", str(e))

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))
