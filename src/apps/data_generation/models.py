import uuid

from django.db import models


class UploadedFile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file_name = models.CharField(max_length=255)
    content = models.TextField()
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "uploaded_files"

    def __str__(self) -> str:
        return self.file_name


class GeneratedDataSet(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        GENERATING = "generating", "Generating"
        DONE = "done", "Done"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file = models.ForeignKey(UploadedFile, on_delete=models.CASCADE, related_name="datasets")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    temperature = models.IntegerField(default=70)
    max_tokens = models.IntegerField(null=True, blank=True)
    last_modify_prompt = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "generated_datasets"

    def __str__(self) -> str:
        return f"GeneratedDataSet({self.id}, {self.status})"


class PreviewData(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    dataset = models.ForeignKey(GeneratedDataSet, on_delete=models.CASCADE, related_name="preview_rows")
    table_name = models.CharField(max_length=255)
    row_data = models.JSONField()

    class Meta:
        db_table = "preview_data"

    def __str__(self) -> str:
        return f"PreviewData({self.table_name}, dataset={self.dataset_id})"


class ApprovedData(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    dataset = models.ForeignKey(GeneratedDataSet, on_delete=models.CASCADE, related_name="approved_rows")
    table_name = models.CharField(max_length=255)
    row_data = models.JSONField()

    class Meta:
        db_table = "approved_data"

    def __str__(self) -> str:
        return f"ApprovedData({self.table_name}, dataset={self.dataset_id})"
