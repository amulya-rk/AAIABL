# Payment Confirmation Delays and Failed Charges Policy

## Overview
When an online payment is processed, there can occasionally be a delay between the payment gateway debiting your account or card and our order management system receiving the confirmation webhook.

## Expected Timeframes
- Standard bank credit/debit card transactions typically confirm within 5 to 15 minutes.
- Net banking, UPI, and digital wallet transactions may take up to 30 minutes to synchronize during high-traffic periods.
- International transactions can take up to 2 hours for fraud risk validation and currency clearing.

## What to Do If Your Order Is Not Confirmed
1. Check your email for an automated payment acknowledgement or receipt from our gateway.
2. Verify if the money was debited from your bank or card account.
3. Allow up to 30 minutes for the status to change from `payment_pending` to `confirmed`.
4. If your order remains in `payment_pending` after 30 minutes:
   - Provide your Order ID (e.g., #4821) and transaction reference number.
   - Our automated system will check the gateway status immediately.
   - If the payment was unsuccessful or orphaned, a refund will automatically initiate within 24 hours.
5. If money was deducted twice, our finance team will reconcile the duplicate charge and issue an automatic reversal to your original payment method within 3 to 5 business days.
