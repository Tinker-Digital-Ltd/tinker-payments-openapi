# frozen_string_literal: true

$LOAD_PATH.unshift(File.expand_path('../../../tinker-pay-ruby-sdk/lib', __dir__))
require 'tinker'
require 'json'
require 'uri'

def check(ok)
  raise 'SDK local acceptance assertion failed' unless ok
end

f = JSON.parse(File.read(ENV.fetch('TINKER_LOCAL_FIXTURE')))
check(%w[127.0.0.1 localhost].include?(URI(f.fetch('url')).host))
client = Tinker::Payments.new(api_public_key: 'public', api_secret_key: 'secret', base_url: f.fetch('url'))
tx = client.transactions
payouts = client.payouts
if ENV.fetch('TINKER_LOCAL_STAGE') == 'verify'
  check(payouts.get(f.fetch('payout_id')).status == 'paid')
  check(payouts.get(f.fetch('rejected_payout_id')).status == 'rejected')
  puts '{}'
  exit
end
body = Tinker::Model::Dto::RefundRequest.new(reason: 'requested_by_customer', amount: 100)
refund = tx.refund(f.fetch('paid_payment_id'), body, 'refund')
check(refund.refund.status == 'pending_review')
check(tx.refund(f.fetch('paid_payment_id'), body, 'refund').replayed)
check(tx.refunds(f.fetch('paid_payment_id'))['refunds'][0]['id'] == refund.refund.id)
check(tx.get_refund(f.fetch('paid_payment_id'), refund.refund.id).id == refund.refund.id)
check(payouts.methods.any? { |method| method['id'] == f['payout_method_id'] && method['is_verified'] && method['masked_destination'] == '****7890' })
quote = payouts.quote(payout_method_id: f.fetch('payout_method_id'), amount: 100, currency: 'JPY')
check(quote['fee_amount'] == 2 && quote['net_amount'] == 98)
body = Tinker::Model::Dto::PayoutRequest.new(payout_method_id: f.fetch('payout_method_id'), amount: 100, currency: 'JPY', expected_fee_amount: quote['fee_amount'])
payout = payouts.request_payout(body, 'payout')
replay = payouts.request_payout(body, 'payout')
check(replay.replayed && replay.withdrawal.id == payout.withdrawal.id)
reject = payouts.request_payout(body, 'reject')
check(payouts.list(status: 'pending_approval', currency: 'JPY', per_page: 10)['pagination']['total'] == 2)
check(payouts.get(payout.withdrawal.id).status == 'pending_approval')
body = Tinker::Model::Dto::CancellationRequest.new(reason: 'Customer left checkout')
cancellation = tx.cancel_checkout(f.fetch('unpaid_payment_id'), body, 'cancel')
check(cancellation.cancellation.status == 'cancelled')
check(tx.cancellations(f.fetch('unpaid_payment_id'))['cancellations'][0]['id'] == cancellation.cancellation.id)
check(tx.get_cancellation(f.fetch('unpaid_payment_id'), cancellation.cancellation.id).status == 'cancelled')
begin
  tx.cancel_checkout(f.fetch('unsupported_payment_id'), body, 'unsupported')
  raise 'Unsupported provider accepted'
rescue Tinker::Exception::ApiException => e
  check(e.http_status == 422 && e.error_code == 'FEATURE_NOT_SUPPORTED')
  check(e.details['error']['details']['gateway'] == 'paystack' && e.details['error']['details']['feature'] == 'checkout_cancellation')
end
check(tx.cancel_checkout(f.fetch('unknown_payment_id'), body, 'unknown').cancellation.status == 'outcome_unknown')
futurepay = tx.capabilities['providers'].find { |p| p['gateway'] == 'futurepay' }
check(futurepay && futurepay["capabilities"]["pay_checkout"] == 'native' && futurepay['capabilities']['checkout_cancellation'] == 'unavailable')
initiated = tx.initiate(Tinker::Model::Dto::InitiatePaymentRequestDto.new(amount: 100.0, currency: 'KES', gateway: 'futurepay', merchant_reference: 'local-futurepay', return_url: 'https://example.com/return'))
check(initiated.initiation_data.payment_reference == 'fp-1')
check(tx.query(Tinker::Model::Dto::QueryPaymentRequestDto.new(payment_reference: 'fp-1', gateway: 'futurepay')).successful?)
puts JSON.generate(refund_id: refund.refund.id, payout_id: payout.withdrawal.id, rejected_payout_id: reject.withdrawal.id)
