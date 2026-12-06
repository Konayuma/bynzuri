# Checkout UX Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Shorten checkout to three steps, capture an optional recipient name for admin, make a failed or unconfirmed mobile money payment retryable in place, and fix the mobile scroll jump on input focus.

**Architecture:** One optional `recipient_name` column on `Order`, passed through the existing create/admin/customer serializers. `CheckoutPage.vue` drops step 1's unused fields and merges the phone into the address step. The payment overlay markup moves to a presentational `PaymentOverlay.vue`; the page keeps the payment state machine and gains `retryPayment` / `recheckPayment`. No change to the payments backend: `POST /payments/initiate/` already creates a new payment once the previous one failed.

**Tech Stack:** Django REST Framework + pytest (backend); Vue 3 `<script setup>` + TypeScript + Tailwind + Vitest / @vue/test-utils (frontend).

**Spec:** `docs/superpowers/specs/2026-12-06-checkout-ux-design.md`

## Global Constraints

- Work on a branch (`feat/checkout-ux`), not `main`.
- No new dependencies.
- No changes to `backend/apps/payments/`.
- Existing double-charge safeguards stay: `checkout_key` reuse, `createdOrderId` reuse, and the server returning the existing payment while one is `pending`/`processing`/`success`.
- "Send prompt again" is offered only when the last payment is known `failed` (and not `provider_access_denied`) or no payment exists for the order. Never when status is unknown.
- Step labels, exactly: `Details`, `Delivery`, `Payment`. Step titles: `Delivery details`, `Delivery method`, `Review & Pay`.
- Follow existing component patterns (`BaseInput`, `BaseSelect`, `BaseButton`, Tailwind classes already used in the page). 44px minimum tap targets (`min-h-11`).
- Backend tests: `cd backend && pytest apps/orders -q`. Frontend tests: `cd frontend && npx vitest run`. Type check: `cd frontend && npx vue-tsc -b`.

## Review Focus

1. Customer types a recipient name, then switches the "for someone else" toggle off → order is created with a blank recipient. (Task 3 test)
2. Customer double-taps "Send prompt again" → exactly one `initiatePayment` call. (Task 4 test)
3. Retry while the server still holds a `processing` payment (initiate returns the existing one) → overlay goes to processing and polls, does not report a new prompt as failed. (Task 4 test)
4. Returning to checkout with an order created but no payment ever initiated (`getPaymentStatus` 404) → overlay opens in the failed/retry state, not stuck on processing. (Task 4 test)
5. Selecting a saved address that carries a different phone after the customer typed one → the typed phone is overwritten only on an explicit tap of a saved address, never by the automatic default-address load. (Task 3 test)

---

### Task 1: `recipient_name` on orders (backend)

**Files:**
- Modify: `backend/apps/orders/models.py` (after `notes`, line 40)
- Create: `backend/apps/orders/migrations/0005_order_recipient_name.py` (via `makemigrations`)
- Modify: `backend/apps/orders/serializers.py` (`OrderListSerializer`, `OrderCreateSerializer`, `AdminOrderSerializer`, and the detail serializer used by `OrderDetailView` if separate)
- Modify: `backend/apps/orders/views.py:77-83` (`Order.objects.create(...)`)
- Test: `backend/apps/orders/tests/test_orders.py` (class `TestOrderCreation`)

**Interfaces:**
- Produces: `Order.recipient_name: CharField(max_length=100, blank=True, default='')`. `POST /orders/` accepts optional `recipient_name` (string, ≤100, blank allowed, stripped). `recipient_name` appears in responses of `POST /orders/`, `GET /orders/`, `GET /orders/<id>/`, `GET /orders/admin/`.

- [ ] **Step 1: Write the failing tests** in `TestOrderCreation`, reusing the payload shape from `test_create_order_success`:

