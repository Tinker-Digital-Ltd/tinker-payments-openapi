<?php
declare(strict_types=1);
require dirname(__DIR__, 3).'/tinker-pay-php-sdk/vendor/autoload.php';
use Tinker\TinkerPayments;
use Tinker\Model\DTO\RefundRequest;
use Tinker\Model\DTO\PayoutRequest;
use Tinker\Model\DTO\CancellationRequest;
use Tinker\Model\DTO\InitiatePaymentRequest;
use Tinker\Model\DTO\QueryPaymentRequest;
use Tinker\Exception\ApiException;
function check(bool $ok): void { if (!$ok) { throw new RuntimeException('SDK local acceptance assertion failed'); } }
$f = json_decode(file_get_contents(getenv('TINKER_LOCAL_FIXTURE')), true, flags: JSON_THROW_ON_ERROR);
check(in_array(parse_url($f['url'], PHP_URL_HOST), ['127.0.0.1', 'localhost'], true));
$client = new TinkerPayments('public', 'secret', baseUrl: $f['url']);
$tx = $client->transactions(); $payouts = $client->payouts();
if ('verify' === getenv('TINKER_LOCAL_STAGE')) {
    check('paid' === $payouts->get($f['payout_id'])->getStatus());
    check('rejected' === $payouts->get($f['rejected_payout_id'])->getStatus());
    echo "{}\n"; exit;
}
$body = new RefundRequest('requested_by_customer', 100);
$refund = $tx->refund($f['paid_payment_id'], $body, 'refund');
check('pending_review' === $refund->refund->getStatus());
check($tx->refund($f['paid_payment_id'], $body, 'refund')->replayed);
check($tx->refunds($f['paid_payment_id'])['refunds'][0]['id'] === $refund->refund->getId());
check($tx->getRefund($f['paid_payment_id'], $refund->refund->getId())->getId() === $refund->refund->getId());
$found = false;
foreach ($payouts->methods() as $method) { if ($method['id'] === $f['payout_method_id']) { $found = $method['is_verified'] && '****7890' === $method['masked_destination']; } }
check($found);
$quote = $payouts->quote($f['payout_method_id'], 100, 'JPY');
check(2.0 === (float) $quote['fee_amount'] && 98.0 === (float) $quote['net_amount']);
$body = new PayoutRequest($f['payout_method_id'], 100, 'JPY', (float) $quote['fee_amount']);
$payout = $payouts->requestPayout($body, 'payout');
$replay = $payouts->requestPayout($body, 'payout');
check($replay->replayed && $replay->withdrawal->getId() === $payout->withdrawal->getId());
$reject = $payouts->requestPayout($body, 'reject');
check(2 === $payouts->list(['status' => 'pending_approval', 'currency' => 'JPY', 'per_page' => 10])['pagination']['total']);
check('pending_approval' === $payouts->get($payout->withdrawal->getId())->getStatus());
$body = new CancellationRequest('Customer left checkout');
$cancellation = $tx->cancelCheckout($f['unpaid_payment_id'], $body, 'cancel');
check('cancelled' === $cancellation->cancellation->getStatus());
check($tx->cancellations($f['unpaid_payment_id'])['cancellations'][0]['id'] === $cancellation->cancellation->getId());
check('cancelled' === $tx->getCancellation($f['unpaid_payment_id'], $cancellation->cancellation->getId())->getStatus());
try { $tx->cancelCheckout($f['unsupported_payment_id'], $body, 'unsupported'); throw new RuntimeException('Unsupported provider accepted'); }
catch (ApiException $error) { check(422 === $error->httpStatus && 'FEATURE_NOT_SUPPORTED' === $error->errorCode); check('paystack' === $error->details['gateway'] && 'checkout_cancellation' === $error->details['feature']); }
check('outcome_unknown' === $tx->cancelCheckout($f['unknown_payment_id'], $body, 'unknown')->cancellation->getStatus());
$futurepay = array_values(array_filter($tx->capabilities()['providers'], fn ($p) => 'futurepay' === $p['gateway']))[0] ?? [];
check('native' === ($futurepay["capabilities"]["pay_checkout"] ?? null) && 'unavailable' === ($futurepay['capabilities']['checkout_cancellation'] ?? null));
check('fp-1' === $tx->initiate(new InitiatePaymentRequest(100.0, 'KES', 'futurepay', 'local-futurepay', 'https://example.com/return'))->getInitiationData()->paymentReference);
check($tx->query(new QueryPaymentRequest('fp-1', 'futurepay'))->isSuccessful());
echo json_encode(['refund_id' => $refund->refund->getId(), 'payout_id' => $payout->withdrawal->getId(), 'rejected_payout_id' => $reject->withdrawal->getId()], JSON_THROW_ON_ERROR)."\n";
