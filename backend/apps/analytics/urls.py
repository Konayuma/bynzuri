from django.urls import path
from . import views

urlpatterns = [
    path('events/', views.EventIngestView.as_view(), name='analytics-events'),
    path('recommendations/', views.RecommendationsView.as_view(), name='analytics-recommendations'),
    path('session-insight/', views.SessionInsightView.as_view(), name='analytics-session-insight'),
    path('retrain/', views.RetrainModelsView.as_view(), name='analytics-retrain'),
]
