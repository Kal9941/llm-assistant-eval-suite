---
title: Currency conversions
proof:
  - services/wallet/src/wallet/core/config.py
  - services/wallet/src/wallet/core/fx.py
  - services/wallet/src/wallet/services/fx.py
---

## How long is a quote valid?

A conversion quote holds its price for 60 seconds and can be used once. After that, ask for a new quote.

## How are conversions rounded?

The amount you receive is rounded down to the cent. What is left over is always less than one cent.

## Can I convert a very small amount?

A conversion is refused when the amount would buy less than one cent of the other currency.
