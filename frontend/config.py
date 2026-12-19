import os
from decimal import Decimal

from fastapi.templating import Jinja2Templates

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR = os.path.join(BASE_DIR, "static")

_port = os.getenv("PORT", "8000")
API_URL = os.getenv("API_URL", f"http://127.0.0.1:{_port}/api").rstrip("/")

templates = Jinja2Templates(directory=TEMPLATES_DIR)


def format_rupiah(value: Decimal | int | float | str | None) -> str:
    """Format nilai numerik menjadi format Rupiah tanpa desimal (contoh: Rp150.000)."""
    if value is None:
        return "-"
    amount = int(Decimal(str(value)))
    return "Rp" + f"{amount:,}".replace(",", ".")


templates.env.filters["rupiah"] = format_rupiah
