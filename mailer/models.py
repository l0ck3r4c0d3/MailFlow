from django.db import models


class Contact(models.Model):
    """A single recipient in the mailing list."""

    name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f'{self.name} <{self.email}>'

    @property
    def first_name(self):
        return self.name.split()[0] if self.name.strip() else ''

    def as_dict(self):
        return {'id': self.pk, 'name': self.name, 'email': self.email}


class Campaign(models.Model):
    """One email message template sent to a group of contacts."""

    subject = models.CharField(max_length=200)
    body = models.TextField(help_text='Use {name}, {first_name} and {email} placeholders.')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.subject

    @property
    def sent_count(self):
        return self.deliveries.filter(status=Delivery.SENT).count()

    @property
    def failed_count(self):
        return self.deliveries.filter(status=Delivery.FAILED).count()


class Delivery(models.Model):
    """Result of sending one campaign to one recipient."""

    SENT = 'sent'
    FAILED = 'failed'
    STATUS_CHOICES = [(SENT, 'Sent'), (FAILED, 'Failed')]

    campaign = models.ForeignKey(Campaign, related_name='deliveries', on_delete=models.CASCADE)
    # Name and address are copied so the history stays correct even if the
    # contact is later edited or deleted.
    name = models.CharField(max_length=120)
    email = models.EmailField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES)
    error = models.TextField(blank=True)
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['sent_at']
        verbose_name_plural = 'deliveries'

    def __str__(self):
        return f'{self.email}: {self.status}'
