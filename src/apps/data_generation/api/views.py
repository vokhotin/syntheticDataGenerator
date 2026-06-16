from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, OpenApiTypes, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.renderers import BaseRenderer, JSONRenderer
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.data_generation.api.serializers import ApplySerializer, ChatSerializer, ModifySerializer, UploadFileSerializer
from apps.data_generation.models import GeneratedDataSet, UploadedFile
from apps.data_generation.services.data_applier import DataApplier
from apps.data_generation.services.data_chat import DataChat
from apps.data_generation.services.data_generator import DataGenerator
from apps.data_generation.services.data_modifier import DataModifier

_SSE_RESPONSE = {(200, "text/event-stream"): OpenApiResponse(description="Server-Sent Events stream", response=OpenApiTypes.STR)}


class EventStreamRenderer(BaseRenderer):
    media_type = "text/event-stream"
    format = "txt"
    charset = None

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return data


class LatestDatasetView(APIView):
    @extend_schema(
        summary="Get latest generated dataset",
        responses={
            200: inline_serializer(
                name="LatestDatasetResponse",
                fields={
                    "generatedId": serializers.UUIDField(allow_null=True),
                    "fileId": serializers.UUIDField(allow_null=True),
                },
            )
        },
    )
    def get(self, request: Request) -> Response:
        dataset = GeneratedDataSet.objects.order_by("-created_at").first()
        if not dataset:
            return Response({"generatedId": None, "fileId": None})
        return Response({"generatedId": str(dataset.id), "fileId": str(dataset.file_id)})


class UploadView(APIView):
    @extend_schema(
        summary="Upload a DDL schema file",
        request={"multipart/form-data": UploadFileSerializer},
        responses={
            201: inline_serializer(
                name="UploadResponse",
                fields={"id": serializers.UUIDField()},
            )
        },
    )
    def post(self, request: Request) -> Response:
        serializer = UploadFileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        file = serializer.validated_data["file"]
        content = file.read().decode("utf-8")

        uploaded_file = UploadedFile.objects.create(
            file_name=file.name,
            content=content,
        )
        return Response({"id": str(uploaded_file.id)}, status=status.HTTP_201_CREATED)


class GenerateView(APIView):
    renderer_classes = [EventStreamRenderer, JSONRenderer]

    @extend_schema(
        summary="Stream preview rows for an uploaded file",
        parameters=[
            OpenApiParameter("fileId", OpenApiTypes.UUID, OpenApiParameter.QUERY, required=True, description="ID of the uploaded DDL file"),
            OpenApiParameter("temperature", OpenApiTypes.INT, OpenApiParameter.QUERY, required=False, description="Generation temperature 0–100 (default 70)"),
            OpenApiParameter("maxTokens", OpenApiTypes.INT, OpenApiParameter.QUERY, required=False, description="Maximum tokens for generation"),
        ],
        responses=_SSE_RESPONSE,
    )
    def get(self, request: Request) -> StreamingHttpResponse:
        file_id = request.query_params.get("fileId", "")
        temperature = int(request.query_params.get("temperature", 70))
        max_tokens_raw = request.query_params.get("maxTokens")
        max_tokens = int(max_tokens_raw) if max_tokens_raw else None

        uploaded_file = get_object_or_404(UploadedFile, pk=file_id)
        dataset = GeneratedDataSet.objects.create(
            file=uploaded_file,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        stream = DataGenerator(dataset=dataset, ddl=uploaded_file.content)()
        return StreamingHttpResponse(stream, content_type="text/event-stream")


class ApplyView(APIView):
    @extend_schema(
        summary="Apply a generated dataset to the database",
        request=ApplySerializer,
        responses={
            200: inline_serializer(
                name="ApplyResponse",
                fields={"status": serializers.CharField()},
            )
        },
    )
    def post(self, request: Request) -> Response:
        serializer = ApplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        dataset = get_object_or_404(GeneratedDataSet, pk=serializer.validated_data["generatedId"])
        uploaded_file = get_object_or_404(UploadedFile, pk=serializer.validated_data["fileId"])

        DataApplier(
            dataset=dataset,
            ddl=uploaded_file.content,
            rows_per_table=serializer.validated_data["rowsPerTable"],
        )()
        return Response({"status": "applied"})


class ModifyView(APIView):
    renderer_classes = [EventStreamRenderer, JSONRenderer]

    @extend_schema(
        summary="Refine preview data via a prompt",
        request=ModifySerializer,
        responses=_SSE_RESPONSE,
    )
    def post(self, request: Request) -> StreamingHttpResponse:
        serializer = ModifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        dataset = get_object_or_404(GeneratedDataSet, pk=serializer.validated_data["generatedId"])

        stream = DataModifier(
            dataset=dataset,
            prompt=serializer.validated_data["prompt"],
        )()
        return StreamingHttpResponse(stream, content_type="text/event-stream")


class ChatView(APIView):
    renderer_classes = [EventStreamRenderer, JSONRenderer]

    @extend_schema(
        summary="Chat with the generated dataset",
        request=ChatSerializer,
        responses=_SSE_RESPONSE,
    )
    def post(self, request: Request) -> StreamingHttpResponse:
        serializer = ChatSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        dataset = get_object_or_404(GeneratedDataSet, pk=serializer.validated_data["generatedId"])

        stream = DataChat(
            dataset=dataset,
            message=serializer.validated_data["message"],
            history=serializer.validated_data["history"],
        )()
        return StreamingHttpResponse(stream, content_type="text/event-stream")
