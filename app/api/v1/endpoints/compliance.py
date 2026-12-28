"""Rotas RPPS para órgãos, parâmetros, fotos, documentos e checklist."""

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.api.dependencies import CurrentUser, get_current_user, get_db
from app.core.permissions import require_permission
from app.repositories.compliance_repo import ComplianceRepository
from app.schemas.compliance import (
    CensoChecklistResponse,
    CensoDocumentResponse,
    DocumentParameterCreate,
    DocumentParameterResponse,
    DocumentParameterUpdate,
    DocumentSummaryResponse,
    DocumentStatus,
    DocumentStatusUpdate,
    FacePhotoResponse,
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
    PaginatedCensoDocumentsResponse,
    PaginatedDocumentParametersResponse,
    PaginatedOrganizationsResponse,
    PaginatedFacePhotosResponse,
    PhotoAngle,
)
from app.services.compliance_service import (
    MAX_DOCUMENT_BYTES,
    build_checklist,
    create_document_parameter,
    create_organization,
    delete_document_parameter,
    get_document,
    get_document_summary,
    list_documents,
    list_record_documents,
    update_document_parameter,
    update_document_status,
    update_organization,
    upload_document,
)
from app.services.photo_service import (
    MAX_PHOTO_BYTES,
    delete_photo,
    get_photo,
    list_photos,
    upload_photo,
)


router = APIRouter(tags=["conformidade RPPS"])
_read_permission = require_permission("censo:read", get_current_user)
_write_permission = require_permission("censo:write", get_current_user)
_manage_permission = require_permission("documents:manage", get_current_user)


@router.get(
    "/organizations",
    response_model=PaginatedOrganizationsResponse,
    dependencies=[Depends(_read_permission)],
)
def get_organizations(
    session: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedOrganizationsResponse:
    items, total = ComplianceRepository(session).organizations(limit, offset)
    return PaginatedOrganizationsResponse(
        items=items, total=total, limit=limit, offset=offset
    )


@router.post(
    "/organizations",
    response_model=OrganizationResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_manage_permission)],
)
def post_organization(
    payload: OrganizationCreate,
    session: Annotated[Session, Depends(get_db)],
) -> OrganizationResponse:
    return create_organization(session, payload)


@router.patch(
    "/organizations/{organization_id}",
    response_model=OrganizationResponse,
    dependencies=[Depends(_manage_permission)],
)
def patch_organization(
    organization_id: int,
    payload: OrganizationUpdate,
    session: Annotated[Session, Depends(get_db)],
) -> OrganizationResponse:
    return update_organization(session, organization_id, payload)


@router.get(
    "/document-parameters",
    response_model=PaginatedDocumentParametersResponse,
    dependencies=[Depends(_read_permission)],
)
def get_document_parameters(
    session: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    organization_id: Annotated[int | None, Query(ge=1)] = None,
    category: Annotated[
        str | None,
        Query(pattern="^(ativo|aposentado|pensionista)$"),
    ] = None,
) -> PaginatedDocumentParametersResponse:
    items, total = ComplianceRepository(session).parameters(
        limit, offset, organization_id, category
    )
    return PaginatedDocumentParametersResponse(
        items=items, total=total, limit=limit, offset=offset
    )


@router.post(
    "/document-parameters",
    response_model=DocumentParameterResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_manage_permission)],
)
def post_document_parameter(
    payload: DocumentParameterCreate,
    session: Annotated[Session, Depends(get_db)],
) -> DocumentParameterResponse:
    return create_document_parameter(session, payload)


@router.patch(
    "/document-parameters/{parameter_id}",
    response_model=DocumentParameterResponse,
    dependencies=[Depends(_manage_permission)],
)
def patch_document_parameter(
    parameter_id: int,
    payload: DocumentParameterUpdate,
    session: Annotated[Session, Depends(get_db)],
) -> DocumentParameterResponse:
    return update_document_parameter(session, parameter_id, payload)


@router.delete(
    "/document-parameters/{parameter_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(_manage_permission)],
)
def remove_document_parameter(
    parameter_id: int,
    session: Annotated[Session, Depends(get_db)],
) -> None:
    delete_document_parameter(session, parameter_id)


