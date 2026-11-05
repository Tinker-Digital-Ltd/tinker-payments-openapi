<?php
declare(strict_types=1);

use Tinker\Enum\PaymentStatus;
use Tinker\Exception\FeatureNotSupportedException;
use Tinker\Model\DTO\InitiatePaymentRequest;
use Tinker\Model\DTO\QueryPaymentRequest;
use Tinker\TinkerPayments;

$client = new TinkerPayments(getenv('TINKER_PUBLIC_KEY'), getenv('TINKER_SECRET_KEY'), baseUrl: getenv('TINKER_BASE_URL') ?: null);
$tx = $client->transactions();

foreach ($tx->capabilities('KES', 'KE')['providers'] as $p) {
    if ('futurepay' === $p['gateway']) {
        echo 'capabilities ', $p['gateway'], ' refund=', $p['capabilities']['refund'], "\n";
    }
}

$started = $tx->initiate(new InitiatePaymentRequest(100.0, 'KES', 'futurepay', 'ORDER-2', 'https://example.com/return'));
echo 'initiated ', $started->getInitiationData()->paymentReference, ' ', PaymentStatus::text($started->status), "\n";

foreach (['PAY-future1', 'PAY-done', 'PAY-new'] as $reference) {
    $status = PaymentStatus::text($tx->query(new QueryPaymentRequest($reference, 'futurepay'))->status);
    $settled = in_array($status, ['success', 'reversed', 'failed', 'cancelled'], true);
    echo $reference, ' ', $status, $settled ? '' : ' keep waiting', "\n";
}

try {
    $tx->initiate(new InitiatePaymentRequest(100.0, 'KES', 'mpesa', 'ORDER-1', 'https://example.com/return', customerPhone: '+254712345678', paymentMethod: 'apple_pay'));
} catch (FeatureNotSupportedException $error) {
    echo 'unsupported ', $error->getGateway(), ' ', $error->getFeature(), ' ', implode(',', $error->getAlternatives()), "\n";
}
