import re
from gi.repository import GObject
from urllib.request import urlopen, Request

from .misc import *

class PaymentMethod(GObject.Object):
    __gtype_name__ = 'PaymentMethod'
    text = GObject.Property(type=str)

    def __init__(self, name=None, text=None, regex=None, unpack=None, make_link=None, launch=None):
        super().__init__()
        self.name = name
        self.regex = re.compile(regex)
        self.unpack = unpack    # Returns the desired part of the regex match
        self._make_link = make_link
        self.launch = launch
        self.props.text = text or name

    @staticmethod
    def compatible(current, target) -> bool:
        if target == 'paypal':
            return current.startswith('paypal-')
        else:
            return current == target

    def parse_link(self, link):   # Returns None if link is not of this method
        try:
            m = self.regex.search(link)
            if m:
                if self.unpack:
                    return self.unpack(m)
                else:
                    return link
        except Exception:
            pass
        return None

    def make_link(self, code):
        if self._make_link:
            return self.make_link(code)
        else:
            return code

def launch_liberapay_donation():
    pass

def launch_paypal_donation(app_list):
    m_name = next(m for m in donate_methods if m.name == 'paypal-name')
    m_button = next(m for m in donate_methods if m.name == 'paypal-button')

    for app in LMIter(app_list):
        url = ''

        if 'paypal-name' in app.props.donate_links:
            url = f"https://paypal.me/{app.props.donate_links['paypal-name']}/${(app.props.contribution / 100):.2f}?currency_code=USD"
        elif 'paypal-button' in app.props.donate_links:
            url = f"https://www.paypal.com/donate/?hosted_button_id={app.props.donate_links['paypal-button']}&amount={(app.props.contribution / 100):.2f}&currency_code=USD"

        if url:
            Gio.AppInfo.launch_default_for_uri(url, None)
        

# Used both by the scraper script and the UI
donate_methods = [
    PaymentMethod(name="paypal", text="via PayPal", regex=r"$-", launch=launch_paypal_donation),
    PaymentMethod(name="paypal-name", regex=r"((paypal\.me\/)|(paypal\.com\/paypalme\/))(\S+?)($|(\?.*$))", unpack=lambda m: m.group(4)),
    PaymentMethod(name="paypal-button", regex=r"(paypal\.com\/donate.*hosted_button_id=)(\S+?)(&|$)", unpack=lambda m: m.group(2)),
    PaymentMethod(name="patreon", regex=r"patreon\.com/"),
    PaymentMethod(name="opencollective", regex=r"opencollective\.com/"),
    PaymentMethod(name="liberapay", text="via LiberaPay", regex=r"liberapay\.com/(?!assets)", launch=launch_liberapay_donation),
    PaymentMethod(name="ko-fi", regex=r"ko-fi\.com/"),
    PaymentMethod(name="kde", regex=r"kde\.org/"),
    PaymentMethod(name="github", regex=r"github\.com/sponsors/"),
    PaymentMethod(name="buymeacoffee", regex=r"buymeacoffee\.com/"),

    PaymentMethod(name="IBAN", regex=r"\b[A-Z]{2}\d\d(?:(?: ?[A-Z\d]{4}){2,6} ?[A-Z\d]{3}|( ?[A-Z\d]{4}){3,7}(?: ?[A-Z\d]{1,2})?)\b"),

    # "custom":      # Used in code if none of the below
    PaymentMethod(name="manual", text="Manually", regex=r"$-", launch=lambda *args: None),
]

def get_donate_site(url):
    for meth in donate_methods:
        if re.findall(meth.regex, url):
            return meth.name
    return None # ="custom"

# def parse_payment_link(link):
#     for meth in donate_methods:
#         if meth.regex.search(link):
#             return meth(link)