```python
def test_recipient_name_is_saved_and_returned(self, user):
    self.client.force_authenticate(user=user)
    self._setup_cart(user)
    payload = {**self._order_payload(), 'recipient_name': '  Mutale Banda  '}
    response = self.client.post('/api/orders/', payload, format='json')
    assert response.status_code == status.HTTP_201_CREATED
    assert response.data['recipient_name'] == 'Mutale Banda'
    assert Order.objects.get(id=response.data['id']).recipient_name == 'Mutale Banda'

def test_recipient_name_defaults_to_blank(self, user):
    self.client.force_authenticate(user=user)
    self._setup_cart(user)
    response = self.client.post('/api/orders/', self._order_payload(), format='json')
    assert response.data['recipient_name'] == ''

def test_recipient_name_over_100_chars_is_rejected(self, user):
    self.client.force_authenticate(user=user)
    self._setup_cart(user)
    response = self.client.post('/api/orders/', {**self._order_payload(), 'recipient_name': 'x' * 101}, format='json')
    assert response.status_code == status.HTTP_400_BAD_REQUEST

def test_admin_order_list_includes_recipient_name(self, user):
    # create an order with recipient_name='Mutale Banda', authenticate as staff
    # (same staff setup as test_admin_invalid_pagination_is_not_server_error),
    # GET the admin list URL used in that test
    assert response.data['results'][0]['recipient_name'] == 'Mutale Banda'
```

Add helper `_order_payload(self) -> dict` returning the body `test_create_order_success` posts (and use the same URL that test uses); refactor that test to call it.

- [ ] **Step 2: Run** `cd backend && pytest apps/orders/tests/test_orders.py -q -k recipient` — expected: 4 failures (`KeyError: 'recipient_name'` / 201 instead of 400).
- [ ] **Step 3: Implement.** Add the model field; run `python manage.py makemigrations orders -n order_recipient_name`; add `recipient_name = serializers.CharField(max_length=100, required=False, allow_blank=True, trim_whitespace=True)` to `OrderCreateSerializer`; add `'recipient_name'` to the `fields` of every order read serializer; pass `recipient_name=serializer.validated_data.get('recipient_name', '')` in the view's `Order.objects.create`. Leave `backend/apps/whatsapp/bot.py` untouched (default blank).
- [ ] **Step 4: Run** `cd backend && pytest apps/orders apps/whatsapp -q` — expected: all pass.
- [ ] **Step 5: Commit** `feat(orders): optional recipient name on orders`.

---

### Task 2: Show the recipient in admin and on the order page (frontend)

**Files:**
- Modify: `frontend/src/types/index.ts:87-101` (`Order`)
- Modify: `frontend/src/services/order.service.ts` (`createOrder` data type)
- Modify: `frontend/src/pages/admin/AdminOrdersPage.vue:153` (customer cell, and the order detail view in the same file if it lists customer info)
- Modify: `frontend/src/pages/order/OrderConfirmationPage.vue` (delivery details block)
- Test: `frontend/src/__tests__/pages/` — add to the existing admin orders and order confirmation test files if present; otherwise create `AdminOrdersRecipient.test.ts` and `OrderConfirmationRecipient.test.ts` following the mount/mocking style of `CheckoutValidation.test.ts`.

**Interfaces:**
- Consumes: `recipient_name` in order API responses (Task 1).
- Produces: `Order.recipient_name?: string`; `orderService.createOrder(data)` accepts optional `recipient_name?: string`.

