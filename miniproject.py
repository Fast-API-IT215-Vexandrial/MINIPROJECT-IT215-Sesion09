from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime

app = FastAPI(title="Team Task Manager API")

# -----------------------------------------------------------------------------
# 1. MÔ PHỎNG DATABASE TRÊN BỘ NHỚ (In-memory Database)
# -----------------------------------------------------------------------------
tasks_db = [
    {
        "id": 1, 
        "title": "Thiet ke database Shop AI", 
        "description": "Xay dung bang va toi uu index", 
        "assignee": "QuyDev", 
        "priority": 1, 
        "status": "todo",
        "created_at": "2026-07-01T09:00:00Z"
    },
    {
        "id": 2, 
        "title": "Code bo API Authen", 
        "description": "Trien khai filter verify JWT token", 
        "assignee": "FixerQ", 
        "priority": 2, 
        "status": "done",
        "created_at": "2026-07-01T10:00:00Z"
    }
]

# -----------------------------------------------------------------------------
# 2. PYDANTIC SCHEMAS (Lá chắn Validation tại Gateway)
# -----------------------------------------------------------------------------
class TaskCreateSchema(BaseModel):
    title: str = Field(..., min_length=3, max_length=100)
    description: str = Field(..., min_length=1)  # Bắt buộc nhập, không chuỗi rỗng
    assignee: str = Field(..., min_length=1)      # Bắt buộc nhập, xóa khoảng trắng qua strip ở logic nếu cần
    priority: int = Field(..., ge=1, le=5)

    class Config:
        # Tự động loại bỏ khoảng trắng thừa ở hai đầu chuỗi
        str_strip_whitespace = True

class TaskStatusUpdateSchema(BaseModel):
    status: str = Field(..., min_length=1)

    class Config:
        str_strip_whitespace = True

# -----------------------------------------------------------------------------
# 3. HÀM TIỆN ÍCH TRỢ GIÚP (Helper Functions)
# -----------------------------------------------------------------------------
def get_iso_timestamp() -> str:
    """Sinh thời gian hiện tại theo chuẩn ISO 8601 kết thúc bằng chữ Z."""
    return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")

def create_unified_envelope(status_code: int, message: str, data: Any = None, error: Optional[str] = None, path: str = "") -> JSONResponse:
    """Đóng gói dữ liệu đầu ra theo đúng quy chuẩn Unified Envelope JSON 6 trường."""
    envelope = {
        "statusCode": status_code,
        "message": message,
        "data": data,
        "error": error,
        "timestamp": get_iso_timestamp(),
        "path": path
    }
    return JSONResponse(status_code=status_code, content=envelope)

# -----------------------------------------------------------------------------
# 4. BẪY LỖI TẬP TRUNG (Global Exception Handlers)
# -----------------------------------------------------------------------------
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Bẫy lỗi dữ liệu đầu vào không hợp lệ từ Pydantic (HTTP 422)."""
    return create_unified_envelope(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        message="Lỗi: Dữ liệu đầu vào không hợp lệ hoặc sai định dạng quy định!",
        error="ERR-VAL-422: Validation error at Request Body fields constraint layout.",
        path=request.url.path
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Bẫy toàn bộ các lỗi phát sinh bất ngờ hệ thống (HTTP 500), chống lộ Stack Trace."""
    return create_unified_envelope(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        message="Lỗi hệ thống nghiêm trọng! Vui lòng liên hệ bộ phận kỹ thuật.",
        error=f"ERR-SYS-500: Internal Server Error. Detail: {str(exc)}",
        path=request.url.path
    )

# -----------------------------------------------------------------------------
# 5. NGHIỆP VỤ NỘI BỘ (Hàm tính toán thuần túy có giá trị return Tuple)
# -----------------------------------------------------------------------------
def calculate_team_metrics() -> tuple[int, int, float]:
    """
    Duyệt qua database, tính toán số liệu hiệu suất.
    Trả về bộ Tuple chứa đúng 3 giá trị: (tổng_số_việc, số_việc_hoàn_thành, tỷ_lệ_%).
    """
    total_tasks = len(tasks_db)
    if total_tasks == 0:
        return (0, 0, 0.0)
    
    completed_tasks = sum(1 for task in tasks_db if task["status"] == "done")
    completion_rate_percentage = round((completed_tasks / total_tasks) * 100, 1)
    
    return (total_tasks, completed_tasks, completion_rate_percentage)

