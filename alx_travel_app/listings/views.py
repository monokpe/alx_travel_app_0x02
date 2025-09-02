from rest_framework import viewsets, permissions
from .models import Listing, Booking, Payment
from .serializers import ListingSerializer, BookingSerializer
from django.shortcuts import get_object_or_404
from django.http import JsonResponse
from rest_framework.decorators import api_view
import requests
import os
import uuid


class ListingViewSet(viewsets.ModelViewSet):
    """
    API endpoint that allows listings to be viewed or edited.
    Provides full CRUD functionality.
    """
    queryset = Listing.objects.all().order_by('-created_at')
    serializer_class = ListingSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]


class BookingViewSet(viewsets.ModelViewSet):
    """
    API endpoint that allows bookings to be viewed or edited.
    Provides full CRUD functionality.
    """
    queryset = Booking.objects.all().order_by('-created_at')
    serializer_class = BookingSerializer
    permission_classes = [permissions.IsAuthenticated]


@api_view(['POST'])
def initiate_payment(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    
    # Generate a unique transaction reference
    tx_ref = str(uuid.uuid4())

    # Create a payment record
    payment = Payment.objects.create(
        booking=booking,
        amount=booking.total_price,
        reference=tx_ref,
        status='pending'
    )

    # Chapa API endpoint
    url = "https://api.chapa.co/v1/transaction/initialize"
    
    # Headers
    headers = {
        "Authorization": f"Bearer {os.environ.get('CHAPA_SECRET_KEY')}",
        "Content-Type": "application/json"
    }
    
    # Payload
    data = {
        "amount": str(booking.total_price),
        "currency": "ETB",
        "email": booking.guest.email,
        "first_name": booking.guest.first_name,
        "last_name": booking.guest.last_name,
        "tx_ref": tx_ref,
        "callback_url": "https://example.com/payment-callback/", # Replace with your actual callback URL
        "return_url": "https://example.com/payment-success/", # Replace with your actual return URL
        "customization[title]": "Payment for Booking",
        "customization[description]": f"Booking for {booking.listing.title}"
    }
    
    try:
        response = requests.post(url, json=data, headers=headers)
        response_data = response.json()
        
        if response.status_code == 200 and response_data.get("status") == "success":
            return JsonResponse(response_data)
        else:
            payment.status = 'failed'
            payment.save()
            return JsonResponse({"error": "Failed to initiate payment"}, status=400)
    except requests.exceptions.RequestException as e:
        payment.status = 'failed'
        payment.save()
        return JsonResponse({"error": str(e)}, status=500)


@api_view(['GET'])
def payment_callback(request):
    tx_ref = request.GET.get('tx_ref')
    status = request.GET.get('status')
    
    if not tx_ref:
        return JsonResponse({"error": "Transaction reference not found"}, status=400)
        
    # Verify the transaction with Chapa
    url = f"https://api.chapa.co/v1/transaction/verify/{tx_ref}"
    headers = {
        "Authorization": f"Bearer {os.environ.get('CHAPA_SECRET_KEY')}"
    }
    
    try:
        response = requests.get(url, headers=headers)
        response_data = response.json()
        
        if response.status_code == 200 and response_data.get("status") == "success":
            payment = get_object_or_404(Payment, reference=tx_ref)
            
            if status == 'success':
                payment.status = 'completed'
                payment.booking.payment_status = 'completed'
                payment.save()
                payment.booking.save()
                return JsonResponse({"message": "Payment successful"})
            else:
                payment.status = 'failed'
                payment.booking.payment_status = 'failed'
                payment.save()
                payment.booking.save()
                return JsonResponse({"message": "Payment failed"})
        else:
            return JsonResponse({"error": "Failed to verify payment"}, status=400)
    except requests.exceptions.RequestException as e:
        return JsonResponse({"error": str(e)}, status=500)

