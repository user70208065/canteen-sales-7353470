from django import forms
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from .models import Feedback


class FeedbackForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ["name", "email", "message"]
        widgets = {"message": forms.Textarea(attrs={"rows": 5, "maxlength": 2000})}


@require_http_methods(["GET", "POST"])
def feedback_create(request):
    form = FeedbackForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("feedback_received")
    return render(request, "sales/feedback.html", {"form": form})


@require_safe
def feedback_received(request):
    return render(request, "sales/feedback_received.html")
