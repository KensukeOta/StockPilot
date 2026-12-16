from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

# Public messages are fixed; never serialize exception details or input values.
ERRORS: dict[str, tuple[int, str]] = {
    "MALFORMED_REQUEST": (400, "リクエストの形式が不正です。"),
    "UNAUTHENTICATED": (401, "認証が必要です。"),
    "CSRF_REJECTED": (403, "リクエストが拒否されました。"),
    "NOT_FOUND": (404, "対象が見つかりません。"),
    "METHOD_NOT_ALLOWED": (405, "許可されていないメソッドです。"),
    "VERSION_CONFLICT": (409, "最新情報を取得してください。"),
    "DUPLICATE": (409, "既に登録されています。"),
    "INSUFFICIENT_STOCK": (409, "在庫が不足しています。"),
    "INVALID_STATE": (409, "現在の状態では操作できません。"),
    "IDEMPOTENCY_MISMATCH": (409, "操作キーが一致しません。"),
    "SETUP_REQUIRED": (409, "初期設定が必要です。"),
    "PREVIEW_EXPIRED": (410, "プレビューの期限が切れています。"),
    "FILE_TOO_LARGE": (413, "ファイルが大きすぎます。"),
    "UNSUPPORTED_MEDIA_TYPE": (415, "対応していない形式です。"),
    "VALIDATION_ERROR": (422, "入力内容を確認してください。"),
    "RATE_LIMITED": (429, "時間をおいて再試行してください。"),
    "INTERNAL_ERROR": (500, "内部エラーが発生しました。"),
    "SERVICE_UNAVAILABLE": (503, "一時的に利用できません。"),
    "RESULT_UNKNOWN": (503, "操作結果を確認してください。"),
}

HTTP_CODES = {
    400: "MALFORMED_REQUEST",
    401: "UNAUTHENTICATED",
    403: "CSRF_REJECTED",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "INVALID_STATE",
    410: "PREVIEW_EXPIRED",
    413: "FILE_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA_TYPE",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    500: "INTERNAL_ERROR",
    503: "SERVICE_UNAVAILABLE",
}


class ApiError(Exception):
    def __init__(self, code: str, *, retry_after: int | None = None) -> None:
        if code not in ERRORS:
            raise ValueError("Unknown API error code")
        if retry_after is not None and (code != "RATE_LIMITED" or retry_after < 1):
            raise ValueError("Invalid Retry-After")
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after


def problem_response(
    request_id: str,
    code: str,
    *,
    headers: dict[str, str] | None = None,
    errors: list[dict[str, str | int | None]] | None = None,
) -> JSONResponse:
    status, detail = ERRORS[code]
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        headers=headers,
        content={
            "type": "about:blank",
            "title": HTTPStatus(status).phrase,
            "status": status,
            "detail": detail,
            "code": code,
            "request_id": request_id,
            "errors": errors if errors is not None else [],
        },
    )


async def handle_api_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, ApiError):
        raise exc
    headers = (
        {"Retry-After": str(exc.retry_after)} if exc.retry_after is not None else None
    )
    return problem_response(request.state.request_id, exc.code, headers=headers)


async def handle_validation(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):
        raise exc
    malformed = any(error.get("type") == "json_invalid" for error in exc.errors())
    code = "MALFORMED_REQUEST" if malformed else "VALIDATION_ERROR"
    # Locations can contain untrusted object keys; do not echo them. Business
    # endpoints may later supply explicitly allowlisted field names.
    errors: list[dict[str, str | int | None]] = []
    if not malformed:
        errors.append(
            {
                "field": None,
                "row_no": None,
                "code": "VALIDATION_ERROR",
                "message": "入力内容を確認してください。",
            }
        )
    return problem_response(request.state.request_id, code, errors=errors)


async def handle_http_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, HTTPException):
        raise exc
    code = HTTP_CODES.get(exc.status_code, "INTERNAL_ERROR")
    headers = {
        name: value
        for name, value in (exc.headers or {}).items()
        if name.lower() in {"allow", "retry-after", "www-authenticate"}
    }
    return problem_response(request.state.request_id, code, headers=headers)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, handle_api_error)
    app.add_exception_handler(RequestValidationError, handle_validation)
    app.add_exception_handler(HTTPException, handle_http_error)