@router.get(
    "/censo/{record_id}/photos",
    response_model=PaginatedFacePhotosResponse,
    dependencies=[Depends(_read_permission)],
)
def get_face_photos(
    record_id: int,
    request: Request,
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedFacePhotosResponse:
    items, total = list_photos(
        session, request, current_user, record_id, limit, offset
    )
    return PaginatedFacePhotosResponse(
        items=items, total=total, limit=limit, offset=offset
    )


@router.put(
    "/censo/{record_id}/photos/{angle}",
    response_model=FacePhotoResponse,
    dependencies=[Depends(_write_permission)],
)
async def put_face_photo(
    record_id: int,
    angle: PhotoAngle,
    request: Request,
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File()],
    sha256: Annotated[str, Header(alias="X-Content-SHA256")],
) -> FacePhotoResponse:
    content = await file.read(MAX_PHOTO_BYTES + 1)
    try:
        return upload_photo(
            session,
            request,
            current_user,
            record_id,
            angle,
            file.content_type or "",
            content,
            sha256,
        )
    finally:
        await file.close()


@router.get(
    "/censo/{record_id}/photos/{angle}/content",
    dependencies=[Depends(_read_permission)],
)
def get_face_photo_content(
    record_id: int,
    angle: PhotoAngle,
    request: Request,
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    photo, content = get_photo(session, request, current_user, record_id, angle)
    return Response(
        content=content,
        media_type=photo.mime_type,
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'inline; filename="face-{angle}"',
            "X-Content-SHA256": photo.sha256,
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete(
    "/censo/{record_id}/photos/{angle}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(_write_permission)],
)
def remove_face_photo(
    record_id: int,
    angle: PhotoAngle,
    request: Request,
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
) -> None:
    delete_photo(session, request, current_user, record_id, angle)


@router.get(
    "/censo/{record_id}/documents",
    response_model=PaginatedCensoDocumentsResponse,
    dependencies=[Depends(_read_permission)],
)
def get_record_documents(
    record_id: int,
    request: Request,
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedCensoDocumentsResponse:
    items, total = list_record_documents(
        session, request, current_user, record_id, limit, offset
    )
    return PaginatedCensoDocumentsResponse(
        items=items, total=total, limit=limit, offset=offset
    )


@router.post(
    "/censo/{record_id}/documents/{parameter_id}",
    response_model=CensoDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_write_permission)],
)
async def post_record_document(
    record_id: int,
    parameter_id: int,
    request: Request,
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File()],
    sha256: Annotated[str, Header(alias="X-Content-SHA256")],
) -> CensoDocumentResponse:
    content = await file.read(MAX_DOCUMENT_BYTES + 1)
    try:
        return upload_document(
            session,
            request,
            current_user,
            record_id,
            parameter_id,
            file.content_type or "",
            content,
            sha256,
        )
    finally:
        await file.close()


@router.get(
    "/censo/{record_id}/documents/{document_id}/content",
    dependencies=[Depends(_read_permission)],
)
def get_record_document_content(
    record_id: int,
    document_id: int,
    request: Request,
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    document, content = get_document(
        session, request, current_user, record_id, document_id
    )
    return Response(
        content=content,
        media_type=document.mime_type,
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="document-{document.id}"',
            "X-Content-SHA256": document.sha256,
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.patch(
    "/documents/{document_id}",
    response_model=CensoDocumentResponse,
    dependencies=[Depends(_manage_permission)],
)
def patch_document_status(
    document_id: int,
    payload: DocumentStatusUpdate,
    request: Request,
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
) -> CensoDocumentResponse:
    return update_document_status(
        session, request, current_user, document_id, payload.status
    )


@router.get(
    "/documents/summary",
    response_model=DocumentSummaryResponse,
    dependencies=[Depends(_read_permission)],
)
def get_document_summary_counts(
    request: Request,
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
) -> DocumentSummaryResponse:
    return get_document_summary(session, request, current_user)


@router.get(
    "/documents",
    response_model=PaginatedCensoDocumentsResponse,
    dependencies=[Depends(_read_permission)],
)
def get_documents(
    request: Request,
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    document_status: Annotated[
        DocumentStatus | None, Query(alias="status")
    ] = None,
    query: Annotated[str | None, Query(alias="q", min_length=1, max_length=80)] = None,
) -> PaginatedCensoDocumentsResponse:
    items, total = list_documents(
        session, request, current_user, limit, offset, document_status, query
    )
    return PaginatedCensoDocumentsResponse(
        items=items, total=total, limit=limit, offset=offset
    )


@router.get(
    "/censo/{record_id}/checklist",
    response_model=CensoChecklistResponse,
    dependencies=[Depends(_read_permission)],
)
def get_record_checklist(
    record_id: int,
    request: Request,
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
) -> CensoChecklistResponse:
    record = ComplianceRepository(session).record(record_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registro do censo não encontrado.",
        )
    checklist = build_checklist(session, record)
    from app.services.audit_service import record_data_access

    record_data_access(session, request, current_user, record_id, "checklist_read")
    session.commit()
    return checklist
