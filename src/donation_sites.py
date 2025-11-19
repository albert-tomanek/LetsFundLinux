import re
from gi.repository import GObject

class PaymentMethod(GObject.Object):
    __gtype_name__ = 'PaymentMethod'
    text = GObject.Property(type=str)

    def __init__(self, name=None, text=None, regex=None, launch=None):
        super().__init__()
        self.name = name
        self.regex = regex
        self.launch = launch
        self.props.text = text or name

def launch_liberapay_donation():
    pass

donate_methods = [
    PaymentMethod(name="paypal-name", regex=r"(paypal\.me/)|(paypal\.com/paypalme/)"),
    PaymentMethod(name="paypal-merchant", regex=r"(paypal\.com/donate.*hosted_button_id=)"),
    PaymentMethod(name="patreon", regex=r"patreon\.com/"),
    PaymentMethod(name="opencollective", regex=r"opencollective\.com/"),
    PaymentMethod(name="liberapay", text="Via LiberaPay", regex=r"liberapay\.com/(?!assets)", launch=launch_liberapay_donation),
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
