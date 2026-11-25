# Iliad – Implementation Status (as of 25 Nov 2026)

## Completed Slices (verified end-to-end)

| Slice | Feature | Key Evidence |
| ------- | --------- | -------------- |
| 8 | Hierarchical Registry (Zones) | Upper / Middle / Lower zones created; house assigned to zone |
| 9 | Frozen Baseline | Active baseline KES 75,000 / 400 houses frozen |
| 10 | KES 50 KRA Remittance Split | Charge 500 → kra_amount 50 + local_amount 450 |
| 11 | Automated Arrears Reminders + Re-send STK | Recipient resolution, skip rules, mock send, 90 s STK cooldown |
| 12 | Incident Outcome Tracking | closed_at, follow_up_notes, ob_number; close endpoint |
| 13 | Guard Reliability Controls | Check-in / check-out, active shifts, double-check-in blocked |
| 14 | Fee Calculation against Baseline | 90k collection → fee 2,250; 60k → fee 0 (15 % share) |
| 15 | Layer-2 Packet Hardening | Restricted packet endpoint + closed-incident immutability |

## Core Invariants Now Enforced in Code

- Funds never touch the platform (STK still goes to association Paybill)
- One active baseline per estate; immutable once frozen
- KRA 50 / local split calculated at charge creation
- Vacant houses and houses with no payable resident are skipped on reminders
- Closed incidents are immutable
- Layer-2 evidence visible only to privileged roles
- Guard can have only one open shift at a time

## Still Open / Next Candidates

- Configurable fee parameters (share rate, floor, ceiling per estate)
- Automatic monthly collection summation for fee engine
- Small data clean-ups (accidental "string" zone)
- Real SMS / WhatsApp delivery for reminders
- Full PDF Layer-2 packet generation
- Guard captain / police roles 
