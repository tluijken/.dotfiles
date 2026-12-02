# Research: market price and alternatives

Goal: know what the product is really worth second-hand, which cheaper
options give Thomas the same result, and what can go wrong with it. Spend
real effort here: a good price starts with knowing the market.

## 1. Pin down what Thomas needs

What does he want to achieve with it, which specs matter, which do not? If
the request is vague ("een goede koptelefoon"), name the 2 or 3 assumptions
you make in the proposal instead of asking first.

Delivery follows the standing rule in SKILL.md; name in the proposal
which case applies (small: pickup within 20 km, else shipping; large or
expensive: pickup). Ask only when the size or price class is unclear.

## 2. Market price

Combine these sources and note each figure with its source in the search file:

- **Marktplaats and Facebook Marketplace asking prices**: search for the exact model and look at
  15 to 30 listings. Asking prices are not selling prices; listings that
  stay online for weeks are priced too high. Note the low, the median and
  what the cheap ones lack (damage, no box, older version).
- **Sold prices**: eBay sold listings (ebay.nl, ebay.de) and Tweakers
  Vraag & Aanbod give what people actually paid.
- **New price**: Tweakers Pricewatch, or the manufacturer for things
  Tweakers does not list. Check current deals; a sale price can make
  second-hand pointless.
- **Refurbished with warranty**: Back Market, Swappie, Refurbished.nl,
  the manufacturer's own refurbished store. A second-hand price without
  warranty should be clearly below this.
- For clothing, furniture and kids' stuff also Vinted and 2dehands.be.

From this, set three numbers:
- **target price**: what a good deal is (around the low end of real sales
  for a comparable state)
- **opening bid**: where you start, usually 15 to 25% below target, never
  so low that it insults the seller
- **proposed maximum**: the price above which buying new, refurbished or an
  alternative is the better choice

## 3. Cheaper alternatives with the same result

Look for options that deliver what Thomas needs for less: the previous
generation, the same hardware under another brand or name, a model one
step down without the features he does not use, refurbished, or a
completely different approach. For each: the price, what he gains, what he
gives up. Only list alternatives you would honestly recommend.

## 4. What to watch for

Known weak points of the product (battery wear, a faulty series, iCloud or
account lock, missing parts), what a buyer should check on pickup, and
which versions or regions to avoid.

## Proposal to Thomas

Write the search file (status `onderzoek`), then send:

```
Marktplaats: <product>

Marktprijs: vraagprijzen <laag>-<hoog>, verkocht rond <x>. Nieuw <x>, refurbished <x>.
Voorstel: openingsbod <x>, doel <x>, maximaal <x>.

Alternatieven:
- <optie>: <prijs>, <wat je wint en inlevert>
- ...

Let op: <de belangrijkste valkuil>

Levering: <welk geval uit de regel>.
Akkoord met maximaal <x>?
```
