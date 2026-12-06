"""
Base Repository - Class cơ sở cho tất cả repositories
Kết nối với database và cung cấp các method CRUD cơ bản
"""
import pyodbc
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

from server.database.db import get_connection


class BaseRepository:
    """
    Base class cho tất cả repositories
    Cung cấp các method CRUD cơ bản
    """
    
    # Override these in subclasses
    table_name: str = ""
    primary_key: str = "id"
    
    def __init__(self):
        self._connection = None
    
    def _get_connection(self) -> pyodbc.Connection:
        """Lấy kết nối database"""
        if self._connection is None or self._connection.closed:
            self._connection = get_connection()
        return self._connection
    
    def _close_connection(self) -> None:
        """Đóng kết nối database"""
        if self._connection and not self._connection.closed:
            self._connection.close()
            self._connection = None
    
    def _execute_query(self, query: str, params: Tuple = None) -> List[Dict[str, Any]]:
        """
        Thực thi câu truy vấn SELECT
        Trả về list các dictionary
        """
        conn = self._get_connection()
        if not conn:
            return []
        
        try:
            cursor = conn.cursor()
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            # Get column names
            columns = [column[0] for column in cursor.description]
            
            # Fetch all rows and convert to list of dicts
            rows = cursor.fetchall()
            results = []
            for row in rows:
                row_dict = {}
                for i, column in enumerate(columns):
                    value = row[i]
                    # Convert datetime objects to string for JSON serialization
                    if isinstance(value, datetime):
                        value = value.isoformat()
                    row_dict[column] = value
                results.append(row_dict)
            
            cursor.close()
            return results
        
        except pyodbc.Error as e:
            print(f"❌ Query error: {e}")
            return []
        except Exception as e:
            print(f"❌ Error: {e}")
            return []
    
    def _execute_scalar(self, query: str, params: Tuple = None) -> Any:
        """
        Thực thi câu truy vấn SELECT và trả về một giá trị
        """
        conn = self._get_connection()
        if not conn:
            return None
        
        try:
            cursor = conn.cursor()
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            result = cursor.fetchone()
            cursor.close()
            
            if result:
                return result[0]
            return None
        
        except Exception as e:
            print(f"❌ Scalar error: {e}")
            return None
    
    def _execute_non_query(self, query: str, params: Tuple = None) -> bool:
        """
        Thực thi câu truy vấn INSERT, UPDATE, DELETE
        Trả về True nếu thành công
        """
        conn = self._get_connection()
        if not conn:
            return False
        
        try:
            cursor = conn.cursor()
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            conn.commit()
            cursor.close()
            return True
        
        except pyodbc.Error as e:
            print(f"❌ Non-query error: {e}")
            if conn:
                conn.rollback()
            return False
        except Exception as e:
            print(f"❌ Error: {e}")
            if conn:
                conn.rollback()
            return False
    
    def _execute_insert_with_id(self, query: str, params: Tuple = None) -> Optional[int]:
        """
        Thực thi INSERT và trả về ID vừa được tạo
        Sử dụng OUTPUT INSERTED.{primary_key}
        """
        conn = self._get_connection()
        if not conn:
            return None
        
        try:
            cursor = conn.cursor()
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            # Get the inserted ID. Some SQL Server ODBC drivers expose
            # ``INSERT; SELECT SCOPE_IDENTITY()`` as multiple result sets:
            # the first one is not queryable, the next one contains the id.
            row = None
            while True:
                try:
                    row = cursor.fetchone()
                    if row:
                        break
                except pyodbc.ProgrammingError as e:
                    if "No results" not in str(e):
                        raise

                try:
                    if not cursor.nextset():
                        break
                except pyodbc.Error:
                    break

            conn.commit()
            cursor.close()
            
            if row:
                value = row[0]
                try:
                    return int(value)
                except (TypeError, ValueError):
                    return value
            return None
        
        except pyodbc.Error as e:
            print(f"❌ Insert error: {e}")
            if conn:
                conn.rollback()
            return None
        except Exception as e:
            print(f"❌ Error: {e}")
            if conn:
                conn.rollback()
            return None
    
    def get_by_id(self, id: int) -> Optional[Dict[str, Any]]:
        """Lấy bản ghi theo ID"""
        if not self.table_name:
            raise NotImplementedError("table_name not defined")
        
        query = f"SELECT * FROM {self.table_name} WHERE {self.primary_key} = ?"
        results = self._execute_query(query, (id,))
        
        if results:
            return results[0]
        return None
    
    def get_all(self) -> List[Dict[str, Any]]:
        """Lấy tất cả bản ghi"""
        if not self.table_name:
            raise NotImplementedError("table_name not defined")
        
        query = f"SELECT * FROM {self.table_name} ORDER BY {self.primary_key}"
        return self._execute_query(query)
    
    def count(self) -> int:
        """Đếm số bản ghi"""
        if not self.table_name:
            raise NotImplementedError("table_name not defined")
        
        query = f"SELECT COUNT(*) FROM {self.table_name}"
        result = self._execute_scalar(query)
        return result or 0
    
    def exists(self, id: int) -> bool:
        """Kiểm tra bản ghi có tồn tại không"""
        if not self.table_name:
            raise NotImplementedError("table_name not defined")
        
        query = f"SELECT 1 FROM {self.table_name} WHERE {self.primary_key} = ?"
        result = self._execute_scalar(query, (id,))
        return result is not None
    
    def delete(self, id: int) -> bool:
        """Xóa bản ghi theo ID"""
        if not self.table_name:
            raise NotImplementedError("table_name not defined")
        
        query = f"DELETE FROM {self.table_name} WHERE {self.primary_key} = ?"
        return self._execute_non_query(query, (id,))
    
    def close(self) -> None:
        """Đóng kết nối"""
        self._close_connection()
    
    def __enter__(self):
        """Hỗ trợ context manager"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Hỗ trợ context manager"""
        self.close()
