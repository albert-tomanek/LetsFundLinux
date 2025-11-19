import json, re
from urllib.request import urlopen, Request
from urllib.parse import urlparse
import urllib

from src.donation_sites import get_donate_site, donate_methods, PaymentMethod

URL_REGEX = r'https?:\/\/(www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b([-a-zA-Z0-9()@:%_\+.~#?&//=]*)'

RED, GREEN, END = '\033[91m', '\033[92m', '\033[0m'

# Test sites
# https://organicmaps.app/donate/
#
# Errors
# https://inkscape.org/support-us/donate/
# https://tuta.com/community#donate
# https://www.blender.org/foundation/donation-payment/

def paypal_button_to_merchant_id(hosted_button_id):
    return None
    # Ok, this leads to PP blocking your IP
    print('\t\tScraping Merchant ID from PayPal button')
    donate_page = urlopen(Request("https://www.paypal.com/donate/?hosted_button_id="+hosted_button_id, data=None, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:134.0) Gecko/20100101 Firefox/134.0'
    }), timeout=5).read().decode('utf-8')

    m = re.search(r'"merchantId":\s?"(\w+)"', donate_page)

    return m.group(1)

def scrape_static_paypal_button(webpage_text):
    # <form action="https://www.paypal.com/cgi-bin/webscr" method="post" name="PPdonateForm">
    #            <input type="hidden" name="cmd" value="_s-xclick">
    #            <input type="hidden" name="hosted_button_id" value="G9BDG2ABR7PYA">

    try:
        
        if 'https://www.paypal.com/cgi-bin/webscr' in webpage_text:
            hosted_button_id = (
                re.search(r'<[^>]*\bname=\"hosted_button_id\"[^>]*\bvalue=\"(\S+)\"[^>]*>', webpage_text) or
                re.search(r'<[^>]*\bvalue=\"(\S+)\"[^>]*\bname=\"hosted_button_id\"[^>]*>', webpage_text)
            )
            if hosted_button_id:
                return [("paypal-merchant", paypal_button_to_merchant_id(hosted_button_id.group(1)))]
    finally:
        return []

def scrape_donation_page(url, this_recursion_depth) -> [(str, str)]:
    # Possible situations:
    # * Page is paypal (wouldn't get to this point)
    # * Redirect to paypal
    # * Redirect to page with paypal link
    # * Page linking to page with paypal link

    r = urlopen(Request(url, data=None, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:134.0) Gecko/20100101 Firefox/134.0'
    }), timeout=5)

    # Page is actually donate site after redirect
    for meth in donate_methods:
        parsed = meth.parse_link(r.url)
        if parsed:
            return [(meth.name, parsed)]

    # Page contains link to donate site
    print(f"\t\tParsing `{r.url}`")
    webpage_text = r.read().decode('utf-8')
    webpage_links = [match.group(1) for match in re.finditer('\"(' + URL_REGEX + ')\"', webpage_text)]

    donate_site_links = []
    for l in webpage_links:
        for meth in donate_methods:
            parsed = meth.parse_link(l)
            if parsed:
                donate_site_links.append((meth.name, parsed))
                break
    donate_site_links += scrape_static_paypal_button(webpage_text)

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
        output.write('[')

        with open('donates.json') as f:
            donate_links = json.load(f)

        for i, (id, donate_link) in enumerate(donate_links.items()):
            if not donate_link:
                continue

            print(f"\tScraping ({i}/{len(donate_links)}):", donate_link)

            if get_donate_site(donate_link):
                print("\t\tConforms, skipping.")    # Don't output an override as an override is not needed
                continue

            # Visit the donation page to scrape it

            try:
                scraped_links = scrape_donation_page(donate_link, 0)

                if scraped_links:
                    print("\t\tFound", ', '.join(t[0] for t in scraped_links))
                    output.write((',' if i > 0 else '') + '\n\t' + json.dumps({"id": id, "funding": dict(scraped_links)}))
                    output.flush()
                else:
                    print(RED+"\t\tNo links found."+END)
            except urllib.error.HTTPError:
                print(RED+'\t\tError loading page, skipping.'+END)
            except urllib.error.URLError:
                print(RED+'\t\tError finding page, skipping.'+END)
            except:
                print(RED+'\t\tError, skipping.'+END)

        output.write('\n]')
