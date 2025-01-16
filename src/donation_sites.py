import re

donate_sites = {
    # "custom":      # Used in code if none of the below

    "paypal": r"(paypal\.me/)|(paypal\.com/paypalme/)|(paypal\.com/donate.*hosted_button_id=)",
    "patreon": r"patreon\.com/",
    "opencollective": r"opencollective\.com/",
    "liberapay": r"liberapay\.com/(?!assets)",
    "ko-fi": r"ko-fi\.com/",
    "kde": r"kde\.org/",
    "github": r"github\.com/sponsors/",
    "buymeacoffee": r"buymeacoffee\.com/",

    "IBAN": r"\b[A-Z]{2}\d\d(?:(?: ?[A-Z\d]{4}){2,6} ?[A-Z\d]{3}|( ?[A-Z\d]{4}){3,7}(?: ?[A-Z\d]{1,2})?)\b"
}

def get_donate_site(url):
    for site, pat in donate_sites.items():
        if re.findall(pat, url):
            return site
    return None # ="custom"
