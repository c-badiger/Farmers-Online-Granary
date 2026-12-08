from django.urls import path

from .views import GranarySupportQuestionView

urlpatterns = [
    path("ask/", GranarySupportQuestionView.as_view(), name="granary-support-ask"),
]
