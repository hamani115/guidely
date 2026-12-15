import logging
from httpx import TimeoutException
from time import perf_counter

from fastapi import (
    APIRouter,
    File,
    HTTPException,
    UploadFile,
)

from api.schemas import (
    DocumentListResponse,
    DocumentUploadResponse,
    QuestionRequest,
    QuestionResponse,
    ReindexResponse,
    DocumentDeleteResponse,
    MetricsResponse,
)

from services.rag import ask_guidely
from services.documents import (
    delete_document,
    list_documents,
    save_uploaded_document,
)

from services.indexing import (
    build_index,
    NoDocumentsError,
)

from services.metrics import (
    get_metrics_summary,
    log_query_metric,
    log_operation_failure,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api")


@router.get("/health")
def health():
    return {
        "status": "ok",
        "service": "guidely-backend",
    }


@router.post(
    "/ask",
    response_model=QuestionResponse,
)
def ask_question(
    request: QuestionRequest,
):
    start_time = perf_counter()

    question = request.question.strip()

    if not question:
        latency_ms = (perf_counter() - start_time) * 1000

        log_query_metric(
            latency_ms=latency_ms,
            status="error",
            http_status=400,
            k=request.k,
            source_count=0,
            error_type="empty_query",
        )

        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty",
        )

    try:
        result = ask_guidely(
            question,
            k=request.k,
        )

    except FileNotFoundError as error:
        latency_ms = (perf_counter() - start_time) * 1000

        log_query_metric(
            latency_ms=latency_ms,
            status="error",
            http_status=503,
            k=request.k,
            source_count=0,
            error_type=type(error).__name__,
        )

        logger.exception("Guidely index files are missing")

        raise HTTPException(
            status_code=503,
            detail=(
                "The document index is not available. "
                "Please index the documents first."
            ),
        )
    except TimeoutException:

        latency_ms = (perf_counter() - start_time) * 1000

        log_query_metric(
            latency_ms=latency_ms,
            status="error",
            http_status=504,
            k=request.k,
            source_count=0,
            error_type="model_timeout",
        )

        logger.exception("Ollama request timed out")

        raise HTTPException(
            status_code=504,
            detail=(
                "The language model took too long to respond. " "Please try again."
            ),
        )

    except Exception as error:
        latency_ms = (perf_counter() - start_time) * 1000

        log_query_metric(
            latency_ms=latency_ms,
            status="error",
            http_status=503,
            k=request.k,
            source_count=0,
            error_type=type(error).__name__,
        )

        logger.exception("Failed to answer question")

        raise HTTPException(
            status_code=503,
            detail=("Guidely could not complete " "the request."),
        )

    latency_ms = (perf_counter() - start_time) * 1000

    source_count = len(result["sources"])

    if source_count == 0:

        log_query_metric(
            latency_ms=latency_ms,
            status="no_results",
            http_status=404,
            k=request.k,
            source_count=0,
            error_type="no_results",
        )

        raise HTTPException(
            status_code=404,
            detail=("No relevant information was found " "in the indexed documents."),
        )

    log_query_metric(
        latency_ms=latency_ms,
        status="success",
        http_status=200,
        k=request.k,
        source_count=source_count,
    )

    return result


@router.get(
    "/documents",
    response_model=DocumentListResponse,
)
def get_documents():
    try:
        documents = list_documents()

        return {
            "documents": documents,
            "count": len(documents),
        }

    except Exception:

        log_operation_failure(
            operation="list_documents",
            http_status=500,
            error_type="list_documents_failed",
        )

        logger.exception("Failed to list documents")

        raise HTTPException(
            status_code=500,
            detail="The documents could not be listed.",
        )


@router.post(
    "/documents/upload",
    response_model=DocumentUploadResponse,
    status_code=201,
)
def upload_document(
    file: UploadFile = File(...),
):

    if not file.filename:

        log_operation_failure(
            operation="upload",
            http_status=400,
            error_type="missing_filename",
        )

        raise HTTPException(
            status_code=400,
            detail="Uploaded file must have a filename",
        )

    try:
        document = save_uploaded_document(
            file.filename,
            file.file,
        )

    except FileExistsError as error:

        log_operation_failure(
            operation="upload",
            http_status=409,
            error_type="duplicate_document",
        )

        raise HTTPException(
            status_code=409,
            detail=str(error),
        )

    except ValueError as error:

        log_operation_failure(
            operation="upload",
            http_status=400,
            error_type="invalid_document",
        )

        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:

        log_operation_failure(
            operation="upload",
            http_status=500,
            error_type="upload_failed",
        )

        logger.exception("Failed to upload document")

        raise HTTPException(
            status_code=500,
            detail="The document could not be uploaded.",
        )

    return {
        **document,
        "reindex_required": True,
    }


@router.post(
    "/reindex",
    response_model=ReindexResponse,
)
def reindex_documents():
    try:
        result = build_index(verbose=False)

        return result

    except NoDocumentsError as error:

        log_operation_failure(
            operation="reindex",
            http_status=400,
            error_type="reindex_rejected",
        )

        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:

        log_operation_failure(
            operation="reindex",
            http_status=500,
            error_type="reindex_failed",
        )

        logger.exception("Failed to rebuild document index")

        raise HTTPException(
            status_code=500,
            detail="The document index could not be rebuilt.",
        )


@router.delete(
    "/documents/{filename}",
    response_model=DocumentDeleteResponse,
)
def remove_document(
    filename: str,
):
    try:
        result = delete_document(filename)

    except FileNotFoundError as error:

        log_operation_failure(
            operation="delete",
            http_status=404,
            error_type="document_not_found",
        )

        raise HTTPException(
            status_code=404,
            detail=str(error),
        )

    except ValueError as error:

        log_operation_failure(
            operation="delete",
            http_status=400,
            error_type="invalid_filename",
        )

        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:

        log_operation_failure(
            operation="delete",
            http_status=500,
            error_type="delete_failed",
        )

        logger.exception("Failed to delete document")

        raise HTTPException(
            status_code=500,
            detail="The document could not be deleted.",
        )

    return {
        **result,
        "reindex_required": True,
    }


@router.get(
    "/metrics",
    response_model=MetricsResponse,
)
def get_metrics():
    try:
        return get_metrics_summary()

    except Exception:

        log_operation_failure(
            operation="metrics",
            http_status=500,
            error_type="metrics_read_failed",
        )

        logger.exception("Failed to retrieve metrics")

        raise HTTPException(
            status_code=500,
            detail="The application metrics could not be retrieved.",
        )
