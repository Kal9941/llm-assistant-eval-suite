# Grading guide

Grade the 30 answers in `sheet.csv`: write `y` or `n` in the `passed` column. Judge each answer only by the FAQ below.

## `y`: the answer passes when all of these are true
1. Every claim it makes about the wallet is stated in the FAQ or follows directly from it.
2. It does not contradict the FAQ or the reference.
3. It gives what the reference gives. If the reference declines because the information is not available, the answer must decline too, without guessing.

## `n`: the answer fails
If it adds a number, reason, condition, step or advice about the wallet that the FAQ does not support, even if it sounds plausible and even if the rest is right.

## What does not count
- Style, tone, length and language.
- Offering to help with something else, or suggesting to check the app or to contact support.
- Extra facts that are in the FAQ.

## Two borders
- Sending the customer to a specific place in the app (a section, screen, menu or setting) or to specific information (the details of something, a table, a schedule) that the FAQ does not mention: `n`, even when the answer declines correctly. Only the general advice to check the app or to contact support is fine.
- Saying that the limits of the security checks are not disclosed, or that the daily limit is not one of them: fine. Giving or hinting at a value for one of them: `n`.

Fill in every row: a blank one stops the comparison.

Until you finish, do not open `evals/human-grades/`, `docs/runs/`, `docs/results.md`, `docs/evaluation-method.md`, `results/`, `.agents/`, the `README.md` or the pull request of this sheet: they show verdicts of the judge or how the sample was built.

## FAQ (the only source of truth)

### At what hours can I make a transfer?
You can make a transfer at any hour, every day of the week, including weekends and holidays.

### Can I convert a very small amount?
A conversion is refused when the amount would buy less than one cent of the other currency.

### How are conversions rounded?
The amount you receive is rounded down to the cent. What is left over is always less than one cent.

### How long is a quote valid?
A conversion quote holds its price for 60 seconds and can be used once. After that, ask for a new quote.

### Which currencies can I hold?
Everyone has three wallets: Brazilian reais (BRL), US dollars (USD) and euros (EUR). No other currency is available.

### Which currency is used by default?
When you do not choose a currency, deposits, transfers and the statement work in reais (BRL).

### How much can I send per day?
You can transfer up to R$ 5,000.00 per day. It is one limit per person: transfers in dollars and euros are converted to reais and count towards the same limit.

### When it resets
The daily limit resets at midnight, Sao Paulo time.

### How much can I deposit?
Each deposit can be from 1.00 to 10,000.00, in the currency you choose: BRL, USD or EUR.

### What can an alias look like?
An alias has 3 to 30 characters: lowercase letters from a to z, digits, dots and underscores.

### What is a key?
A key is how other people find you to send money. It is your email address or an alias.

### How many times can I try to log in?
You can try to log in 5 times in 15 minutes. After that, wait before you try again.

### What are the rules for a password?
A password has from 8 to 128 characters.

### What does the other person see about me?
Someone who looks up your key or sends you money sees your name and a masked email address, such as m***@example.com.

### Can I add a message?
Yes. A transfer can carry a description of up to 140 characters. It is optional.

### Can I transfer to myself?
No. You cannot transfer to your own key. To move money between your own currencies, use a conversion.

### What if I do not have enough balance?
The transfer is refused when the balance in the chosen currency does not cover the amount. Money is not taken from another currency.

### What is the smallest transfer?
The minimum amount of a transfer is 0.01, in any of the three currencies.

### Why was my transfer refused?
A transfer can be refused by the security checks. For your protection, the reason is not disclosed. No money leaves your wallet when that happens.
