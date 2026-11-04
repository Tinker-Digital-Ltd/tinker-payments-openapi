const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { TinkerPayments, errors } = require(path.resolve(__dirname, '../../../tinker-payments-node-sdk/dist'));
const f = JSON.parse(fs.readFileSync(process.env.TINKER_LOCAL_FIXTURE, 'utf8'));
assert.ok(['127.0.0.1', 'localhost'].includes(new URL(f.url).hostname), 'Only a loopback backend fixture is allowed');
const client = new TinkerPayments('public', 'secret', { baseUrl: f.url });
(async () => {
  const tx = client.transactions(), payouts = client.payouts();
  if (process.env.TINKER_LOCAL_STAGE === 'verify') {
    assert.equal((await payouts.get(f.payout_id)).status, 'paid');
    assert.equal((await payouts.get(f.rejected_payout_id)).status, 'rejected');
    console.log('{}'); return;
  }
  const refundBody = { amount: 100, reason: 'requested_by_customer' };
  const refund = await tx.refund(f.paid_payment_id, refundBody, 'refund');
  assert.equal(refund.refund.status, 'pending_review');
  assert.equal((await tx.refund(f.paid_payment_id, refundBody, 'refund')).replayed, true);
  assert.equal((await tx.refunds(f.paid_payment_id)).refunds[0].id, refund.refund.id);
  assert.equal((await tx.getRefund(f.paid_payment_id, refund.refund.id)).id, refund.refund.id);
  const methods = await payouts.methods();
  assert.ok(methods.some(m => m.id === f.payout_method_id && m.is_verified && m.masked_destination === '****7890'));
  const quote = await payouts.quote({ payout_method_id: f.payout_method_id, amount: 100, currency: 'JPY' });
  assert.equal(quote.fee_amount, 2); assert.equal(quote.net_amount, 98);
  const body = { payout_method_id: f.payout_method_id, amount: 100, currency: 'JPY', expected_fee_amount: quote.fee_amount };
  const payout = await payouts.requestPayout(body, 'payout');
  const replay = await payouts.requestPayout(body, 'payout');
  assert.equal(replay.replayed, true); assert.equal(replay.withdrawal.id, payout.withdrawal.id);
  const reject = await payouts.requestPayout(body, 'reject');
  assert.equal((await payouts.list({ status: 'pending_approval', currency: 'JPY', per_page: 10 })).pagination.total, 2);
  assert.equal((await payouts.get(payout.withdrawal.id)).status, 'pending_approval');
  const cancellation = await tx.cancelCheckout(f.unpaid_payment_id, { reason: 'Customer left checkout' }, 'cancel');
  assert.equal(cancellation.cancellation.status, 'cancelled');
  assert.equal((await tx.cancellations(f.unpaid_payment_id)).cancellations[0].id, cancellation.cancellation.id);
  assert.equal((await tx.getCancellation(f.unpaid_payment_id, cancellation.cancellation.id)).status, 'cancelled');
  await assert.rejects(tx.cancelCheckout(f.unsupported_payment_id, { reason: 'Customer left checkout' }, 'unsupported'), e => {
    assert.ok(e instanceof errors.ApiError); assert.equal(e.httpStatus, 422);
    assert.equal(e.errorCode, 'FEATURE_NOT_SUPPORTED');
    assert.equal(e.details.error.details.gateway, "paystack"); assert.equal(e.details.error.details.feature, "checkout_cancellation"); return true;
  });
  assert.equal((await tx.cancelCheckout(f.unknown_payment_id, { reason: 'Customer left checkout' }, 'unknown')).cancellation.status, 'outcome_unknown');
  const futurepay = (await tx.capabilities()).providers.find(p => p.gateway === 'futurepay');
  assert.ok(futurepay && futurepay.capabilities.pay_checkout === 'native' && futurepay.capabilities.checkout_cancellation === 'unavailable');
  const initiated = await tx.initiate({ amount: 100, currency: 'KES', gateway: 'futurepay', merchantReference: 'local-futurepay', returnUrl: 'https://example.com/return' });
  assert.equal(initiated.initiationData.paymentReference, 'fp-1');
  assert.equal((await tx.query({ reference: 'fp-1', gateway: 'futurepay' })).status, 'success');
  console.log(JSON.stringify({ refund_id: refund.refund.id, payout_id: payout.withdrawal.id, rejected_payout_id: reject.withdrawal.id }));
})().catch(error => { console.error(error); process.exitCode = 1; });
