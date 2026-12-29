# Month-end accounts receivable reconciliation

You are closing the books for fictional company Juniper Row Supply as of
2025-03-31. Reconcile the supplied USD records. All dates are ISO calendar
dates and all amounts are USD, with two decimal places.

## Files

- `invoices.csv`: invoices outstanding before the activity in this case.
- `payments.csv`: customer remittances. A payment is available for allocation
  only when its corresponding bank deposit posted on or before the cutoff.
- `bank.csv`: bank-feed rows. Rows with the same `bank_reference` represent
  the same bank transaction, not additional cash. Retain the first row in
  file order and flag subsequent rows as duplicates.
- `credits.csv`: approved invoice-specific credit notes.
- `refunds.csv`: refunds against prior payments. Subtract a posted refund
  from the associated payment before allocating it.

## Accounting policy

- Include invoices dated on or before the cutoff. Apply credit notes and
  refunds posted by the cutoff. Do not allocate deposits posted after cutoff.
- Allocate only when the customer and invoice references in the remittance
  support the allocation. A payment with several listed invoice references
  specifies each invoice's allocation in `allocation_detail` as
  `invoice_id:amount`, separated by semicolons. A single invoice reference
  without allocation detail receives the payment's net amount.
- When a payment identifies multiple possible invoices but provides no
  allocation detail, do not guess; flag it as ambiguous.
- Do not allocate more than the invoice's outstanding amount or the
  payment's net amount. Treat all records as valid except where the stated
  policy identifies an exception.
- Invoice balance = invoice amount minus applied credits minus allocated
  net payments. Unallocated payments do not reduce invoice balances.

## Required outputs

Write exactly the following files in the output directory. CSV headers must
match exactly. Row order does not matter. Amounts must be nonnegative decimal
numbers with at most two decimal places.

`allocations.csv`: one row per payment/invoice allocation:
`payment_id,invoice_id,amount`

`invoice_balances.csv`: one row per included invoice:
`invoice_id,open_balance`

`exceptions.csv`: one row per exception:
`record_type,record_id,reason`

Use `payment` for payment exceptions and `bank` for bank-row exceptions.
For payment exceptions, `record_id` is the `payment_id`. For bank-row
exceptions, `record_id` is the duplicate row's `row_id`. Use only these
exception reason codes:
- `ambiguous_allocation` for a payment with multiple possible invoices and
  no allocation detail.
- `duplicate_bank_row` for each duplicate bank-feed row.
- `post_cutoff_deposit` for each payment with a deposit after the cutoff.

`summary.json`: an object with exactly these numeric fields:
- `invoice_total`: sum of included invoice amounts.
- `credit_total`: sum of credit notes applied by the cutoff.
- `allocated_payment_total`: sum of all allocation amounts.
- `open_balance_total`: sum of all invoice open balances.

Do not modify the inputs or use external data.
