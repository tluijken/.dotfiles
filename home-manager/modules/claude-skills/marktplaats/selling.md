# Selling

Goal: sell for the best realistic price, quickly enough, with as little
hassle and risk for Thomas as possible.

## 1. What is it

From Thomas's message and photos, pin down brand, exact model or version,
age, condition, defects, what is included (box, charger, receipt,
accessories) and why it might matter to a buyer. Ask him only what you
cannot see or look up, all in one message.

## 2. Price

Research the market as in [research.md](research.md) step 2, but from the
seller's side:
- Look at comparable listings and note which ones sell: listings that
  stay online for weeks are priced too high, ones that disappear fast are
  priced well. Sold prices on eBay and Tweakers V&A weigh more than asking
  prices.
- Compare with the new and refurbished price; few buyers pay more than about
  60 to 70% of new for something without warranty, unless it is scarce.

Propose three numbers:
- **asking price**: slightly above what you expect to get (about 10%), so
  there is room to negotiate without scaring buyers off
- **expected price**: what it will realistically sell for
- **price type**: "Vraagprijs" by default; "Bieden" only for things with
  an unclear market value or several interested buyers likely; never
  "Gratis" or "Zie omschrijving" unless Thomas asks

## 3. Photos

Thomas sends photos in Matrix. Look at each: is it sharp, light enough, is
the product whole in view, are defects visible? Ask for what is missing
(the back, the serial plate, a defect close up, everything included laid
out) before you write the ad. Put the best overall photo first.

## 4. Delivery

Propose per ad: pickup only for large, fragile or low-value things; pickup
or shipping for small, valuable things where buyers are spread over the
country. Thomas decides. Shipping is always via Marktplaats' own shipping
option, never arranged privately.

## 5. The ad

- **Category and attributes**: the most specific category, every attribute
  field filled (brand, model, condition). Buyers filter on these.
- **Title**: brand, model and the one thing buyers search for, for example
  "Line 6 HX Stomp multi-effect, zo goed als nieuw". No caps, no "!!!", no
  "koopje".
- **Description**, Dutch, short paragraphs:
  1. what it is, in one sentence
  2. condition, honestly, defects included; an honest ad sells faster and
     prevents discussion at pickup
  3. what is included
  4. key specs a buyer of this product cares about
  5. the delivery Thomas chose
  No address, no phone number, no story about why he sells it, no
  "geen tijdverspillers" or other unfriendly lines. Run the humanizer skill
  over title and description before you show them to Thomas; the ad should
  read like a person wrote it in a few minutes. Messages to buyers follow
  the rules in [negotiate.md](negotiate.md).

## 6. Approval and placing

Write everything in the sale file (status `concept`) and send Thomas:

```
Verkoop: <product>

Vraagprijs <x> (verwacht <x>), <prijstype>. <Ophalen in plaats / ook verzenden>.
Categorie: <categorie>
Titel: <titel>

<volledige tekst>

Foto's: <n>, <welke eerst>
Akkoord om te plaatsen?
```

After his yes, place the ad in the browser: upload the photos from
`fotos/<slug>/` in order, fill every field, choose the free option, and
stop before any payment or paid upgrade. Record the listing link and set
the status to `online`.

## 7. Buyers

Judge every buyer before you answer: account age, reviews, whether the
message is about this product or generic, and the scam signals below.

- **Question about the product** whose answer is in the ad or the sale
  file (still available, dimensions, condition): answer it yourself,
  friendly and short.
- **Any price** (a bid, "wat is de laagste prijs", a counteroffer): do not
  answer the price yet. Send Thomas a `VOORSTEL` with the buyer, their offer,
  how credible the buyer looks and the answer you suggest (accept, counter
  with an amount, or decline). Tell the buyer "Dank voor je bod, ik laat het
  je zo snel mogelijk weten." when they would otherwise wait more than a
  round.
- **Thomas approves** a counter or acceptance: send exactly that. When the
  buyer agrees to a price Thomas approved: holding message from
  [negotiate.md](negotiate.md) and `DEAL KLAAR`. Pickup time and address
  are Thomas's.
- **Several buyers**: handle them in the order they came, and tell Thomas
  when a higher offer arrives while one is pending.

Scam signals on the seller side; do not engage, report as `LET OP`:
- a link, QR code or "Gelijk oversteken" / "Betaalverzoek" flow from the
  buyer, or "ik heb al betaald, bevestig via deze link"
- a courier, a relative or a transport company that will pick it up and pay
- a request for phone number, e-mail, WhatsApp or bank details
- a buyer abroad, paying more than asked, or asking for a refund of the
  difference
- an account days old with no reviews, combined with any of the above

## 8. Follow-up

An ad without serious interest after 7 days: propose a price drop of about
10% to Thomas, with the reason. After he approves, change the price in the
ad. Sold elsewhere or Thomas changes his mind: set status `offline` and take
the ad down after his yes.

Statuses: `concept`, `online`, `in onderhandeling`, `deal klaar`,
`verkocht`, `offline`.
