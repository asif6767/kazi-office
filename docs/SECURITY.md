# Security notes

## Architecture facts
* Static site; **no server, no database, no authentication**. The attack surface is the browser plus the EmailJS account.
* Personal data entered in forms (names, phone, **NID numbers**, DOB, address) is transmitted to EmailJS → the office mailbox. It is **no longer stored** in the visitor's browser (earlier versions kept applications in `localStorage`; the site now deletes those leftovers on load).

## Controls added
* Content-Security-Policy (`<meta>`): scripts only from self + jsDelivr; connections only to `api.emailjs.com`; no plugins; `base-uri`/`form-action` self. *Limitations:* `'unsafe-inline'` is still required for the legacy inline `onclick`/`style` attributes, and `frame-ancestors` cannot be set from a meta tag (GitHub Pages sets no custom headers). Removing inline handlers would allow a strict CSP (roadmap).
* Third-party script pinned to `@emailjs/browser@4.4.1` with SRI (`sha384`, computed from the npm package; **not compared with the live CDN response — no network access during the audit**).
* All dynamic values rendered via `escH()` (now also escapes `'`); query-string `?id=` is never written into HTML; photo uploads (never delivered, XSS-prone) removed.
* Phone/e-mail/NID/date validation; Bengali digits accepted.

## Must be checked in the EmailJS dashboard (cannot be verified from the repository)
1. **Public key, service id and template id are, by design, visible to every visitor.** Anyone can call the template. Therefore:
   * Restrict allowed origins/domains to the production site.
   * Enable rate limiting and, if offered, reCAPTCHA/bot protection.
   * **The template's "To" address must be fixed in the dashboard.** The client sends `to_email`; if the template uses `{{to_email}}` as the recipient, the service can be abused to e-mail arbitrary people. (The code still sends `to_email` for backward compatibility — remove it once the recipient is fixed in the template.)
2. The destination mailbox (`classr489@gmail.com`) receives NID numbers and dates of birth. Use a dedicated business mailbox with 2-step verification.
3. Confirm the template actually renders the fields used by each form (`form_details`, `service_type`, `applicant_*`, `feedback_*`). Not verified.

## Privacy / data minimisation (needs owner + legal decision)
* The nikah/divorce request forms still ask for both parties' **NID numbers** by e-mail. Recommended: collect NID only at the appointment, not online. Review applicable Bangladeshi data-protection and marriage-registration rules with a lawyer.
* No privacy notice or consent text exists on the site.