- [ ] **Step 1: Write failing tests:** admin orders page, given an order with `user_name: 'Sepo K'`, `recipient_name: 'Mutale Banda'`, renders text `For: Mutale Banda`; given `recipient_name: ''`, the page text does not contain `For:`. Same two assertions for the order confirmation page.
- [ ] **Step 2: Run** `cd frontend && npx vitest run -t "recipient"` — expected: fail.
- [ ] **Step 3: Implement.** Add the type field and service param. In the admin customer cell, under `order.user_name`, render `<span v-if="order.recipient_name" class="block text-xs text-muted">For: {{ order.recipient_name }}</span>`; since that cell is `hidden md:table-cell`, also show the same line wherever the row/detail shows the delivery address on small screens. On the confirmation page add a `For: {{ order.recipient_name }}` line above the delivery address, `v-if` non-empty.
- [ ] **Step 4: Run** `cd frontend && npx vitest run && npx vue-tsc -b` — expected: pass.
- [ ] **Step 5: Commit** `feat: show order recipient in admin and order page`.

---

### Task 3: Three-step checkout with optional recipient

**Files:**
- Modify: `frontend/src/pages/checkout/CheckoutPage.vue` (script: `form`, `totalSteps`, `stepLabels`, `stepTitle`, `validateStep`, `nextStep`, `prevStep`, `goToStep`, `saveAddress`, `handleSubmit` payload, `onMounted`; template: steps 1–2 merged, review card, mobile summary delivery row, Edit links)
- Test: `frontend/src/__tests__/pages/CheckoutValidation.test.ts`

**Interfaces:**
- Consumes: `orderService.createOrder({ …, recipient_name?: string })` (Task 2).
- Produces (used by Task 4): `totalSteps = 3`; payment step is step `3`; `form` keys are `phone, for_someone_else (boolean), recipient_name, province, town, street_address, delivery_method, payment_method, payment_phone, notes`; function `setStep(step: number): Promise<void>` — sets `currentStep`, awaits `nextTick`, scrolls the step heading into view (`block: 'start'`) and focuses it. Each step's `<h2>` has `ref`/`tabindex="-1"` and `class` including `scroll-mt-24`.

Decisions:
- Step 1 "Delivery details" order: line `Ordering as {first_name last_name}` (fall back to the account email when the name is empty); `#phone`; checkbox `#for_someone_else` labelled `This order is for someone else`; when checked, `BaseInput #recipient_name` labelled `Recipient's name`; then the existing saved-address list, province, town, street address and save-address card unchanged.
- Validation for step 1 = old phone rule + old step-2 rules + (when `for_someone_else`) `recipient_name`: empty → `Enter the recipient's name.`; fails `isValidName` → `Enter a valid name (at least 2 letters).`
- Remove `first_name`, `last_name`, `email` from `form`, validation, template and `onMounted` prefill; remove the now-unused `isEmail` import.
- The per-key `watch` loop that clears `fieldErrors` must tolerate the boolean key.
- `handleSubmit` sends `recipient_name: form.for_someone_else ? form.recipient_name.trim() : undefined`.
- `saveAddress` error text `Enter a valid delivery phone number in Your Details first.` becomes `Enter a valid delivery phone number first.` and validates step 1.
- `nextStep`, `prevStep`, `goToStep` and the review card's Edit buttons all go through `setStep`. After a failed `validateStep`, focus the first element matching `[aria-invalid="true"]` inside the form (after `nextTick`); for `delivery_method` / `payment_method` errors focus the first radio of that group.
- Review card: row 1 `Contact` → `{phone}` plus `· For: {recipient_name}` when set, and the address on a second line, Edit → step 1. Row 2 `Delivery method`, Edit → step 2.
- Mobile summary delivery row and the inline review-step summary: show `Chosen at step 2` until a method is selected or `createdOrder` exists; the desktop sidebar's `Calculated at step 3` becomes `Chosen at step 2`.
- Default-address auto-load in `onMounted` keeps passing `applyPhone` only when the phone is still the account's phone (existing condition); condition `currentStep.value === 1` stays.

- [ ] **Step 1: Rewrite the existing test** `does not advance without valid details and delivery selections` for three steps and add the new cases:

