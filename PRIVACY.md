# Privacy, Consent & Legal Scope

**Read this before running, modifying, or deploying CRS.**

## What this software is

CRS is an **educational reference implementation**. It was built to demonstrate how a
consent-based facial-recognition system is engineered: detection, embeddings, similarity
search, encrypted biometric storage, RBAC, digital consent, audit logging, and a
decision-support UI.

It is intended to be run by a developer **on themselves, locally, with their own
webcam**, to learn how the pipeline behaves.

## What this software is NOT

It is **not** a product for identifying members of the public. Pointing it at a camera
that captures people who have not given explicit, informed, signed consent — customers in
a shop, students in a school, visitors, passers-by — is **out of scope and unsupported.**

## Why this matters (Australia / Victoria)

A face template (an embedding) is **biometric information**, which is **"sensitive
information"** under the **Privacy Act 1988 (Cth)** and the **Australian Privacy
Principles (APPs)**.

- **APP 3.3** generally prohibits collecting sensitive information **without consent**.
- Recognition inherently requires *collecting and computing* a face before you know who
  someone is. A camera that scans everyone in view therefore collects the biometrics of
  **non-consenting people** — and consent obtained *after* capture does not cure that.
- In **November 2024 the OAIC determined that Bunnings breached the Privacy Act** by
  using facial recognition to scan customers against a database, despite a stated
  security purpose. Kmart was investigated for similar practices.

If facial-recognition technology is ever used in a setting involving **minors** (e.g. a
school), the privacy and child-safeguarding obligations are significantly greater again.

## The consent model implemented here

The code enforces a **consent-first** posture by design:

1. **No automatic enrolment, ever.** Enrolment is always a deliberate staff action.
2. Enrolment requires an explicit **opt-in and a digital signature**, captured with a
   timestamp and the responsible staff member's ID, and written to the audit log.
3. **Consent withdrawal** and **full data deletion** are first-class workflows.
4. A **5-year retention policy** auto-purges expired records.
5. **Raw embeddings are encrypted at rest** (AES-256-GCM) and are **never** returned to
   the frontend or written to logs.
6. Every privacy-relevant action is **audit-logged** (who, when, what, IP, target).

## Before any real-world deployment

This repository does **not** constitute legal advice or a compliance sign-off. Before
using facial recognition on any real person other than a consenting self-test subject,
you must at minimum:

- Complete a **Privacy Impact Assessment**.
- Establish a lawful basis and a genuine, informed **consent mechanism that precedes
  collection**.
- Publish a privacy notice, and provide access/correction/deletion rights.
- Take advice from a qualified privacy professional on APP compliance (and, where minors
  or employees are involved, the additional obligations that apply).

The maintainers provide this code for learning and accept no responsibility for unlawful
deployment.
