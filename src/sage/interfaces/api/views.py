"""REST views. Thin by design: validate, call the use case, serialise."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from sage.application.ports import AskRequest, AskTraceSink, QuestionAnswerer
from sage.domain.errors import ConversationNotFoundError, NotReadyError, UnknownProfileError
from sage.interfaces.api.errors import REQUEST_ID_HEADER, error_response, resolve_request_id
from sage.interfaces.api.serializers import (
    AskRequestSerializer,
    AskResponseSerializer,
    ErrorEnvelopeSerializer,
    ask_result_to_payload,
)

DEFAULT_MAX_BODY_BYTES = 16 * 1024
logger = logging.getLogger("sage.api")


class AskView(APIView):
    """POST /ask and POST /api/v1/ask share this handler.

    The use case is injected through `answerer_provider` (see config/urls.py), so this layer
    never imports the composition root.
    """

    answerer_provider: Callable[[], QuestionAnswerer | None] | None = None
    trace_provider: Callable[[], AskTraceSink | None] | None = None

    @extend_schema(
        request=AskRequestSerializer,
        responses={
            200: AskResponseSerializer,
            400: ErrorEnvelopeSerializer,
            404: ErrorEnvelopeSerializer,
            413: ErrorEnvelopeSerializer,
            415: ErrorEnvelopeSerializer,
            503: ErrorEnvelopeSerializer,
        },
        summary="Ask Sage a question",
        description=(
            "Returns one of four statuses: answered, abstained, clarify or refused. "
            "All four are valid outcomes and return 200."
        ),
    )
    def post(self, request: Request) -> Response:
        request_id = resolve_request_id(request.headers.get(REQUEST_ID_HEADER))

        max_bytes = int(getattr(settings, "SAGE_MAX_BODY_BYTES", DEFAULT_MAX_BODY_BYTES))
        declared = request.META.get("CONTENT_LENGTH") or "0"
        if declared.isdigit() and int(declared) > max_bytes:
            return error_response(
                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                code="payload_too_large",
                message=f"Request body must be at most {max_bytes} bytes.",
                request_id=request_id,
            )

        content_type = (request.content_type or "").split(";")[0].strip().lower()
        if content_type != "application/json":
            return error_response(
                status=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                code="unsupported_media_type",
                message="Content-Type must be application/json.",
                request_id=request_id,
            )

        serializer = AskRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                status=status.HTTP_400_BAD_REQUEST,
                code="validation_error",
                message="The request body is invalid.",
                request_id=request_id,
                details=serializer.errors,
            )

        provider = self.answerer_provider
        answerer = provider() if provider is not None else None
        if answerer is None:
            return error_response(
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="not_ready",
                message="The answering pipeline is not loaded.",
                request_id=request_id,
                details={"reasons": ["answering pipeline not configured"]},
            )

        data: dict[str, Any] = serializer.validated_data
        options: dict[str, Any] = data.get("options") or {}
        conversation_id = data.get("conversation_id")
        ask_request = AskRequest(
            question=data["question"],
            request_id=request_id,
            conversation_id=str(conversation_id) if conversation_id else None,
            include_trace=bool(options.get("include_trace", False)),
            profile=options.get("profile"),
        )

        try:
            result = answerer.ask(ask_request)
        except NotReadyError as exc:
            return error_response(
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="not_ready",
                message="The knowledge base is not ready.",
                request_id=request_id,
                details={"reasons": list(exc.reasons)},
            )
        except ConversationNotFoundError:
            return error_response(
                status=status.HTTP_404_NOT_FOUND,
                code="conversation_not_found",
                message="Unknown conversation_id.",
                request_id=request_id,
            )
        except UnknownProfileError as exc:
            return error_response(
                status=status.HTTP_400_BAD_REQUEST,
                code="validation_error",
                message="The requested model profile is not configured.",
                request_id=request_id,
                details={"options": {"profile": list(exc.allowed)}},
            )

        self._trace(ask_request, result)
        response = Response(AskResponseSerializer(ask_result_to_payload(result)).data)
        response[REQUEST_ID_HEADER] = request_id
        return response

    def _trace(self, ask_request: AskRequest, result: Any) -> None:
        """Record the outcome for the activity and model-status views; never fail the request."""
        provider = self.trace_provider
        sink = provider() if provider is not None else None
        if sink is None:
            return
        try:
            sink.record(ask_request, result)
        except Exception:  # a trace is diagnostic; losing one must not cost the customer an answer
            logger.warning("could not record the request trace", exc_info=True)
