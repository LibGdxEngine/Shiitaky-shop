from html.parser import HTMLParser
from urllib.parse import urlsplit

import nh3
from django.utils.text import slugify

ALLOWED_TAGS = {
    'p', 'h2', 'h3', 'h4', 'ul', 'ol', 'li', 'strong', 'em', 'b', 'i', 'a', 'br',
    'blockquote', 'img', 'figure', 'figcaption',
}
ALLOWED_ATTRIBUTES = {
    'a': {'href', 'title'},
    'img': {'src', 'alt', 'width', 'height'},
}
URL_SCHEMES = {'http', 'https', 'mailto', 'tel'}
BLOCKED_HOST = 'shiitakee.com'


def _host(url):
    try:
        return (urlsplit(url).hostname or '').lower()
    except ValueError:
        return ''


def _is_blocked_link(href):
    host = _host(href)
    return host == BLOCKED_HOST or host.endswith('.' + BLOCKED_HOST)


def _is_on_site_image(src):
    # Only same-origin paths (our /media) may be embedded; absolute and protocol-relative URLs are off-site.
    if not src:
        return False
    try:
        return not urlsplit(src).netloc and src.startswith('/')
    except ValueError:
        return False


class _SiteLinkFilter(HTMLParser):
    """
    Re-emits already-sanitised HTML, unwrapping links to the old shop and dropping off-site images.
    """

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out = []
        self.unwrapped = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == 'a':
            blocked = _is_blocked_link(attributes.get('href') or '')
            self.unwrapped.append(blocked)
            if blocked:
                return
        if tag == 'img' and not _is_on_site_image(attributes.get('src')):
            return
        self.out.append(self.get_starttag_text())

    handle_startendtag = handle_starttag

    def handle_endtag(self, tag):
        if tag == 'a' and self.unwrapped and self.unwrapped.pop():
            return
        self.out.append(f'</{tag}>')

    def handle_data(self, data):
        self.out.append(data)

    def handle_entityref(self, name):
        self.out.append(f'&{name};')

    def handle_charref(self, name):
        self.out.append(f'&#{name};')


def sanitize(html):
    """
    Cleans admin or imported rich text down to the storefront allowlist. Links to shiitakee.com
    become plain text and off-site images are dropped, so nothing leaves the site (FC1).
    """
    if not html:
        return ''
    cleaned = nh3.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        link_rel='noopener nofollow',
        url_schemes=URL_SCHEMES,
    )
    parser = _SiteLinkFilter()
    parser.feed(cleaned)
    parser.close()
    return ''.join(parser.out)


def unique_slug(instance, value, field='slug'):
    """
    Returns slugify(value) with Arabic kept, suffixed -2, -3, ... until no other row uses it.
    """
    max_length = instance._meta.get_field(field).max_length
    base = slugify(value, allow_unicode=True)[:max_length].strip('-') or 'item'
    queryset = type(instance)._default_manager.all()
    if instance.pk and not instance._state.adding:
        queryset = queryset.exclude(pk=instance.pk)
    candidate, counter = base, 2
    while queryset.filter(**{field: candidate}).exists():
        suffix = f'-{counter}'
        candidate = base[: max_length - len(suffix)] + suffix
        counter += 1
    return candidate