```ts
// step 1 empty → errors, stays on step 1
expect(wrapper.text()).toContain('Enter a Zambian number')
expect(wrapper.text()).toContain('Select a province.')
expect(wrapper.text()).toContain('Step 1 of 3')
expect(wrapper.find('#first_name').exists()).toBe(false)
expect(wrapper.find('#email').exists()).toBe(false)
// fill phone, province, town, street → Continue
expect(wrapper.text()).toContain('Step 2 of 3')
// pick delivery → Continue
expect(wrapper.text()).toContain('Step 3 of 3')
expect(wrapper.text()).toContain('123 Main Street')
```

```ts
it('requires a recipient name only when ordering for someone else', …)
// check #for_someone_else, Continue with empty name
expect(wrapper.text()).toContain("Enter the recipient's name.")
// set #recipient_name 'Mutale Banda', complete checkout with a non-mobile-money stubbed flow
expect(orderService.createOrder).toHaveBeenCalledWith(expect.objectContaining({ recipient_name: 'Mutale Banda' }))

it('does not send a recipient name after the toggle is switched off', …)   // Review Focus 1
// check toggle, type name, uncheck toggle, complete checkout
expect(vi.mocked(orderService.createOrder).mock.calls[0][0].recipient_name).toBeUndefined()

it('focuses the first invalid field when Continue fails', …)
expect(document.activeElement?.id).toBe('phone')

it('moves focus to the step heading on step change', …)
expect(document.activeElement?.textContent).toContain('Delivery method')

it('keeps a typed phone when the default address loads, replaces it when a saved address is tapped', …)   // Review Focus 5
// addressService.getAddresses resolves one default address with phone '260971111111';
// user store phone '260970000000'; type '0972222222' before addresses resolve
expect((wrapper.get('#phone').element as HTMLInputElement).value).toBe('0972222222')
// click the saved address button
expect((wrapper.get('#phone').element as HTMLInputElement).value).toBe('260971111111')

it('shows "Chosen at step 2" for delivery until a method is picked', …)
```

Mock `paymentService` in this file (`vi.mock('@/services/payment.service', …)`) so order placement can be driven; resolve `initiatePayment` with `{ status: 'success' }` for the placement cases. Update the other existing tests in the file for the three-step flow and removed fields.

- [ ] **Step 2: Run** `cd frontend && npx vitest run src/__tests__/pages/CheckoutValidation.test.ts` — expected: the rewritten and new tests fail.
- [ ] **Step 3: Implement** per the decisions above.
- [ ] **Step 4: Run** `cd frontend && npx vitest run && npx vue-tsc -b && npx eslint src/pages/checkout` — expected: pass, no unused imports.
- [ ] **Step 5: Commit** `feat(checkout): three steps, optional recipient, step focus handling`.

---

### Task 4: Retry payment in place

**Files:**
- Create: `frontend/src/components/checkout/PaymentOverlay.vue`
- Modify: `frontend/src/pages/checkout/CheckoutPage.vue` (payment section of `handleSubmit`, `onMounted`, overlay + banner markup)
- Test: `frontend/src/__tests__/components/PaymentOverlay.test.ts` (create), `frontend/src/__tests__/pages/CheckoutPaymentRetry.test.ts` (create)

**Interfaces:**
- Consumes: `paymentService.initiatePayment(orderId, method, phone)`, `getPaymentStatus(orderId)`, `pollPaymentStatus(orderId)` (unchanged); step numbering from Task 3.
- Produces — `PaymentOverlay.vue`, presentational, no service calls:
  - props: `status: 'processing' | 'success' | 'failed' | 'unknown'`, `message: string`, `method: 'mtn_momo' | 'airtel_money'`, `phone: string`, `canRetry: boolean`, `busy: boolean`
  - emits: `retry` with `{ method: string; phone: string }`, `check`, `view-order`
  - keeps `role="dialog" aria-modal="true" aria-label="Payment status"`, `tabindex="-1"`, the `sr-only` live region, and exposes its root element so the page's existing `useDialogFocus` keeps working.
