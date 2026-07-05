from fastapi import FastAPI, status, HTTPException, Request
from datetime import datetime
import model_schema
import hp_fn

app = FastAPI(title="IT Asset Management System")

# DỮ LIỆU MẪU BAN ĐẦU
assets = [
    {"id": 1, "serial_number": "SN-MAC-01", "model": "MacBook Pro M3", "stock_available": 5, "status": "READY"},
    {"id": 2, "serial_number": "SN-DELL-02", "model": "Dell UltraSharp 27", "stock_available": 10, "status": "READY"},
    {"id": 3, "serial_number": "SN-THINK-03", "model": "ThinkPad X1 Carbon", "stock_available": 0, "status": "REPAIRING"}
]

allocations = [
    {
        "id": 1,
        "asset_id": 1,
        "employee_email": "dev.nguyen@company.com",
        "allocated_quantity": 1,
        "start_date": "2026-07-01",
        "duration_months": 12
    }
]

# ==================== TRẠM XỬ LÝ LỖI GLOBAL ====================
@app.exception_handler(HTTPException)
def http_exception_handler(req: Request, exc: HTTPException):
    return model_schema.create_fail_response(
        req=req, status_code=exc.status_code, message="Thất bại", error=exc.detail
    )

@app.exception_handler(Exception)
def exception_handler(req: Request, exc: Exception):
    return model_schema.create_fail_response(
        req=req, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, message="Hệ thống gặp sự cố", error=str(exc)
    )

# ==================== API PHÂN HỆ: QUẢN LÝ TÀI SẢN (ASSETS) ====================
@app.get("/assets", tags=["QUẢN LÝ TÀI SẢN"])
def get_assets(req: Request, keyword: str | None = None, status: model_schema.AssetStatusEnum | None = None, min_stock: int | None = None):
    results = list(assets)
    if keyword:
        kw = keyword.lower()
        results = [a for a in results if kw in a["model"].lower() or kw in a["serial_number"].lower()]
    if status:
        results = [a for a in results if status == a["status"]]
    if min_stock is not None:
        results = [a for a in results if a["stock_available"] >= min_stock]
        
    return model_schema.create_success_response(
        req=req, status_code=200, message="Lấy danh mục tài sản thành công", data=results
    )

@app.get("/assets/{asset_id}", tags=["QUẢN LÝ TÀI SẢN"])
def get_asset_detail(req: Request, asset_id: int):
    target = next((a for a in assets if a["id"] == asset_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Asset not found")
    return model_schema.create_success_response(
        req=req, status_code=200, message="Lấy chi tiết tài sản thành công", data=target
    )

@app.post("/assets", tags=["QUẢN LÝ TÀI SẢN"], status_code=status.HTTP_201_CREATED)
def declare_new_asset(req: Request, asset_req: model_schema.AssetSchema):
    if hp_fn.is_duplicate_serial(assets, asset_req.serial_number):
        raise HTTPException(status_code=409, detail="Mã serial_number này đã tồn tại trên hệ thống")

    new_item = {
        "id": len(assets) + 1,
        "serial_number": asset_req.serial_number.upper().strip(),
        "model": asset_req.model.title().strip(),
        "stock_available": asset_req.stock_available,
        "status": asset_req.status.upper()
    }
    assets.append(new_item)
    return model_schema.create_success_response(
        req=req, status_code=201, message="Khai báo tài sản mới thành công", data=new_item
    )

@app.put("/assets/{asset_id}", tags=["QUẢN LÝ TÀI SẢN"])
def update_asset(req: Request, asset_id: int, asset_req: model_schema.AssetSchema):
    target = next((a for a in assets if a["id"] == asset_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Asset not found")

    if hp_fn.is_duplicate_serial(assets, asset_req.serial_number) and target["serial_number"] != asset_req.serial_number.upper().strip():
        raise HTTPException(status_code=409, detail="Mã serial_number bị trùng với thiết bị khác")

    target.update(asset_req.model_dump(mode="json"))
    return model_schema.create_success_response(
        req=req, status_code=200, message="Cập nhật cấu hình tài sản thành công", data=target
    )

@app.delete("/assets/{asset_id}", tags=["QUẢN LÝ TÀI SẢN"])
def delete_asset(req: Request, asset_id: int):
    target = next((a for a in assets if a["id"] == asset_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Asset not found")
    assets.remove(target)
    return model_schema.create_success_response(
        req=req, status_code=200, message="Xóa tài sản khỏi hệ thống thành công", data=target
    )

# ==================== API PHÂN HỆ: CẤP PHÁT THIẾT BỊ (ALLOCATIONS) ====================
@app.get("/allocations", tags=["CẤP PHÁT THIẾT BỊ"])
def get_allocations_history(req: Request):
    return model_schema.create_success_response(
        req=req, status_code=200, message="Lấy lịch sử cấp phát thành công", data=allocations
    )

@app.post("/allocations", tags=["CẤP PHÁT THIẾT BỊ"])
def register_new_allocation(req: Request, alloc_req: model_schema.AllocationSchema):
    # 1. Kiểm tra sự tồn tại của Asset ID
    target_asset = next((a for a in assets if a["id"] == int(alloc_req.asset_id)), None)
    if not target_asset:
        raise HTTPException(status_code=404, detail="Mã asset_id cấp phát không tồn tại trong kho")

    # 2. Ràng buộc trạng thái kho phải là READY
    if target_asset["status"] != "READY":
        raise HTTPException(status_code=400, detail="Thiết bị được chỉ định hiện không ở trạng thái READY để bàn giao")

    # 3. Ràng buộc số lượng tồn kho khả dụng
    if alloc_req.allocated_quantity > target_asset["stock_available"]:
        raise HTTPException(status_code=400, detail="Số lượng yêu cầu vượt quá số lượng tồn kho khả dụng thực tế")

    # Nghiệp vụ trừ kho khi cấp phát thành công
    target_asset["stock_available"] -= alloc_req.allocated_quantity
    
    # Nếu hết hàng trong kho thì tự động cập nhật trạng thái
    if target_asset["stock_available"] == 0:
        target_asset["status"] = "ALLOCATED"

    new_alloc = alloc_req.model_dump(mode="json")
    new_alloc["id"] = len(allocations) + 1
    allocations.append(new_alloc)

    return model_schema.create_success_response(
        req=req, status_code=200, message="Đăng ký cấp phát thiết bị thành công", data=new_alloc
    )