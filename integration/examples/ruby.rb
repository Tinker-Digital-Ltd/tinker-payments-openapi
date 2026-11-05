require 'tinker'

client = Tinker::Payments.new(api_public_key: ENV['TINKER_PUBLIC_KEY'], api_secret_key: ENV['TINKER_SECRET_KEY'], base_url: ENV['TINKER_BASE_URL'])
tx = client.transactions

tx.capabilities(currency: 'KES', country: 'KE')['providers'].each do |p|
  puts "capabilities #{p['gateway']} refund=#{p['capabilities']['refund']}" if p['gateway'] == 'futurepay'
end

dto = Tinker::Model::Dto
started = tx.initiate(dto::InitiatePaymentRequestDto.new(amount: 100.0, currency: 'KES', gateway: 'futurepay', merchant_reference: 'ORDER-2', return_url: 'https://example.com/return'))
puts "initiated #{started.initiation_data.payment_reference} #{started.status}"

%w[PAY-future1 PAY-done PAY-new].each do |reference|
  status = tx.query(dto::QueryPaymentRequestDto.new(payment_reference: reference, gateway: 'futurepay')).status
  settled = %w[success reversed failed cancelled].include?(status)
  puts "#{reference} #{status}#{settled ? '' : ' keep waiting'}"
end

begin
  tx.initiate(dto::InitiatePaymentRequestDto.new(amount: 100.0, currency: 'KES', gateway: 'mpesa', merchant_reference: 'ORDER-1', return_url: 'https://example.com/return', customer_phone: '+254712345678', payment_method: 'apple_pay'))
rescue Tinker::Exception::FeatureNotSupportedException => e
  puts "unsupported #{e.gateway} #{e.feature} #{e.alternatives.join(',')}"
end
