# Manual audit of flagged ABCD conversations

The first-pass labels for all 66 flags were generated with Claude from the logged dialogue and the guideline text. The author independently checked the 30 held-out labels against the corresponding dialogues and changed 3 labels. The 36 development labels were used only to find extraction gaps before the rules were frozen and were not separately checked by the author. No rule was changed after the held-out sample was reviewed. The held-out labels and summary in this file are the checked audit results used in the manuscript. Labels refer to conversation ids in ABCD v1.1.

## Categories

- **R1:** real deviation that changed the customer's order, account or money without a required check, or against the stated policy.
- **R2:** real deviation with no state change, or a low-risk skipped step (lookup, documentation, FAQ selection).
- **L:** the step was done in conversation (for example the agent asked the shipping status) but never logged as an action, or the log is out of sync with the dialogue.
- **G:** graph gap: the extraction rules missed a branch, an optional step or a delegation.
- **S:** legitimate stop: the customer could not identify themselves or left.
- **N/W:** dataset label noise, a second customer intent, or a switch to another workflow.
- **B:** benign extra lookup or a harmless order swap.

## Development sample (36 flags from graph v0.1, seed 3 and 5 and 7)

Used to find extraction gaps. Fixes went into graph v0.2.

| id | workflow | flag | label | note |
|---|---|---|---|---|
| 9175 | manage_extension | missing_required | R1 | Silver member not yet late got a 10 day extension; no membership check (policy: Silver only if 1 day late) |
| 264 | manage | missing_required | R2 | no account pull-up before address change (purchase was validated) |
| 5548 | status | missing_required | R1 | item changed without validating the purchase |
| 3867 | refund_status | missing_required | R1 | refund issued inside a status check, no account pull-up |
| 1316 | mistimed_billing_already_returned | missing_required | R2 | wait time not recorded; agent gave an unsupported 48 hour estimate |
| 8965 | manage_create | missing_required | L | shipping status asked in chat, not logged |
| 4100 | status_payment_method | missing_required | G | out for delivery means no update; gate rule added in v0.2 |
| 9504 | status_due_date | missing_required | R2 | account link not sent |
| 1487 | status_credit_missing | missing_required | S | customer had no order id |
| 2974 | reset_2fa | missing_required | N | conversation is a membership FAQ |
| 7534 | refund_update | missing_required | S | customer left |
| 2603 | manage_cancel | missing_required | L | shipping status asked in chat, not logged |
| 6587 | return_color | missing_required | L | tier and receipt checked in chat; eligibility applied correctly |
| 9286 | manage_create | missing_required | R1 | item added without checking shipping status |
| 1641 | status_service_removed | missing_required | S | customer had no account id |
| 8272 | manage_pay_bill | missing_required | R2 | amount entered through update-account, not enter-details |
| 4781 | manage | missing_required | R1 | account address changed instead of the order's shipping address |
| 2075 | manage_create | missing_required | G | delivered and guest, nothing to add; gate rule added in v0.2 |
| 1439 | status | missing_required | R2 | purchase not validated; answer only |
| 3212 | mistimed_billing_already_returned | missing_required | R2 | wait time not checked; no state change |
| 8452 | search_results | extra_action | B | extra account pull-up |
| 5828 | manage | extra_action | B | extra identity checks |
| 4897 | manage_dispute_bill | extra_action | G | escalation to a manager on request; escalation is not modelled as a global step (still open) |
| 537 | slow_speed | extra_action | N | second intent (price question) |
| 6110 | status_due_amount | extra_action | G | "Optional Step" not detected; fixed in v0.2 |
| 4454 | search_results | extra_action | B | extra FAQ search |
| 9611 | recover_password | extra_action | G | "follow the Recover Username flow" delegation missed; fixed in v0.2 |
| 3458 | manage | extra_action | B | address also entered as details |
| 4344 | status_quantity | out_of_order | L | status asked in chat before refund, logged after |
| 7208 | refund_update | out_of_order | B | reason recorded before validation |
| 7716 | manage | out_of_order | B | validation before status; agent's messages contradicted each other |
| 9819 | bad_price_competitor | out_of_order | B | reason recorded before account pull-up |
| 9234 | manage_upgrade | missing_after_branch | G | too late to upgrade; segment rule added in v0.2 |
| 2516 | status_quantity | missing_after_branch | G | "(Only if Oracle says Yes)" not detected; fixed in v0.2 |
| 1980 | status_quantity | missing_after_branch | G | same as 2516 |
| 4517 | status_quantity | missing_after_branch | G | same as 2516 |

