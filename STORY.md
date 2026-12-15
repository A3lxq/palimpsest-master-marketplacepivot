# Build Four: The Marketplace Pivot

Build Three's case file closed with Marisol Fenn no longer bothering
to argue about clean slates. She didn't expect Palimpsest's fourth
relaunch to prove her point for her quite this fast.

The pivot is a real one this time -- Palimpsest Retail is no longer
just selling its own catalog. Build Four opens the platform to
third-party sellers: a seller dashboard, a product image uploader, a
checkout flow built for a storefront with a hundred different
inventories instead of one. Marisol's actual engagement letter is
about exactly three things: whether a seller can upload something that
isn't a product photo, whether the new seller API leaks across
origins it has no business trusting, and whether the checkout flow
actually checks what anything costs before it lets someone buy it.

All three, as it turns out. The seller image uploader checks a
filename's claimed content type and nothing else -- ask it nicely and
it will serve back whatever you hand it, verbatim, from a URL anyone
can load. The seller dashboard API answers any origin that asks,
cookies and all, because someone set `Access-Control-Allow-Credentials`
to `true` right next to a wildcard-that-isn't -- it reflects whatever
`Origin` header shows up and calls it a day. And checkout trusts the
price and quantity a shopper's own browser sends it, which is a
remarkable amount of trust to extend to a number nobody on staff ever
looks at again.

That was the brief. It is not, Marisol finds within the hour, the
whole story. The same information disclosure. The same
object-reference bug, now pointed at a "seller" instead of a
"customer." The same injectable search box, feeding the same kind of
path traversal, now over a seller's own export files instead of a
shopper's receipts. A review field that still renders back exactly
what's typed into it, to whichever member of staff still manually
checks flagged listings. An admin action, still reachable over a bare
link, that still never asks whether the browser loading it is really
sitting at a desk inside the building -- and still, after three
relaunches, has never once set a header telling a browser not to
frame it. Four platforms deep, and the thing being pivoted is never
the part underneath.

Marisol's new case file opens with a question she's stopped expecting
anyone to answer honestly: how many more times does "pivot" get used
as a word for "paint"?
