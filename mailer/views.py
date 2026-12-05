from django.conf import settings
from django.contrib import messages
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from .forms import CampaignForm, ContactForm, CsvImportForm
from .models import Campaign, Contact, Delivery
from .services import import_contacts_csv, read_outbox, send_to_contact


def _form_errors(form):
    return {field: [str(e) for e in errs] for field, errs in form.errors.items()}


@require_GET
def dashboard(request):
    campaigns = Campaign.objects.annotate(
        sent=Count('deliveries', filter=Q(deliveries__status=Delivery.SENT)),
        failed=Count('deliveries', filter=Q(deliveries__status=Delivery.FAILED)),
    ).order_by('-created_at')  # Meta.ordering is ignored in GROUP BY queries
    stats = {
        'contacts': Contact.objects.count(),
        'campaigns': campaigns.count(),
        'sent': Delivery.objects.filter(status=Delivery.SENT).count(),
        'failed': Delivery.objects.filter(status=Delivery.FAILED).count(),
    }
    return render(request, 'mailer/dashboard.html', {
        'stats': stats,
        'campaigns': campaigns[:8],
        'mail_mode': settings.MAIL_MODE,
    })


# ---------- Contacts ----------

@require_GET
def contacts(request):
    return render(request, 'mailer/contacts.html', {
        'contacts': Contact.objects.all(),
        'form': ContactForm(),
        'import_form': CsvImportForm(),
    })


@require_POST
def api_contact_add(request):
    form = ContactForm(request.POST)
    if not form.is_valid():
        return JsonResponse({'ok': False, 'errors': _form_errors(form)}, status=400)
    contact = form.save()
    return JsonResponse({'ok': True, 'contact': contact.as_dict()}, status=201)


@require_POST
def api_contact_delete(request, pk):
    contact = get_object_or_404(Contact, pk=pk)
    contact.delete()
    return JsonResponse({'ok': True})


@require_POST
def contacts_import(request):
    form = CsvImportForm(request.POST, request.FILES)
    if form.is_valid():
        created, skipped = import_contacts_csv(form.cleaned_data['file'])
        messages.success(request, f'Imported {created} contact(s), skipped {skipped}.')
    else:
        messages.error(request, ' '.join(form.errors.get('file', ['Import failed.'])))
    return redirect('contacts')


# ---------- Campaigns ----------

@require_GET
def compose(request):
    all_contacts = list(Contact.objects.all())
    return render(request, 'mailer/compose.html', {
        'contacts': all_contacts,
        'contacts_json': [c.as_dict() for c in all_contacts],
        'form': CampaignForm(),
        'preselect': request.GET.get('to', ''),
    })


@require_POST
def api_campaign_create(request):
    """Save the campaign; the browser then sends it recipient by recipient
    so the user can watch the progress live."""
    form = CampaignForm(request.POST)
    if not form.is_valid():
        return JsonResponse({'ok': False, 'errors': _form_errors(form)}, status=400)
    campaign = form.save()
    recipients = [c.as_dict() for c in form.cleaned_data['recipients']]
    return JsonResponse({'ok': True, 'campaign': campaign.pk, 'recipients': recipients}, status=201)


@require_POST
def api_campaign_send(request, pk, contact_pk):
    campaign = get_object_or_404(Campaign, pk=pk)
    contact = get_object_or_404(Contact, pk=contact_pk)
    # Never send the same campaign to the same address twice.
    existing = campaign.deliveries.filter(email=contact.email, status=Delivery.SENT).first()
    delivery = existing or send_to_contact(campaign, contact)
    return JsonResponse({
        'ok': delivery.status == Delivery.SENT,
        'email': delivery.email,
        'status': delivery.status,
        'error': delivery.error,
    })


@require_GET
def outbox(request):
    """Show the emails saved by the file-based backend (local demo mode)."""
    return render(request, 'mailer/outbox.html', {
        'emails': read_outbox(limit=30),
        'mail_mode': settings.MAIL_MODE,
    })


@require_GET
def campaign_detail(request, pk):
    campaign = get_object_or_404(Campaign, pk=pk)
    return render(request, 'mailer/campaign_detail.html', {
        'campaign': campaign,
        'deliveries': campaign.deliveries.all(),
    })