- Produces — in `CheckoutPage.vue`:
  - `runPayment(orderId: string, method: string, phone: string): Promise<void>` — the existing initiate → poll → success/failed/unknown sequence, extracted from `handleSubmit`, guarded by `paymentRun`.
  - `retryPayment(payload: { method: string; phone: string }): Promise<void>` — validates the phone with `isZambianMobileMoneyPhone`, updates `form.payment_method` / `form.payment_phone`, calls `runPayment`. Ignored while a payment call is in flight.
  - `recheckPayment(): Promise<void>` — one `getPaymentStatus`; `success` → success state; `failed` → failed state; `pending`/`processing` → processing state then `pollPaymentStatus`; 404 → failed state with `canRetry`; other error → stays unknown.
  - `canRetryPayment: Ref<boolean>` — true when the last known payment is `failed` without `failure_reason === 'provider_access_denied'`, or no payment exists; false otherwise.

Decisions:
- Overlay, **failed** state: icon + `Payment not completed`; the message; when `canRetry`: MTN / Airtel two-option radio group preselected from `method`, `BaseInput` (`type="tel"`, id `retry_payment_phone`) prefilled from `phone`, inline phone error `Enter a valid Zambian mobile number, for example 0971234567 or +260971234567.`, primary `BaseButton` `Send prompt again` (`:loading="busy"`, disabled while busy), secondary link `View order`. When `!canRetry`: message + `View order` as the primary button only.
- **Unknown** state: heading `We couldn't confirm your payment`; primary `Check again` (`:loading="busy"`); secondary `View order`. No retry form.
- **Processing** message when the provider accepted the request: `Check {phone} for the {MTN|Airtel} prompt and enter your PIN.` Keep the `View order status` link.
- **Success** unchanged (2s redirect).
- Remove the `Check or retry payment` button and the "You have an order awaiting payment" banner. On mount with a restored `createdOrderId`: after loading the order, set `form.payment_method` from `order.payment_method`, open the overlay in `processing` with message `Checking your payment…` and call `recheckPayment()`. The form's submit button label `View order status` case stays as a fallback.
- Retry does not change `order.payment_method` on the server; the payment record carries the method used. Leave as is.

- [ ] **Step 1: Write failing component tests** (`PaymentOverlay.test.ts`):

```ts
it('offers retry with editable network and number when failed and canRetry')
// props: status 'failed', canRetry true, method 'mtn_momo', phone '260971234567'
// change radio to airtel_money, set #retry_payment_phone to '0977654321', click 'Send prompt again'
expect(wrapper.emitted('retry')![0]).toEqual([{ method: 'airtel_money', phone: '0977654321' }])

it('does not emit retry for an invalid number and shows the phone error')
it('shows only View order when failed and canRetry is false')
expect(wrapper.text()).not.toContain('Send prompt again')
it('shows Check again and no retry form when unknown')
expect(wrapper.find('#retry_payment_phone').exists()).toBe(false)
it('disables the primary button while busy')
```

- [ ] **Step 2: Write failing page tests** (`CheckoutPaymentRetry.test.ts`; mock order, payment and address services; helper `reachPaymentAndSubmit(wrapper)` drives steps 1–3 with MTN selected):

