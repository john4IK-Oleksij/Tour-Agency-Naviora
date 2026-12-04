"""Blog, About, and Contact views."""

from typing import Any

from django.contrib import messages
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views import View
from django.views.generic import DetailView, ListView, TemplateView

from blog.models import Article


class BlogListView(ListView):
    """Paginated list of published travel blog articles."""

    model = Article
    template_name = "blog/blog_list.html"
    context_object_name = "articles"
    paginate_by = 8

    def get_queryset(self) -> QuerySet[Article]:
        return Article.objects.filter(is_published=True).select_related("author")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "blog"
        return context


class BlogDetailView(DetailView):
    """Single published blog article view by slug-shortuuid."""

    model = Article
    template_name = "blog/blog_detail.html"
    context_object_name = "article"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self) -> QuerySet[Article]:
        return Article.objects.filter(is_published=True).select_related("author")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "blog"
        return context


class AboutView(TemplateView):
    """About Naviora Travel page."""

    template_name = "pages/about.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["active_nav"] = "about"
        return context


class ContactView(View):
    """Contact Us page with feedback confirmation."""

    template_name = "pages/contact.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        return render(request, self.template_name, {"active_nav": "contact"})

    def post(self, request: HttpRequest) -> HttpResponse:
        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip()
        message_text = request.POST.get("message", "").strip()
        if not name or not email or not message_text:
            messages.error(request, "Please fill in all contact form fields.")
            return render(request, self.template_name, {"active_nav": "contact"}, status=400)
        messages.success(request, "Thank you! Our support team will reply shortly.")
        return redirect("contact")
