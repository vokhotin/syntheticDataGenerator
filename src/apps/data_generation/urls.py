from django.urls import path

from apps.data_generation.api.views import ApplyView, GenerateView, ModifyView, UploadView

urlpatterns = [
    path("upload", UploadView.as_view(), name="upload"),
    path("generate", GenerateView.as_view(), name="generate"),
    path("apply", ApplyView.as_view(), name="apply"),
    path("modify", ModifyView.as_view(), name="modify"),
]
