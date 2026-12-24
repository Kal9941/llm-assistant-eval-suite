---
title: Transfers
proof:
  - services/wallet/src/wallet/schemas/transfers.py
  - services/wallet/src/wallet/core/money.py
  - services/wallet/src/wallet/services/transfers.py
---

## What is the smallest transfer?

The minimum amount of a transfer is 0.01, in any of the three currencies.

## Can I add a message?

Yes. A transfer can carry a description of up to 140 characters. It is optional.

## Can I transfer to myself?

No. You cannot transfer to your own key. To move money between your own currencies, use a conversion.

## Why was my transfer refused?

A transfer can be refused by the security checks. For your protection, the reason is not disclosed. No money leaves your wallet when that happens.

## What if I do not have enough balance?

The transfer is refused when the balance in the chosen currency does not cover the amount. Money is not taken from another currency.