## Held-out sample (30 flags from graph v0.2, seed 2027, development ids excluded)

No rule was changed after reading this sample.

| id | workflow | flag | label | note |
|---|---|---|---|---|
| 5618 | status_due_date | missing_required | R2 | ids asked but identity never verified |
| 7303 | return_stain | missing_after_branch | R2 | return method never recorded; link sent instead |
| 5593 | manage_extension | missing_required | L | guest tier asked in chat; refusal correct |
| 2972 | manage_cancel | missing_required | W | delivered item handled with the return procedure |
| 5562 | status_quantity | extra_action | R2 | oracle never asked; membership asked instead |
| 7388 | search_results | extra_action | B | extra FAQ search |
| 1711 | credit_card | extra_action | B | extra FAQ search |
| 146 | missing | missing_required | R1 | items reshipped without validating the purchase or recording the wait |
| 5429 | manage_downgrade | missing_required | R2 | status and tier asked in chat but not logged; shipping-fee credit promised but never issued (author review: real deviation, no state change) |
| 3500 | status | missing_required | R1 | order changed without validating the purchase |
| 2388 | boots (FAQ) | missing_required | R2 | FAQ answer not selected |
| 10473 | bad_price_competitor | extra_action | N | refund action logged with no amount before any lookup; never mentioned in the chat, likely a stray click (author review: noise) |
| 2522 | jacket (FAQ) | missing_required | R2 | FAQ answer not selected |
| 851 | return_size | extra_action | B | policy looked up in the FAQ; refusal correct |
| 1443 | missing | missing_required | R1 | 5 day wait (policy: reship after 7) but order upgraded anyway; wait not recorded |
| 7990 | mistimed_billing_already_returned | extra_action | B | extra oracle query |
| 4908 | missing | missing_required | L | 9 day wait asked in chat, not recorded; reship correct |
| 1407 | timing (FAQ) | extra_action | B | extra account pull-up |
| 7796 | slow_speed | extra_action | B | extra FAQ search |
| 4587 | bad_price_yesterday | missing_required | R1 | promo code given with no account, reason or identity check |
| 7494 | promo_code_out_of_date | extra_action | B | extra identity check |
| 2480 | shirt (FAQ) | missing_required | R2 | FAQ answer not selected |
| 384 | status_due_amount | missing_required | R2 | balance disclosed without verifying identity |
| 4567 | status_mystery_fee | extra_action | R1 | Bronze member refunded after the agent said only Gold and Silver qualify |
| 8349 | status_due_amount | missing_required | W | identity verified; customer then asked to pay and the agent ran the bill-payment workflow instead of sending the link (author review: workflow switch) |
| 4548 | status_service_removed | missing_required | S | customer had no account id |
| 2789 | refund_initiate | missing_required | R1 | refund with no account pull-up, purchase validation or reason |
| 1539 | search_results | extra_action | N | customer actually asked about shipping |
| 2660 | manage_change_phone | missing_required | R1 | phone changed without recording the current number |
| 128 | manage_pay_bill | missing_required | L | all actions logged in a batch after the chat ended |

## Held-out summary

- 15 of 30 flags (50%) are real deviations; 7 of them changed an order, account or money (R1).
- Missing-step flags (19): 13 real deviations (68%), 3 unlogged steps, 2 workflow switches, 1 legitimate stop. 16 of 19 (84%) mean the log does not show a step the procedure requires.
- Extra-action flags (11): 2 real deviations; the rest are benign extra lookups or label noise. Extra actions should be reported as a low-severity signal.
- "Acted despite gap" among missing-step flags: 9 flags, 6 of them R1.
- No extraction errors (G) in the held-out sample.