# -----------------------------------------------------------------------------
# 6. CÁC API ENDPOINTS
# -----------------------------------------------------------------------------

@app.get("/tasks")
async def get_all_tasks(request: Request, status: Optional[str] = None):
    """Chức năng 1: Xem danh sách công việc hiện có (Hỗ trợ bộ lọc status)."""
    filtered_tasks = tasks_db
    if status:
        filtered_tasks = [task for task in tasks_db if task["status"] == status.strip()]
        
    return create_unified_envelope(
        status_code=status.HTTP_200_OK,
        message="Lấy danh sách công việc thành công!",
        data=filtered_tasks,
        path=request.url.path
    )

@app.post("/tasks")
async def create_task(request: Request, task_in: TaskCreateSchema):
    """Chức năng 2: Tạo mới công việc nhóm (Tự động tăng ID, check trùng tiêu đề)."""
    # Kiểm tra trùng tiêu đề
    for task in tasks_db:
        if task["title"].strip().lower() == task_in.title.strip().lower():
            return create_unified_envelope(
                status_code=status.HTTP_400_BAD_REQUEST,
                message="Lỗi: Tiêu đề công việc này đã tồn tại trong nhóm!",
                error="ERR-TASK-01: Task conflict: Title field duplicates an existing record.",
                path=request.url.path
            )
            
    # Tự động tăng ID
    max_id = max([task["id"] for task in tasks_db]) if tasks_db else 0
    new_id = max_id + 1
    
    # Khởi tạo bản ghi mới
    new_task = {
        "id": new_id,
        "title": task_in.title,
        "description": task_in.description,
        "assignee": task_in.assignee,
        "priority": task_in.priority,
        "status": "todo",  # Mặc định ban đầu
        "created_at": get_iso_timestamp()  # Tự động sinh thời gian
    }
    
    tasks_db.append(new_task)
    
    return create_unified_envelope(
        status_code=status.HTTP_201_CREATED,
        message="Khởi tạo công việc mới thành công!",
        data=new_task,
        path=request.url.path
    )

@app.put("/tasks/{task_id}")
async def update_task_status(request: Request, task_id: int, status_in: TaskStatusUpdateSchema):
    """Chức năng 3: Cập nhật trạng thái tiến độ công việc."""
    target_task = None
    for task in tasks_db:
        if task["id"] == task_id:
            target_task = task
            break
            
    # Lỗi 1: Không tìm thấy ID
    if not target_task:
        return create_unified_envelope(
            status_code=status.HTTP_404_NOT_FOUND,
            message=f"Lỗi: Không tìm thấy công việc có mã ID {task_id}!",
            error="ERR-TASK-03: Task not found with the provided identifier.",
            path=request.url.path
        )
        
    # Lỗi 2: Công việc đã 'done' trước đó thì không cho lùi/đổi trạng thái
    if target_task["status"] == "done":
        return create_unified_envelope(
            status_code=status.HTTP_400_BAD_REQUEST,
            message="Lỗi: Công việc đã hoàn thành (done), không thể cập nhật trạng thái mới!",
            error="ERR-TASK-04: Operation rejected. Cannot roll back or change status once completed.",
            path=request.url.path
        )
        
    # Cập nhật trạng thái mới
    target_task["status"] = status_in.status
    
    return create_unified_envelope(
        status_code=status.HTTP_200_OK,
        message="Cập nhật tiến độ công việc thành công!",
        data=target_task,
        path=request.url.path
    )

@app.get("/tasks/analytics/dashboard")
async def get_dashboard_analytics(request: Request):
    """Chức năng 4: Thống kê hiệu suất và Phân bổ tài nguyên thông qua Tuple nghiệp vụ."""
    # Gọi hàm tính toán nghiệp vụ nội bộ nhận về Tuple 3 phần tử
    total_tasks, completed_tasks, completion_rate_percentage = calculate_team_metrics()
    
    dashboard_data = {
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "completion_rate_percentage": completion_rate_percentage
    }
    
    return create_unified_envelope(
        status_code=status.HTTP_200_OK,
        message="Lấy số liệu thống kê hiệu suất nhóm thành công!",
        data=dashboard_data,
        path=request.url.path
    )