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

class PaymentLink:
    def __init__(self, url):
        self.url = url

    def __repr__(self):
        return f'{self.__class__.__name__}("{self.url}")'

    @classmethod
    def launch_donation(cls, links):  # links is a Gtk.ListModel of AppRecords, all containing an instance of Self at .donate_links[cls.name]
        raise NotImplementedError

    @staticmethod
    def parse(link, else_custom=False):
        for site in donate_link_types:
            if site.regex.search(link) != None:
                return site(link)
        return Custom(link) if else_custom else None

class Patreon(PaymentLink):
    sitename = "patreon"
    regex = re.compile(r"patreon\.com/")

class OpenCollective(PaymentLink):
    sitename = "opencollective"
    regex = re.compile(r"opencollective\.com/")

class LiberaPay(PaymentLink):
    sitename = "liberapay"
    regex = re.compile(r"liberapay\.com/(?!assets)")
    text  = "via LiberaPay"

    @classmethod
    def launch_donation(cls, links):
        pass

class KoFi(PaymentLink):
    sitename = "ko-fi"
    regex = re.compile(r"ko-fi\.com/")

class KDE(PaymentLink):
    sitename = "kde"
    regex = re.compile(r"kde\.org/")

class GitHub(PaymentLink):
    sitename = "github"
    regex = re.compile(r"github\.com/sponsors/")

class BuyMeACoffee(PaymentLink):
    sitename = "buymeacoffee"
    regex = re.compile(r"buymeacoffee\.com/")

class IBAN(PaymentLink):
    sitename = "IBAN"
    regex = re.compile(r"\b[A-Z]{2}\d\d(?:(?: ?[A-Z\d]{4}){2,6} ?[A-Z\d]{3}|( ?[A-Z\d]{4}){3,7}(?: ?[A-Z\d]{1,2})?)\b")

class Custom(PaymentLink):
    sitename = "custom"
    regex = re.compile(r"$-")
    text  = "Manually"

    @classmethod
    def launch_donation(cls, links):
        pass

# Used both by the scraper script and the UI
donate_link_types = donate_methods = [
    # PaymentMethod(name="paypal", text="via PayPal", regex=r"$-", launch=launch_paypal_donation),
    # PaymentMethod(name="paypal-name", regex=r"((paypal\.me\/)|(paypal\.com\/paypalme\/))(\S+?)($|(\?.*$))", unpack=lambda m: m.group(4)),
    # PaymentMethod(name="paypal-button", regex=r"(paypal\.com\/donate.*hosted_button_id=)(\S+?)(&|$)", unpack=lambda m: m.group(2)),
    Patreon,
    OpenCollective,
    LiberaPay,
    KoFi,
    KDE,
    GitHub,
    BuyMeACoffee,

    IBAN,
    Custom,
]
