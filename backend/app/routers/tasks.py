from fastapi import APIRouter, Depends, Response

from app.dependencies import get_report_service, get_task_service
from app.schemas import PostTask
from app.services.report_service import ReportService
from app.services.task_service import TaskService

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.post("")
async def create_task(task: PostTask, service: TaskService = Depends(get_task_service)):
    return await service.create_task(task)


@router.get("")
async def list_tasks(limit: int = None, service: TaskService = Depends(get_task_service)):
    return await service.list_tasks(limit)


@router.get("/{task_id}")
async def get_task(task_id: str, service: TaskService = Depends(get_task_service)):
    return await service.get_task(task_id)


@router.delete("/{task_id}")
async def delete_task(task_id: str, service: TaskService = Depends(get_task_service)):
    await service.delete_task(task_id)
    return {"status": "deleted", "id": task_id}


@router.post("/{task_id}/cancel")
async def cancel_task(task_id: str, service: TaskService = Depends(get_task_service)):
    return await service.cancel_task(task_id)


@router.post("/{task_id}/report/generate")
async def generate_task_report(task_id: str, service: ReportService = Depends(get_report_service)):
    return await service.generate_and_store(task_id)


@router.get("/{task_id}/report")
async def get_task_report(task_id: str, service: ReportService = Depends(get_report_service)):
    pdf_bytes = await service.get_report_pdf(task_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="raport_{task_id}.pdf"'}
    )


internal_router = APIRouter(prefix="/api/internal/tasks", tags=["internal"])


@internal_router.get("/{task_id}/cancelled")
async def is_task_cancelled(task_id: str, service: TaskService = Depends(get_task_service)):
    """Wywoływane przez workera, żeby sprawdzić, czy użytkownik poprosił o anulowanie zadania."""
    return {"cancelled": await service.is_cancel_requested(task_id)}

