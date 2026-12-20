from django import template

register = template.Library()


@register.filter
def money(value):
    """300000 -> '300 ming', 3000000 -> '3 mln', 3500000 -> '3,5 mln'."""
    try:
        value = int(value)
    except (TypeError, ValueError):
        return value
    if value >= 1_000_000:
        n = value / 1_000_000
        unit = "mln"
    elif value >= 1000:
        n = value / 1000
        unit = "ming"
    else:
        return str(value)
    text = f"{n:.2f}".rstrip("0").rstrip(".").replace(".", ",")
    return f"{text} {unit}"