from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json
import requests
from .models import MenuItem, Category, Order, OrderItem, UserProfile
from .forms import OrderForm, CustomUserCreationForm


def home(request):
    categories = Category.objects.all()
    menu_items = MenuItem.objects.filter(is_available=True)
    return render(request, 'restaurant/home.html', {
        'categories': categories,
        'menu_items': menu_items
    })


def register(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Автоматический вход после регистрации
            from django.contrib.auth import login
            login(request, user)
            return redirect('home')
    else:
        form = CustomUserCreationForm()
    return render(request, 'restaurant/register.html', {'form': form})


@login_required
def cart(request):
    return render(request, 'restaurant/cart.html')


@login_required
def checkout(request):
    if request.method == 'POST':
        form = OrderForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            order.user = request.user

            # Получаем геоданные из скрытых полей
            latitude = request.POST.get('latitude')
            longitude = request.POST.get('longitude')

            if latitude and longitude:
                order.latitude = float(latitude)
                order.longitude = float(longitude)

                # Геокодирование адреса (опционально)
                address = get_address_from_coords(latitude, longitude)
                if address:
                    order.delivery_address = address

            order.save()

            # Сохраняем товары из корзины
            cart_data = request.session.get('cart', {})
            total_amount = 0

            for item_id, item_data in cart_data.items():
                menu_item = MenuItem.objects.get(id=item_id)
                quantity = item_data['quantity']
                item_total = menu_item.price * quantity

                OrderItem.objects.create(
                    order=order,
                    menu_item=menu_item,
                    quantity=quantity,
                    price=menu_item.price
                )

                total_amount += item_total

            order.total_amount = total_amount
            order.save()

            # Очищаем корзину
            request.session['cart'] = {}

            return render(request, 'restaurant/order_success.html', {'order': order})
    else:
        form = OrderForm()

    return render(request, 'restaurant/checkout.html', {'form': form})


def get_address_from_coords(lat, lng):
    """Геокодирование координат в адрес using Google Maps API"""
    try:
        api_key = 'your_google_maps_api_key'  # Замените на ваш API ключ
        url = f'https://maps.googleapis.com/maps/api/geocode/json?latlng={lat},{lng}&key={api_key}'
        response = requests.get(url)
        data = response.json()

        if data['status'] == 'OK':
            return data['results'][0]['formatted_address']
    except:
        pass
    return None


@csrf_exempt
def add_to_cart(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        item_id = str(data.get('item_id'))
        quantity = int(data.get('quantity', 1))

        cart = request.session.get('cart', {})

        if item_id in cart:
            cart[item_id]['quantity'] += quantity
        else:
            cart[item_id] = {
                'quantity': quantity,
                'name': MenuItem.objects.get(id=item_id).name,
                'price': str(MenuItem.objects.get(id=item_id).price)
            }

        request.session['cart'] = cart
        request.session.modified = True

        return JsonResponse({'success': True, 'cart_count': get_cart_count(cart)})


def get_cart_count(cart):
    return sum(item['quantity'] for item in cart.values())


@login_required
def order_tracking(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'restaurant/order_tracking.html', {'order': order})