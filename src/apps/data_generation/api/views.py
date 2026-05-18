from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.data_generation.api.serializers import ApplySerializer, ChatSerializer, ModifySerializer, UploadFileSerializer
from apps.data_generation.models import GeneratedDataSet, UploadedFile
from apps.data_generation.services.data_applier import DataApplier
from apps.data_generation.services.data_generator import DataGenerator
from apps.data_generation.services.data_modifier import DataModifier


class UploadView(APIView):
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
    def post(self, request: Request) -> Response:
        serializer = ChatSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response({"status": "stub"})
