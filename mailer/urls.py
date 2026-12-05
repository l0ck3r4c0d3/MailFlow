from django.urls import path

from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('contacts/', views.contacts, name='contacts'),
    path('contacts/import/', views.contacts_import, name='contacts_import'),
    path('compose/', views.compose, name='compose'),
    path('campaigns/<int:pk>/', views.campaign_detail, name='campaign_detail'),
    path('outbox/', views.outbox, name='outbox'),
    # JSON endpoints used by static/js/app.js
    path('api/contacts/', views.api_contact_add, name='api_contact_add'),
    path('api/contacts/<int:pk>/delete/', views.api_contact_delete, name='api_contact_delete'),
    path('api/campaigns/', views.api_campaign_create, name='api_campaign_create'),
    path('api/campaigns/<int:pk>/send/<int:contact_pk>/', views.api_campaign_send, name='api_campaign_send'),
]
