# Retail price provider review

Reviewed on 2026-12-05. Provider status is deliberately `manual_only` unless a
documented free feed/API or explicit permission for automated price collection
has been verified. A robots.txt `Allow` rule is not treated as permission to
collect or republish prices. No provider below has an adapter, and fetch
requests for these providers do not contact retailer websites.

| Provider | Status | Evidence and limitations |
| --- | --- | --- |
| DMart | `manual_only` | [robots.txt](https://www.dmart.in/robots.txt) allows broad access but disallows `/pdp/`. The attempted [terms-and-conditions](https://www.dmart.in/terms-and-conditions) and `/terms` pages returned 404. No documented free price feed/API or explicit automation permission was verified. Public pages are not treated as permission. |
| Reliance Smart | `manual_only` | Reviewed Reliance Retail's [terms](https://www.relianceretail.com/terms-and-conditions.html), which describe platform use and intellectual-property protections but do not grant automated price collection. [Reliance Retail robots.txt](https://www.relianceretail.com/robots.txt) returned 404; the reviewed `reliancesmart.in` host did not resolve. No documented free price feed/API or explicit permission was verified. Reliance Smart is not assumed to be interchangeable with JioMart. |
| BigBasket | `manual_only` | [robots.txt](https://www.bigbasket.com/robots.txt) disallows product detail routes including `/p/`, `/product/`, and `/ps/`; it allows some other routes, but that is not collection or republication authorization. The attempted [terms page](https://www.bigbasket.com/terms-and-conditions/) repeatedly redirected and could not be reviewed. No documented free price feed/API or explicit permission was verified. No internal page-data routes are used. |
| JioMart | `manual_only` | [robots.txt](https://www.jiomart.com/robots.txt) disallows `/api/` and `/ext/` routes, as well as search/filter routes. The [terms page](https://www.jiomart.com/page/terms-and-conditions) was reachable, but no explicit permission for automated product-price collection was verified. No undocumented internal API or public-page extraction is used. |

These findings are a conservative implementation decision, not a legal
opinion. Re-review the linked terms and access policies before changing any
provider to `operational`. If a retailer supplies written authorization or a
documented permitted free feed, record the evidence and limits here before
registering an adapter.
