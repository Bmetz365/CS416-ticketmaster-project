import json
from datetime import datetime
import requests
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth import login, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from .models import SavedEvent

TICKETMASTER_API_KEY = "LAAeMf4ZdxAZ0CwA7RZtcPo0e7X0qAjs"


def get_best_image(images):
    if not images:
        return "https://via.placeholder.com/300x200?text=No+Image"
    best_img = max(images, key=lambda img: (img.get('width', 0) * img.get('height', 0)))
    return best_img.get('url', "https://via.placeholder.com/300x200?text=No+Image")


def index(request):
    saved_ids = []
    if request.user.is_authenticated:
        saved_ids = list(SavedEvent.objects.filter(user=request.user).values_list('event_id', flat=True))

    classification = request.GET.get('classification', '').strip()
    city = request.GET.get('city', '').strip()
    events = []
    total_events = None
    error_message = None

    if 'classification' in request.GET or 'city' in request.GET:
        if not classification and not city:
            error_message = "Search term and city cannot be empty. Please enter both."
        elif not classification:
            error_message = "Search term cannot be empty. Please enter a search term."
        elif not city:
            error_message = "City cannot be empty. Please enter a city."
        else:
            try:
                response = requests.get(
                    "https://app.ticketmaster.com/discovery/v2/events.json",
                    params={
                        "apikey": TICKETMASTER_API_KEY,
                        "classificationName": classification,
                        "city": city,
                        "sort": "date,asc",
                    },
                    timeout=10,
                )
                response.raise_for_status()
                data = response.json()

                total_events = data.get('page', {}).get('totalElements', 0)
                raw_events = data.get('_embedded', {}).get('events', [])

                for ev in raw_events:
                    date_time_str = ev.get('dates', {}).get('start', {}).get('dateTime')
                    formatted_date = "Date TBA"
                    if date_time_str:
                        try:
                            dt = datetime.fromisoformat(date_time_str.replace('Z', '+00:00'))
                            formatted_date = dt.strftime('%a %b %d %Y')
                        except ValueError:
                            formatted_date = date_time_str[:10]

                    local_time_str = ev.get('dates', {}).get('start', {}).get('localTime')
                    formatted_time = ""
                    if local_time_str:
                        try:
                            t = datetime.strptime(local_time_str, "%H:%M:%S")
                            formatted_time = t.strftime("%I:%M %p").lstrip("0")
                        except ValueError:
                            formatted_time = local_time_str

                    venues = ev.get('_embedded', {}).get('venues', [])
                    venue = venues[0] if venues else {}
                    venue_name = venue.get('name', 'Venue TBA')
                    venue_city = venue.get('city', {}).get('name', '')
                    venue_state = venue.get('state', {}).get('name', '')
                    venue_address = venue.get('address', {}).get('line1', '')
                    venue_location = f"{venue_city}, {venue_state}".strip(', ')

                    events.append({
                        'id': ev.get('id'),
                        'name': ev.get('name', 'Untitled Event'),
                        'image_url': get_best_image(ev.get('images', [])),
                        'url': ev.get('url', '#'),
                        'formatted_date': formatted_date,
                        'formatted_time': formatted_time,
                        'venue_name': venue_name,
                        'venue_address': venue_address,
                        'venue_location': venue_location,
                    })
            except requests.RequestException:
                error_message = "An error occurred while fetching data from Ticketmaster. Check your API key or network connection."

    return render(request, 'events/index.html', {
        'saved_ids': saved_ids,
        'saved_ids_json': json.dumps(saved_ids),
        'events': events,
        'total_events': total_events,
        'error_message': error_message,
        'classification': classification,
        'city': city,
    })


@login_required(login_url='login')
def itinerary_view(request):
    saved_events = SavedEvent.objects.filter(user=request.user).order_by('-created_at')
    total_events = saved_events.count()
    total_tickets = sum(event.ticket_quantity for event in saved_events)
    total_budget = sum(event.total_cost for event in saved_events)

    return render(request, 'events/itinerary.html', {
        'events' : saved_events,
        'saved_events': saved_events,
        'total_events': total_events,
        'total_tickets': total_tickets,
        'total_budget': total_budget,
    })


@login_required(login_url='login')
@require_POST
def add_saved_event(request):
    try:
        data = json.loads(request.body)
        event_id = data.get('event_id')
        if SavedEvent.objects.filter(user=request.user, event_id=event_id).exists():
            return JsonResponse({'status': 'error', 'message': 'Event already in your itinerary.'}, status=400)

        saved = SavedEvent.objects.create(
            user=request.user,
            event_id=event_id,
            event_name=data.get('event_name', 'Untitled Event'),
            venue_name=data.get('venue_name', 'TBA'),
            venue_location=data.get('venue_location', ''),
            event_date=data.get('event_date', ''),
            event_time=data.get('event_time', ''),
            image_url=data.get('image_url', ''),
            ticket_url=data.get('ticket_url', ''),
            max_ticket_budget=data.get('max_ticket_budget', 50.00),
            ticket_quantity=data.get('ticket_quantity', 1),
            priority=data.get('priority', 'MUST'),
            notes=data.get('notes', '')
        )
        return JsonResponse({'status': 'success', 'id': saved.id})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


@login_required(login_url='login')
@require_POST
def update_saved_event(request, pk):
    saved_event = get_object_or_404(SavedEvent, pk=pk, user=request.user)
    try:
        data = json.loads(request.body)
        saved_event.max_ticket_budget = data.get('max_ticket_budget', saved_event.max_ticket_budget)
        saved_event.ticket_quantity = int(data.get('ticket_quantity', saved_event.ticket_quantity))
        saved_event.priority = data.get('priority', saved_event.priority)
        saved_event.notes = data.get('notes', saved_event.notes)
        saved_event.save()

        all_events = SavedEvent.objects.filter(user=request.user)
        overall_budget = sum(e.total_cost for e in all_events)
        overall_tickets = sum(e.ticket_quantity for e in all_events)

        return JsonResponse({
            'status': 'success',
            'item_subtotal': f"{saved_event.total_cost:.2f}",
            'overall_budget': f"{overall_budget:.2f}",
            'overall_tickets': overall_tickets,
        })
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


@login_required(login_url='login')
@require_POST
def delete_saved_event(request, pk):
    saved_event = get_object_or_404(SavedEvent, pk=pk, user=request.user)
    saved_event.delete()

    all_events = SavedEvent.objects.filter(user=request.user)
    overall_budget = sum(e.total_cost for e in all_events)
    overall_tickets = sum(e.ticket_quantity for e in all_events)

    return JsonResponse({
        'status': 'success',
        'overall_budget': f"{overall_budget:.2f}",
        'overall_tickets': overall_tickets,
        'overall_count': all_events.count(),
    })


def register_view(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('index')
    else:
        form = UserCreationForm()
    return render(request, 'events/register.html', {'form': form})


def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            return redirect(request.GET.get('next') or 'index')
    else:
        form = AuthenticationForm()
    return render(request, 'events/login.html', {'form': form})


def logout_view(request):
    logout(request)
    return redirect('index')