import json, re
from urllib.request import urlopen, Request
from urllib.parse import urlparse
import urllib

URL_REGEX = r'https?:\/\/(www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b([-a-zA-Z0-9()@:%_\+.~#?&//=]*)'

RED, GREEN, END = '\033[91m', '\033[92m', '\033[0m'

# Test sites
# https://organicmaps.app/donate/
#
# Errors
# https://inkscape.org/support-us/donate/
# https://tuta.com/community#donate
# https://www.blender.org/foundation/donation-payment/

donate_sites = {
    # "custom"      # Used in code if none of the below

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
    return None

def scrape_static_paypal_button(webpage_text):
    # <form action="https://www.paypal.com/cgi-bin/webscr" method="post" name="PPdonateForm">
    #            <input type="hidden" name="cmd" value="_s-xclick">
    #            <input type="hidden" name="hosted_button_id" value="G9BDG2ABR7PYA">

    if 'https://www.paypal.com/cgi-bin/webscr' in webpage_text:
        paypal_no = (
            re.search(r'<[^>]*\bname=\"hosted_button_id\"[^>]*\bvalue=\"(\S+)\"[^>]*>', webpage_text) or
            re.search(r'<[^>]*\bvalue=\"(\S+)\"[^>]*\bname=\"hosted_button_id\"[^>]*>', webpage_text)
        )
        if paypal_no:
            return [("paypal", "https://www.paypal.com/donate/?hosted_button_id="+paypal_no.group(1))]
    return []

def scrape_donation_page(url, this_recursion_depth) -> [(str, str)]:
    # Possible situations:
    # * Page is paypal (wouldn't get to this point)
    # * Redirect to paypal
    # * Redirect to page with paypal link
    # * Page linking to page with paypal link

    r = urlopen(Request(url, data=None, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:134.0) Gecko/20100101 Firefox/134.0'
    }))

    # Page is donate site (after redirect)
    if get_donate_site(r.url):
        return [(get_donate_site(r.url), r.url)]

    # Page contains link to donate site
    print(f"\t\tParsing `{r.url}`")
    webpage_text = r.read().decode('utf-8')
    webpage_links = [match.group(1) for match in re.finditer('\"(' + URL_REGEX + ')\"', webpage_text)]

    donate_site_links = [(get_donate_site(l), l) for l in webpage_links if get_donate_site(l)] + scrape_static_paypal_button(webpage_text)

    if donate_site_links:
        return donate_site_links

    if this_recursion_depth < 1:    # Only follow links once
        intra_site_links = [l for l in webpage_links if urlparse(l).netloc == urlparse(url).netloc]

        for url2 in intra_site_links:
            print(f"\t\tFollowing link `{url2}`")
            return scrape_donation_page(url2, this_recursion_depth + 1)
    
    return []

if __name__ == "__main__":
    with open('apps.scraped.json', 'w+') as output:
        output.write('[\n')

        with open('donates.json') as f:
            donate_links = json.load(f)

        for i, (id, donate_link) in enumerate(donate_links.items()):
            if not donate_link:
                continue

            print(f"\tScraping ({i}/{len(donate_links)}):", donate_link)

            if get_donate_site(donate_link):
                print("\t\tConforms, skipping.")    # Don't output an override as an override is not needed
                # output.write('\t' + json.dumps({"id": id, "funding": {get_donate_site(donate_link): donate_link}}) + ',\n')
                continue

            # Visit the donation page to scrape it
            
            try:
                scraped_links = scrape_donation_page(donate_link, 0)

                if scraped_links:
                    print("\t\tFound", ', '.join(t[0] for t in scraped_links))
                    output.write('\t' + json.dumps({"id": id, "funding": dict(scraped_links)}) + ',\n')
                    output.flush()
                else:
                    print(RED+"\t\tNo links found."+END)
            except urllib.error.HTTPError:
                print(RED+'\t\tError loading page, skipping.'+END)
            except urllib.error.URLError:
                print(RED+'\t\tError finding page, skipping.'+END)
            except:
                print(RED+'\t\tError, skipping.'+END)

        output.write(']\n')