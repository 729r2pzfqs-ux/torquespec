"""Printable-version call-to-action boxes linking to the WorkshopCharts Etsy listings.

One box per page at most. `cta_for(url)` returns the box for a site path or ''.
Listing ids are Etsy listing ids; https://www.etsy.com/listing/<id> only works once the
listing is published.
"""
from html import escape

SHOP = 'https://www.etsy.com/shop/WorkshopCharts'
IMG_BASE = '/assets/printables'

# key: (listing id, image file stem, title, one-line description)
PRODUCTS = {
    'poster': ('4632868889', 'torque-poster', 'Automotive Torque Specs Poster, 18×24',
               'Typical torque for 30 common fasteners, lug nuts by vehicle class and service torques by maker, for the garage wall.'),
    'cards': ('4632875436', 'lug-nut-cards', 'Lug Nut Torque Cards, 19 makes',
              'Lug nut torque by model plus common service torques for 19 car brands, on 6×4 cards for the glovebox.'),
    'conv': ('4632869549', 'conversion-card', 'Torque Conversion and Socket Card, 6×4',
             'N·m, ft·lb and in·lb conversions plus wrench and socket sizes, on one pocket card.'),
    'bundle': ('4632869985', 'bundle', 'Mechanic Torque Chart Bundle',
               'The torque specs poster, the 19 lug nut cards and the conversion card in one download, '
               'for less than buying them separately.'),
}
BUNDLE = 'bundle'
# (match, product key): match is an exact path ('/x/') or a prefix ending in '*'
RULES = [
    ('/', 'bundle'),
    ('/torque/', 'poster'), ('/torque/axle-nut/', 'poster'), ('/torque/caliper-bolt/', 'poster'),
    ('/torque/flywheel/', 'poster'), ('/torque/head-bolt/', 'poster'), ('/torque/oil-drain-plug/', 'poster'),
    ('/torque/rocker-arm/', 'poster'), ('/torque/spark-plug/', 'poster'), ('/torque/valve-cover/', 'poster'),
    ('/guides/automotive-torque-specs/', 'poster'),
    ('/lug-nuts/*', 'cards'), ('/guides/wheel-lug-nut-torque/', 'cards'),
    ('/convert/*', 'conv'),
]


def _href(listing_id):
    return f'https://www.etsy.com/listing/{listing_id}'


def render(key):
    lid, img, title, desc = PRODUCTS[key]
    if key == BUNDLE:
        second = f'<a class="wc-s" href="{SHOP}" target="_blank" rel="noopener">See every chart in the shop</a>'
    else:
        blid = PRODUCTS[BUNDLE][0]
        second = (f'<a class="wc-s" href="{_href(blid)}" target="_blank" rel="noopener">'
                  'Or get all three charts in the bundle</a>')
    return ('<aside class="wc-cta" aria-label="Printable version">'
            f'<img src="{IMG_BASE}/{img}.webp" alt="{escape(title)}" width="480" height="360" loading="lazy">'
            '<div><p class="wc-k">Printable version</p>'
            f'<p class="wc-t">{escape(title)}</p>'
            f'<p class="wc-d">{escape(desc)} Instant PDF download from our Etsy shop.</p>'
            f'<p class="wc-a"><a class="wc-b" href="{_href(lid)}" target="_blank" rel="noopener">Get it on Etsy</a>'
            f'{second}</p></div></aside>')


def product_for(path):
    for match, key in RULES:
        if match.endswith('*'):
            if path.startswith(match[:-1]):
                return key
        elif path == match:
            return key
    return None


def cta_for(path):
    key = product_for(path)
    return render(key) if key else ''
