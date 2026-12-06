# Checkout UX improvements — design

Date: 2026-12-06

## Why

Three things make checkout harder than it should be:

1. When a mobile money payment fails or times out, getting to a retry is long and unclear: back to step 4, then out to the order page, then re-enter network and number.
2. On mobile, tapping an input in checkout makes the page jump to the bottom when the keyboard opens, so the customer has to scroll back up to see what they are typing.
3. Step 1 asks for first name, last name and email, which are validated but never sent with the order. Admin already sees the account holder's name and email. What admin cannot see is who an order is *for* when it is a gift.

## Goals

- A failed or unconfirmed payment can be retried in one tap without leaving checkout.
- Focusing a field on mobile keeps that field in view.
- Checkout asks only for what is used. Admin can see the recipient when the order is for someone else.
- Three steps instead of four.

## Non-goals

- Guest checkout, new payment methods, or changes to the payment provider integration.
- Redesigning the order summary, the order confirmation page's own retry form, or the visual style.
- Persisting typed form data across a page refresh.

## Anti-goals

- A retry that can charge twice. The existing safeguards stay: one order per checkout attempt, and the server refuses a new payment request while one is pending, processing or successful.
- Fixing the scroll jump with a guess that hides the symptom on one phone and not others.

## Approaches considered

**Payment retry**

- *Retry inside the payment screen (chosen).* The overlay itself offers the retry. One tap, no navigation. No backend change: `POST /payments/initiate/` already creates a fresh payment once the previous one has failed.
- *Send the customer to the order page and polish its retry form.* Less code in checkout, but it remains the detour that prompted this work.

**Unused name/email fields**

- *Phone only, with an optional "This order is for someone else" toggle revealing a recipient name (chosen).* Most customers see one field.
- *Always-visible recipient name prefilled with the buyer's name.* Simpler, but everyone sees an extra field.

**Steps**

- *Merge the phone into the address screen: three steps (chosen).*
- *Keep four steps with a one-field first step.* A whole screen for one field.

## Design

### Steps

1. **Delivery details** — "Ordering as {account name}" line, delivery phone, optional "This order is for someone else" toggle with recipient name, then saved addresses / province / town / street address / save address (as today).
2. **Delivery method** — unchanged.
3. **Review & Pay** — unchanged, except the "Delivery details" review card has two rows (contact + address, delivery method) with Edit links to the right steps, and shows "For: {recipient name}" when set.

First name, last name and email inputs and their validation are removed from checkout.

Every step change scrolls to the top of the step and moves focus to its heading. A failed Continue focuses the first field with an error.

The mobile order summary shows "Delivery: chosen at step 2" instead of K0.00 until a method is picked (matching the desktop sidebar).

### Recipient name

- Backend: new optional `recipient_name` on `Order` (blank by default, max 100 chars) with a migration; accepted by the order create serializer; returned by the customer order serializers and the admin order serializer. Orders created through WhatsApp leave it blank.
- Frontend: validated with the existing name rule only when the toggle is on; sent only when the toggle is on.
- Shown in the admin orders page next to the customer ("For: …") and on the customer's order confirmation page. Blank means the order is for the account holder; nothing extra is shown.

### Payment retry in place

The payment overlay keeps its four states. Changes:

- **Failed:** shows the reason, then the network (MTN / Airtel switch) and number the prompt was sent to, both editable. Primary button: "Send prompt again". Secondary link: "View order". Retrying calls payment initiation again on the same order and returns to the processing state. The "provider could not authorize" failure shows no retry, only "View order" and the contact-the-store message, as retrying cannot succeed.
- **Unknown / timed out:** primary button "Check again" re-polls the status. If the result is failed, it moves to the failed state above; if success, to success. Secondary link: "View order". No "send again" here, because a prompt may still be live on the phone.
- **Processing:** unchanged, but names the number: "Check 26097… for the prompt".
- Returning to checkout with an order awaiting payment (the banner case) opens straight into the same overlay after a status check, instead of a banner plus a "View order status" button.

The "Check or retry payment" button that returned to step 4 is removed.

### Mobile scroll jump

Cause not yet known. Nothing in the code scrolls on focus. Plan:

1. Reproduce in a mobile browser with the on-screen keyboard (need from the owner: phone and browser, and whether login/register forms do it too).
2. Prime suspect: the sticky header changes shape once the page scrolls past 24px, which the keyboard triggers; check for a layout shift feeding back into scroll. Second suspect: the page shell's `100dvh` minimum height resizing when the keyboard opens in browsers that shrink the layout viewport.
3. Fix the confirmed cause. If it lives in the shared shell or header, the fix applies site-wide.

If it cannot be reproduced without the owner's device, ship the rest and report what was ruled out.

## Testing

- Update `CheckoutValidation.test.ts` for three steps and the removed fields; add cases for the recipient toggle, in-place retry (failed → send again → processing), "check again" from unknown, and no retry on provider-access-denied.
- Backend tests: order creation with and without `recipient_name`; admin serializer includes it.

## Left to the builder

Exact copy, the layout of the retry controls inside the overlay, and whether the overlay's retry form is extracted into its own component.
