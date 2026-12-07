from django.core.paginator import Paginator


def paginate(request, queryset, per_page=10):
    page = Paginator(queryset, per_page).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return {"page_obj": page, "query_params": params.urlencode()}


class DataMixin:
    title_page = "Технопрокат"
    paginate_by = 10
    extra_context = None

    def get_mixin_context(self, context, **kwargs):
        params = self.request.GET.copy()
        params.pop("page", None)
        context.update(title=self.title_page, query_params=params.urlencode())
        context.update(self.extra_context or {})
        context.update(kwargs)
        return context

    def get_context_data(self, **kwargs):
        return self.get_mixin_context(super().get_context_data(**kwargs))

    def paginate_queryset(self, queryset, page_size):
        paginator = self.get_paginator(queryset, page_size)
        page = paginator.get_page(self.request.GET.get("page"))
        return paginator, page, page.object_list, page.has_other_pages()
