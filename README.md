# AQS Cyber: hosted scanner

The project now lives in [aiquantsecurity](https://github.com/christionk9-del/aiquantsecurity). Its `AGENTS.md` has the rules and its `docs/CHANGELOG.md` has the change record. This is a separate Node version of the scan with a web server, kept as an option for hosting the full scan. Its scoring differs from `passive_scorecard.py`, so do not send a company results from both.

A free scan that shows a company how exposed its public email, website and AI footprint look to an AI-assisted attacker. Node 22 or later, no dependencies.

## Run

    npm start                          # website on http://localhost:3000
    npm run report -- company.com      # writes reports/company.com.html
    npm test

The website shows the grade and findings, then asks for an email before showing the fix list. Leads are added to `data/leads.jsonl`. The report command makes a complete, self-contained page to send to a company.

## Settings (environment variables)

| Name | Purpose |
| --- | --- |
| `PUBLIC_URL` | Your site address. Added to every scan request so owners can identify you. Set before going live. |
| `CONTACT_EMAIL` | Opt-outs, privacy requests and enquiries. Set before going live. |
| `POSTAL_ADDRESS` | Shown on the scanner page. |
| `BOOKING_URL` | "Book a call" link (https only). |
| `BRAND_NAME` | Replaces "AQS Cyber" on pages. |
| `TRUST_PROXY=1` | Set only behind exactly one reverse proxy, so rate limits use the visitor's address. |
| `PORT`, `DATA_DIR` | Default to 3000 and `./data`. Use persistent storage for `DATA_DIR`. |

Serve it over HTTPS. Rate limits and cached scans are in memory, so run one instance.

## What it is allowed to do

Every scan is limited to public DNS records, a crt.sh certificate log lookup, and ordinary requests for the home page, robots.txt and security.txt. Keep it that way for companies that have not given written permission. Do not add port scans, guessed paths, logins, form submissions, vulnerability probes or messages to chat assistants to the free scan.

Add domains that opt out to `opt-out.txt`. It takes effect at once and also covers subdomains.

## Before contacting companies

This is not legal advice. Have a lawyer check the rules where you and your recipients are.

- Computer misuse laws turn on unauthorised access. This design stays with public pages and records, which lowers that risk but does not remove it everywhere.
- Cold email has its own rules, such as CAN-SPAM in the US, PECR and UK GDPR in the UK, CASL in Canada, and national rules in the EU. Some require consent first.
- Send a company its own results privately. Do not publish them or say the company "is hackable" or "was breached".
- Never make help with a finding depend on payment. If a possible live key turns up, tell the security contact at once, separately from any sales message.
