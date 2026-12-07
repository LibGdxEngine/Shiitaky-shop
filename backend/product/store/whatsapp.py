"""
Builds the Arabic order message the customer hands to WhatsApp, from saved order data only.
"""

from decimal import Decimal
from urllib.parse import quote

import phonenumbers

CURRENCY = 'ج.م'
SEPARATOR = '———'
# Some Android intents and browsers truncate long URLs; past this the item list is collapsed.
MAX_URL_LENGTH = 2000
COLLAPSED_ITEM_LINES = 8
ELLIPSIS = '…'
TRUNCATE_STEP = 10
MIN_NAME_LENGTH = 20

# Left-to-right isolate, so a phone, reference or email keeps its order inside RTL text.
LRI, PDI = '⁦', '⁩'


def ltr(value):
    return f'{LRI}{value}{PDI}'


def money(value):
    value = Decimal(value)
    if value == value.to_integral_value():
        return str(int(value))
    return f'{value.quantize(Decimal("0.01"))}'


def display_phone(e164):
    try:
        return phonenumbers.format_number(
            phonenumbers.parse(e164, None), phonenumbers.PhoneNumberFormat.INTERNATIONAL,
        )
    except phonenumbers.NumberParseException:
        return e164


def item_line(index, item):
    on_sale = item.regular_price_snapshot > item.unit_price
    price = f'{money(item.unit_price)} {CURRENCY}'
    if on_sale:
        price += f' (بدل {money(item.regular_price_snapshot)})'
    return f'{index}) {item.name_snapshot} × {item.quantity} — {price} = {money(item.line_total)} {CURRENCY}'


def build_message(order, items, *, collapse_after=None, address=None, notes=None, name=None, with_email=True):
    lines = ['طلب جديد من موقع شيتاكي', f'رقم الطلب: {ltr(order.reference)}', SEPARATOR]
    shown = items if collapse_after is None else items[:collapse_after]
    lines += [item_line(index, item) for index, item in enumerate(shown, start=1)]
    hidden = len(items) - len(shown)
    if hidden:
        lines.append(f'+ {hidden} منتجات أخرى (التفاصيل محفوظة في الطلب {ltr(order.reference)})')
    lines.append(SEPARATOR)
    if order.shipping_waived:
        lines.append(f'الإجمالي: {money(order.total)} {CURRENCY}  (الشحن مجاني)')
    elif order.shipping_fee:
        lines.append(
            f'الإجمالي: {money(order.total)} {CURRENCY}  (شامل الشحن: {money(order.shipping_fee)} {CURRENCY})'
        )
    else:
        lines.append(f'الإجمالي: {money(order.total)} {CURRENCY}  (+ الشحن: يتأكد في مكالمة التأكيد)')
    lines += [
        f'الاسم: {order.customer_name if name is None else name}',
        f'الموبايل: {ltr(display_phone(order.phone))}',
        f'الدولة/المدينة: {order.country_name} — {order.city_name}',
    ]
    if order.email and with_email:
        lines.append(f'الإيميل: {ltr(order.email)}')
    address = order.address if address is None else address
    notes = order.notes if notes is None else notes
    lines.append(f'العنوان: {address}')
    if notes:
        lines.append(f'ملاحظات: {notes}')
    lines.append('الدفع: كاش عند الاستلام')
    return '\n'.join(lines)


def whatsapp_url(number, message):
    digits = ''.join(ch for ch in str(number) if ch.isdigit())
    return f'https://wa.me/{digits}?text={quote(message, safe="")}'


def _shortened(text, length):
    return text if len(text) <= length else text[:length].rstrip() + ELLIPSIS


def compose(order, items, number):
    """
    Returns ``(message, url)`` with ``len(url) <= MAX_URL_LENGTH`` for any realistic order.

    Past the limit, item lines collapse first (after the 8th, then progressively fewer), then the
    notes and the address are shortened with an ellipsis, then the name (down to 20 characters), then
    the email line is dropped and, as a last resort, the name is shortened further. The reference,
    total and phone are always kept, and the full order always stays on the saved record.
    """
    def attempt(**options):
        message = build_message(order, items, **options)
        return message, whatsapp_url(number, message)

    message, url = attempt()
    if len(url) <= MAX_URL_LENGTH:
        return message, url

    shown = min(COLLAPSED_ITEM_LINES, len(items) - 1)
    while shown >= 0:
        message, url = attempt(collapse_after=shown)
        if len(url) <= MAX_URL_LENGTH:
            return message, url
        shown -= 1

    collapse_after = 0 if items else None
    notes, address = order.notes, order.address
    for field in ('notes', 'address'):
        length = len(notes if field == 'notes' else address)
        while length > 0:
            length = max(0, length - TRUNCATE_STEP)
            if field == 'notes':
                notes = _shortened(order.notes, length)
            else:
                address = _shortened(order.address, length)
            message, url = attempt(collapse_after=collapse_after, address=address, notes=notes)
            if len(url) <= MAX_URL_LENGTH:
                return message, url

    options = {'collapse_after': collapse_after, 'address': address, 'notes': notes}
    name, with_email = order.customer_name, True
    for floor in (MIN_NAME_LENGTH, 0):
        length = len(name)
        while length > floor:
            length = max(floor, length - TRUNCATE_STEP)
            name = _shortened(order.customer_name, length)
            message, url = attempt(**options, name=name, with_email=with_email)
            if len(url) <= MAX_URL_LENGTH:
                return message, url
        if floor and with_email:
            with_email = False
            message, url = attempt(**options, name=name, with_email=False)
            if len(url) <= MAX_URL_LENGTH:
                return message, url
    return message, url
