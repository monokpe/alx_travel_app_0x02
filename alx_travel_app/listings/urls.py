from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r"listings", views.ListingViewSet, basename="listing")
router.register(r"bookings", views.BookingViewSet, basename="booking")

urlpatterns = [
    path("", include(router.urls)),
    path('initiate-payment/<int:booking_id>/', views.initiate_payment, name='initiate-payment'),
    path('payment-callback/', views.payment_callback, name='payment-callback'),
]
