from rest_framework.response import Response
from rest_framework import status
import traceback

# Common response handler ::
class ApiResponse:
    """Utility class for consistent API responses."""
    @staticmethod
    def success(message,sucess_type,data=None):
        """Return a success response."""
        if sucess_type == 'type_1':
            response_data = {
                "status_code": 200,
                "message": message,
                "data": data
            }
            return Response(response_data, status=status.HTTP_200_OK)
        else:
            return Response(data, status=status.HTTP_200_OK)
 
    @staticmethod
    def validation_error(status_msg, msg):
        """Return a validation error response."""
        return Response(
            {'status_code':400,'status': status_msg, 'error': msg},
            status=status.HTTP_400_BAD_REQUEST
        )
        
    @staticmethod
    def not_found_error(status_msg, msg):
        """Return a validation error response."""
        return Response(
            {'status_code':404,'status': status_msg, 'error': msg},
            status=status.HTTP_404_NOT_FOUND
        )

    @staticmethod
    def exception_error(status_msg, msg):
        """Return an exception response with traceback for debugging."""
        return Response(
            {'status_code':500,'status': status_msg, 'error': msg,'traceback': traceback.format_exc()},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
    @staticmethod
    def authentication_error(status_msg, msg):
        """Return an authentication response."""
        return Response(
        {'status_code':401,'status': status_msg, 'error': msg },
        status=status.HTTP_401_UNAUTHORIZED)
        
    @staticmethod
    def conflict_error(status_msg, msg):
        """Return a conflict response."""
        return Response(
            {'status_code': 409, 'status': status_msg, 'error': msg},
            status=status.HTTP_409_CONFLICT
        )
        
    @staticmethod
    def forbidden_error(status_msg, msg):
        """Return a forbidden (403) response."""
        return Response(
            {'status_code': 403, 'status': status_msg, 'error': msg},
            status=status.HTTP_403_FORBIDDEN
        )

    @staticmethod
    def created(status_msg,sucess_type,data=None):
        """Return a created (201) response."""
        if sucess_type == "type_1":
            return Response(
                {"status_code": 201, "status": status_msg, "data": data},
                status=status.HTTP_201_CREATED,
            )
        else:
            return Response(data, status=status.HTTP_200_OK)

    @staticmethod
    def deleted(status_msg):
        """Return a 204 No Content response."""
        # Usually 204 No Content responses have no body, but you can send a message if you want
        return Response({'status_code': 204, 'status': status_msg}, status=status.HTTP_204_NO_CONTENT)
    
    @staticmethod
    def response_data(msg,status_code):
        """Return a dynamic response based on status_code."""
        return Response(
            {"message": msg, "status_code": status_code},
            status=status_code,
        )