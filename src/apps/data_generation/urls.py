from django.urls import path

from apps.data_generation.api.views import ApplyView, ChatView, GenerateView, LatestDatasetView, ModifyView, UploadView

urlpatterns = [
    path("latest", LatestDatasetView.as_view(), name="latest"),
    path("upload", UploadView.as_view(), name="upload"),
    path("generate", GenerateView.as_view(), name="generate"),
    path("apply", ApplyView.as_view(), name="apply"),
    path("modify", ModifyView.as_view(), name="modify"),
    path("chat", ChatView.as_view(), name="chat"),
]
