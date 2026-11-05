const { TinkerPayments, errors } = require('tinker-payments-node-sdk');

const client = new TinkerPayments(process.env.TINKER_PUBLIC_KEY, process.env.TINKER_SECRET_KEY, { baseUrl: process.env.TINKER_BASE_URL });
const tx = client.transactions();

(async () => {
  const { providers } = await tx.capabilities('KES', 'KE');
  for (const p of providers.filter((p) => p.gateway === 'futurepay')) {
    console.log('capabilities', p.gateway, 'refund=' + p.capabilities.refund);
  }

  const started = await tx.initiate({ amount: 100, currency: 'KES', gateway: 'futurepay', merchantReference: 'ORDER-2', returnUrl: 'https://example.com/return' });
  console.log('initiated', started.initiationData.paymentReference, started.status);

  for (const reference of ['PAY-future1', 'PAY-done', 'PAY-new']) {
    const found = await tx.query({ reference, gateway: 'futurepay' });
    const settled = ['success', 'reversed', 'failed', 'cancelled'].includes(found.status);
    console.log(reference, found.status + (settled ? '' : ' keep waiting'));
  }

  try {
    await tx.initiate({ amount: 100, currency: 'KES', gateway: 'mpesa', merchantReference: 'ORDER-1', returnUrl: 'https://example.com/return', customerPhone: '+254712345678', paymentMethod: 'apple_pay' });
  } catch (error) {
    if (!(error instanceof errors.FeatureNotSupportedError)) throw error;
    console.log('unsupported', error.gateway, error.feature, error.alternatives.join(','));
  }
})();
