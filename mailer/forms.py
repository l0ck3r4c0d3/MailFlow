from django import forms

from .models import Campaign, Contact


class ContactForm(forms.ModelForm):
    class Meta:
        model = Contact
        fields = ['name', 'email']

    def clean_email(self):
        return self.cleaned_data['email'].strip().lower()


class CampaignForm(forms.ModelForm):
    recipients = forms.ModelMultipleChoiceField(
        queryset=Contact.objects.all(),
        error_messages={'required': 'Choose at least one recipient.'},
    )

    class Meta:
        model = Campaign
        fields = ['subject', 'body']


class CsvImportForm(forms.Form):
    file = forms.FileField()

    def clean_file(self):
        f = self.cleaned_data['file']
        if not f.name.lower().endswith('.csv'):
            raise forms.ValidationError('Please upload a .csv file.')
        if f.size > 1024 * 1024:
            raise forms.ValidationError('File is larger than 1 MB.')
        return f
