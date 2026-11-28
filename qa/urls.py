"""URL routing for QA app endpoints."""

from django.urls import path

from qa.views import (
    AskAPIView,
    HistoryListView,
    LanguagesAPIView,
    QuestionListView,
    ThemesAPIView,
)

urlpatterns = [
    path("ask/", AskAPIView.as_view(), name="qa-ask"),
    path("questions/", QuestionListView.as_view(), name="qa-questions"),
    path("history/", HistoryListView.as_view(), name="qa-history"),
    path("languages/", LanguagesAPIView.as_view(), name="api-languages"),
    path("themes/", ThemesAPIView.as_view(), name="api-themes"),
]
