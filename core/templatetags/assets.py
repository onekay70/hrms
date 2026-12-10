"""Tag templat untuk URL fail statik dengan versi automatik."""
import os

from django import template
from django.contrib.staticfiles import finders
from django.templatetags.static import static

register = template.Library()


@register.simple_tag
def asset(path):
    """{% asset 'core/style.css' %} -> /static/core/style.css?v=<masa ubah fail>.

    Pelayar ambil salinan baru bila fail berubah. Tiada nombor versi manual.
    """
    url = static(path)
    try:
        return f"{url}?v={int(os.path.getmtime(finders.find(path)))}"
    except (OSError, TypeError):  # fail tidak dijumpai atau hilang
        return url
