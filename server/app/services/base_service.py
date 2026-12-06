"""
Base Service - Base class cho tất cả services
"""
from typing import Optional, Dict, Any


class BaseService:
    """Base class cho tất cả services"""
    
    def __init__(self):
        self._repositories = {}
    
    def _get_repository(self, repo_class):
        """Lazy load repository"""
        repo_name = repo_class.__name__
        if repo_name not in self._repositories:
            self._repositories[repo_name] = repo_class()
        return self._repositories[repo_name]
    
    def _success_response(self, data: Any = None, message: str = None) -> Dict[str, Any]:
        """Tạo response thành công"""
        response = {"status": "success"}
        if data is not None:
            response["data"] = data
        if message:
            response["message"] = message
        return response
    
    def _error_response(self, message: str, error_code: str = None) -> Dict[str, Any]:
        """Tạo response lỗi"""
        response = {"status": "error", "message": message}
        if error_code:
            response["error_code"] = error_code
        return response
    
    def _validation_error(self, message: str, field: str = None) -> Dict[str, Any]:
        """Tạo response validation error"""
        response = {"status": "error", "message": message, "type": "validation"}
        if field:
            response["field"] = field
        return response
