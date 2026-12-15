from django import template

register = template.Library()


@register.filter
def nombre(value):
    """12500 -> « 12 500 » (espace insécable)."""
    return f"{int(value or 0):,}".replace(",", "\u00a0")


@register.filter
def fcfa(value):
    return f"{nombre(value)}\u00a0FCFA"
