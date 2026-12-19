from io import BytesIO
from pathlib import PurePath

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from .document_cache import copies
from .models import Document


MAX_FILE_SIZE = 2 * 1024 * 1024


@require_safe
@login_required
@permission_required("sales.view_document", raise_exception=True)
def document_list(request):
    query = request.GET.get("q", "").strip()[:150]
    documents = Document.objects.visible_to(request.user).defer("content").select_related("owner")
    if query:
        documents = documents.filter(Q(title__icontains=query) | Q(original_name__icontains=query))
    page = Paginator(documents, 25).get_page(request.GET.get("page"))
    return render(request, "sales/document_list.html", {"page": page, "query": query})


class DocumentUploadForm(forms.ModelForm):
    file = forms.FileField(label="Файл")

    class Meta:
        model = Document
        fields = ["title", "file"]

    def clean_file(self):
        uploaded = self.cleaned_data["file"]
        if not 0 < uploaded.size <= MAX_FILE_SIZE:
            raise forms.ValidationError("Выберите файл размером до 2 МБ.")
        extension = PurePath(uploaded.name).suffix.lower()
        if extension == ".pdf":
            valid = uploaded.read(5) == b"%PDF-"
        elif extension == ".txt":
            data = uploaded.read()
            try:
                data.decode("utf-8-sig")
            except UnicodeDecodeError:
                valid = False
            else:
                valid = b"\x00" not in data
        else:
            valid = False
        uploaded.seek(0)
        if not valid:
            raise forms.ValidationError("Загрузите PDF или текстовый файл в UTF-8.")
        return uploaded


@require_http_methods(["GET", "POST"])
@login_required
@permission_required("sales.add_document", raise_exception=True)
def document_upload(request):
    form = DocumentUploadForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
    )
    if request.method == "POST" and form.is_valid():
        document = form.save(commit=False)
        uploaded = form.cleaned_data["file"]
        document.owner = request.user
        document.original_name = uploaded.name
        document.size_bytes = uploaded.size
        if settings.DOCUMENT_STORAGE_IN_DATABASE:
            document.file = ""
            document.content = uploaded.read()
            document.save()
            transaction.on_commit(lambda: copies.prepare(document.pk, document.content))
        else:
            document.file.save(uploaded.name, uploaded, save=False)
            try:
                document.save()
            except Exception:
                document.file.delete(save=False)
                raise
        messages.success(request, "Документ сохранён.")
        return redirect("document_upload")
    recent = Document.objects.visible_to(request.user).defer("content")[:5]
    return render(request, "sales/document_upload.html", {"form": form, "recent_documents": recent})


@require_safe
@login_required
@permission_required("sales.view_document", raise_exception=True)
def document_download(request, pk):
    document = get_object_or_404(Document.objects.visible_to(request.user), pk=pk)
    if document.content is not None:
        original = bytes(document.content)
        data = copies.open(document.pk, original)
        if data is None:
            data = BytesIO(original)
            source = "database"
        else:
            source = "working-copy"
    elif document.file:
        try:
            data = document.file.open("rb")
            source = "local-file"
        except FileNotFoundError as error:
            raise Http404("Файл отсутствует.") from error
    else:
        raise Http404("Файл отсутствует.")
    response = FileResponse(
        data, as_attachment=True, filename=document.original_name,
        content_type="application/octet-stream",
    )
    response["X-Document-Source"] = source
    response["Cache-Control"] = "private, no-store"
    return response
