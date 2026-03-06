from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class ResponseBase(BaseModel):
    """统一响应格式"""
    code: int = 200
    message: str = "success"
    data: Optional[dict] = None


class PaginationParams(BaseModel):
    """分页参数"""
    page: int = 1
    page_size: int = 20
    
    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class PaginationResponse(BaseModel):
    """分页响应"""
    total: int
    page: int
    page_size: int
    items: list
