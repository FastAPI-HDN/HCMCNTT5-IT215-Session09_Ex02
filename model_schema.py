import re
from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from enum import Enum
from datetime import date, datetime, timezone
from typing import Any

# ==== HỘP CHỨA RESPONSE CHUẨN HOÁ ====
class StandardResponse(BaseModel):
    status_code: int
    message: str
    data: Any | None = None
    error: Any | None = None
    timestamp: str
    path: str

def create_success_response(req: Request, status_code: int, message: str, data: Any):
    current_time = datetime.now(timezone.utc).isoformat()
    return JSONResponse(
        status_code=status_code,
        content=StandardResponse(
            status_code=status_code,
            message=message,
            data=data,
            timestamp=current_time,
            path=req.url.path
        ).model_dump()
    )

def create_fail_response(req: Request, status_code: int, message: str, error: Any):
    current_time = datetime.now(timezone.utc).isoformat()
    return JSONResponse(
        status_code=status_code,
        content=StandardResponse(
            status_code=status_code,
            message=message,
            error=error,
            timestamp=current_time,
            path=req.url.path
        ).model_dump()
    )

# ==== ENUMS ====
class AssetStatusEnum(str, Enum):
    READY = "READY"
    ALLOCATED = "ALLOCATED"
    REPAIRING = "REPAIRING"
    SCRAPPED = "SCRAPPED"

# ==== ASSET SCHEMAS ====
class AssetSchema(BaseModel):
    serial_number: str = Field(min_length=1, description="Mã Serial thiết bị duy nhất")
    model: str = Field(min_length=2, max_length=255, description="Tên model thiết bị")
    stock_available: int = Field(ge=0, description="Số lượng tồn kho khả dụng")
    status: AssetStatusEnum = Field(description="Trạng thái thiết bị")

    @field_validator("serial_number", "model")
    @classmethod
    def valid_strip(cls, value: str, info) -> str:
        strip_value = value.strip()
        if not strip_value:
            raise ValueError(f"{info.field_name} không được để trống dữ liệu")
        return strip_value

# ==== ALLOCATION SCHEMAS ====
class AllocationSchema(BaseModel):
    asset_id: int = Field(gt=0, description="ID tài sản hợp lệ")
    employee_email: str = Field(description="Email nhân sự nhận bàn giao")
    allocated_quantity: int = Field(gt=0, description="Số lượng mượn lớn hơn 0")
    start_date: date = Field(description="Ngày bắt đầu cấp phát")
    duration_months: int = Field(ge=1, le=12, description="Thời gian mượn từ 1 đến 12 tháng")

    @field_validator("employee_email")
    @classmethod
    def validate_email_regex(cls, value: str) -> str:
        email_clean = value.strip()
        # Biểu thức chính quy (Regex) kiểm tra cấu trúc email chuẩn công nghiệp
        regex_pattern = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        if not re.match(regex_pattern, email_clean):
            raise ValueError("Định dạng email không hợp lệ")
        return email_clean