```ts
it('retries in place after a failed payment')
// initiatePayment: first { status: 'failed' }, then { status: 'success' }
// click 'Send prompt again'
expect(orderService.createOrder).toHaveBeenCalledTimes(1)
expect(paymentService.initiatePayment).toHaveBeenCalledTimes(2)
expect(wrapper.text()).toContain('Payment Confirmed')

it('sends one request when Send prompt again is double-tapped')            // Review Focus 2
// second initiatePayment returns a pending promise; trigger click twice
expect(paymentService.initiatePayment).toHaveBeenCalledTimes(2)   // 1 original + 1 retry

it('polls instead of failing when retry returns the existing processing payment')   // Review Focus 3
// second initiatePayment → { status: 'processing' }; pollPaymentStatus → { status: 'success' }
expect(paymentService.pollPaymentStatus).toHaveBeenCalled()
expect(wrapper.text()).toContain('Payment Confirmed')

it('offers no retry when the provider denied access')
// initiatePayment → { status: 'failed', failure_reason: 'provider_access_denied' }
expect(wrapper.text()).not.toContain('Send prompt again')

it('Check again moves an unknown payment to failed with retry')
// pollPaymentStatus rejects → unknown; getPaymentStatus → { status: 'failed' }; click 'Check again'
expect(wrapper.text()).toContain('Send prompt again')

it('opens the retry screen when returning to an order with no payment')   // Review Focus 4
// sessionStorage 'bynzuri_checkout_attempt' = { key, orderId: 'o1', userId }; getOrder resolves;
// getPaymentStatus rejects with { response: { status: 404 } }
expect(wrapper.text()).toContain('Send prompt again')
```

- [ ] **Step 3: Run** `cd frontend && npx vitest run src/__tests__/components/PaymentOverlay.test.ts src/__tests__/pages/CheckoutPaymentRetry.test.ts` — expected: fail (component missing).
- [ ] **Step 4: Implement** `PaymentOverlay.vue`, then extract `runPayment` and add `retryPayment`, `recheckPayment`, `canRetryPayment` and the mount-time resume in `CheckoutPage.vue`.
- [ ] **Step 5: Run** `cd frontend && npx vitest run && npx vue-tsc -b && npx eslint src` — expected: pass.
- [ ] **Step 6: Commit** `feat(checkout): retry mobile money payment in place`.

---

### Task 5: Mobile scroll jump on input focus

No code is prescribed; the cause is unknown. This task is an investigation with a required written outcome.

**Files (suspects):** `frontend/src/layouts/AppNavbar.vue` (`onScroll` at ~line 121 toggling `scrolled` at `scrollY > 24`; `.site-header` / `.is-pill` styles ~339–360), `frontend/src/App.vue:125-126` (`min-h-screen min-h-[100dvh]` shell), `frontend/index.html:6` (viewport meta).

- [ ] **Step 1: Reproduce.** Get from the owner: phone, browser (or in-app browser), and whether `/login` or `/register` inputs jump too. Run the dev server and reproduce on that browser, or in Chrome DevTools device mode with the virtual keyboard emulated (Rendering → "Emulate virtual keyboard" where available) / an Android emulator. Record `window.scrollY`, `document.documentElement.scrollHeight` and `visualViewport.height` before and after focusing `#phone`.
- [ ] **Step 2: Bisect.** With the reproduction in hand, test in order: (a) force the header out of its scroll-reactive state (keep `scrolled` false) — does the jump stop? (b) remove `min-h-[100dvh]` from the shell — does it stop? (c) add `interactive-widget=resizes-visual` to the viewport meta — does it stop? Stop at the first that removes the jump and confirm by restoring it.
- [ ] **Step 3: Fix the confirmed cause** with the smallest change (for example: header size change that does not alter document flow height; or hysteresis on the 24px threshold; or the viewport meta). Add a regression test only if the cause is unit-testable (e.g. header state logic).
- [ ] **Step 4: Verify** on the reproducing browser across checkout step 1, login and register: focusing each input keeps it visible above the keyboard, and the page does not jump to the bottom.
- [ ] **Step 5: Commit** `fix: stop page jumping to bottom on mobile input focus`. If it could not be reproduced, commit nothing and report what was tried and ruled out.

---

## Final verification

- [ ] `cd backend && pytest -q` and `cd frontend && npx vitest run && npm run build` all pass.
- [ ] Manual pass in a 390px-wide viewport: complete checkout for self; complete with a recipient and see "For: …" in admin orders and the order page; force a failed payment and retry in place.
