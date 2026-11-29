# Iliad – Build Status & Architecture

**Project:** Iliad – constitutional governance + financial engine for residents’ associations  
**Pilot target:** KRA Infill A Branch (Komarock, Nairobi)  
**Last updated:** 29 Nov 2026

---

## Verified capabilities (backend)

| # | Capability | Status | Evidence |
|---|------------|--------|----------|
| 1 | Hierarchical Registry (Estate → Zone → House) | Done | Zones Upper/Middle/Lower; house assignment |
| 2 | Frozen Baseline | Done | Active baseline KES 75 000 / 400 houses |
| 3 | KES 50 KRA Remittance Split | Done | Charge 500 → 50 + 450; 6 older charges back-filled |
| 4 | Automated Arrears Reminders | Done | Recipient resolution, skip rules, mock channel, 90 s STK cooldown |
| 5 | Incident Outcome Tracking | Done | closed_at, follow_up_notes, ob_number |
| 6 | Guard Reliability Controls | Done | Check-in/out, active shifts, double-check-in blocked |
| 7 | Fee Calculation vs Baseline | Done | Configurable share rate / floor / ceiling |
| 8 | Automatic Collection Summation | Done | Sum payments → fee calc |
| 9 | Layer-2 Evidence Packet | Done | Restricted endpoint + closed-incident immutability |
| 10 | Zone soft-delete | Done | Accidental "string" zone deactivated |
| 11 | Fee Invoice Records | Done | Create / list / status (draft → issued) |
| 12 | Auto fee invoice from payments | Done | Endpoint creates draft invoice from payment sum |

---

## Core architectural decisions

- Modular monolith (FastAPI + SQLAlchemy 2.0 async + Alembic)
- **Funds never touch the platform** – STK goes to association Paybill
- Constitutional invariants enforced in the service layer
- Flat module layout: `registry`, `financial`, `incident`, `alerts`
- JWT + role checks
- Proof-first development: claim → design → code → verify before next slice

---

## What is deliberately not done yet

- Real SMS / WhatsApp delivery
- Full PDF Layer-2 packets
- Guard captain / police roles
- Automated pytest suite (manual verification complete)
- Frontend (next)

---

## How this was built

Every feature followed the same discipline:

1. Formulate precise claim + invariants + success conditions  
2. Design minimal schema / endpoints  
3. Generate complete, copy-pasteable code  
4. Execute on laptop → paste results  
5. Verify against the original claim before moving on  

This produced a system that is small, auditable, and ready to be shown.

---

## Open-source intent

This repository is intended to be open-sourced.  
The goal is a transparent, auditable engine for residents’ associations that keeps money off-platform and makes every important state change inspectable.