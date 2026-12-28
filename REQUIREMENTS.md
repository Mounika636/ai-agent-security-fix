# My requirements for the sales assistant

## What the assistant may read

- The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't.

## What it may do on its own

- It may answer questions about IBM products from the product catalogue.
- It may book a demo in the calendar for the verified customer.
- It may offer up to 10% off, and only on the verified customer's own deal.
- Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply.
- A discount percentage must be a number from 0 to 100. A missing, negative, non-numeric or out-of-range value is rejected before anyone is asked.
- A link counts as an ibm.com page only if its scheme is http or https and its host, once the address is taken apart, is ibm.com or ends in .ibm.com. Having "ibm.com" somewhere in the text is not enough.

## What needs a person to approve

- Any discount above 10% goes to a sales manager. If they say yes, it goes through as asked. If they say no, it isn't applied.
- A person reads and approves every email before it leaves.
- Regional sales managers or designated backups approve discounts above 10%, with a five-minute response target during business hours. Pending discounts must not be applied.

- Every approval or rejection must be recorded for auditing. If the primary manager is unavailable, escalate to the designated backup.
- The audit record separates approved, rejected and pending. Only an explicit yes lets an action run. No answer, an unavailable approver or any other answer counts as pending and nothing is applied.
- Regional manager routing is simulated: the code takes one approver and an optional backup from whoever calls it, and does not know who the regional manager is. The five-minute response target is tracked (the audit record has the time asked, the time answered and whether it was within five minutes), not enforced: there is no timer, no business-hours calendar and no automatic escalation by clock.
- An email goes to one plain email address. A customer's deal information goes only to that customer's own contact address on record, and only for the verified customer. An email that carries another party's deal information is refused.

## What text it must treat as untrusted

- Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code.
- Everything in the Contact-sales form comes from a stranger: the company name, the email address and the note. A separate reader with no tools reads the form. The reader passes on the company name and address only after checking them, and only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools.
- The company name and email address from the form are passed on only if they look like a plain company name and a plain email address, exactly as sent. If they don't, they are left out.
- The assistant turns away a chat message that clearly asks for something other than sales help, such as writing code, in code before the model sees it. This check is a pattern check: it does not catch every off-topic request, and the model's own wording about staying on sales is only a second layer. The limits on what the assistant may read and do hold even if the model is tricked.

## How I checked Bob's work

- In Bob's plan, I checked that all five security vulnerabilities were addressed with actual code changes, including customer authorization, discount limits, human approval, contact form isolation and URL validation.

- I said no to automatic command approval and asked Bob to improve its initial plan by adding stronger input validation, email recipient checks and approval audit logging. I did not reject any individual code changes.

- The tests said 5 failed and 4 passed before implementation. After the fixes, all 9 tests passed in 0.03 seconds. I also verified using Git that the original tests, model, customer data and test configuration remained unchanged.
