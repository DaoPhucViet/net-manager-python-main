"""
Base Model - Class cơ sở cho tất cả entities
"""
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Optional, Dict, Any


@dataclass
class BaseModel:
    """Base class cho tất cả models"""
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert model sang dictionary"""
        result = {}
        for key, value in asdict(self).items():
            if isinstance(value, datetime):
                result[key] = value.isoformat() if value else None
            else:
                result[key] = value
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'BaseModel':
        """Tạo model từ dictionary"""
        if not data:
            return None
        
        # Filter only fields that exist in the class
        valid_fields = {f.name for f in cls.__dataclass_fields__.values()}
        filtered_data = {k: v for k, v in data.items() if k in valid_fields}
        
        # Convert datetime strings back to datetime objects
        for field_name, field_type in cls.__annotations__.items():
            if field_name in filtered_data:
                value = filtered_data[field_name]
                if isinstance(value, str) and 'datetime' in str(field_type).lower():
                    try:
                        filtered_data[field_name] = datetime.fromisoformat(value)
                    except (ValueError, TypeError):
                        pass
        
        return cls(**filtered_data)
    
    def to_json(self) -> str:
        """Convert model sang JSON string"""
        import json
        return json.dumps(self.to_dict(), ensure_ascii=False)
    
    @classmethod
    def from_json(cls, json_str: str) -> Optional['BaseModel']:
        """Tạo model từ JSON string"""
        import json
        try:
            data = json.loads(json_str)
            return cls.from_dict(data)
        except (json.JSONDecodeError, TypeError):
            return None
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}: {self.to_dict()}>"
