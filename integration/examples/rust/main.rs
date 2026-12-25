use std::env;

use tinker_payments::model::{InitiatePaymentRequest, PaymentStatus, QueryPaymentRequest};
use tinker_payments::{Error, Payments, Result};

#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<()> {
    let key = |name: &str| env::var(name).unwrap_or_default();
    let client = Payments::with_base_url(
        key("TINKER_PUBLIC_KEY"),
        key("TINKER_SECRET_KEY"),
        &key("TINKER_BASE_URL"),
    );
    let tx = client.transactions();

    for provider in tx.capabilities(Some("KES"), Some("KE")).await?.providers {
        if provider.gateway.as_str() == "futurepay" {
            let refund = &provider.capabilities["refund"];
            println!("capabilities {} refund={refund}", provider.gateway);
        }
    }

    let order = |gateway: &str, reference: &str| InitiatePaymentRequest {
        amount: 100.0,
        currency: "KES".into(),
        gateway: Some(gateway.into()),
        merchant_reference: reference.into(),
        return_url: "https://example.com/return".into(),
        ..Default::default()
    };
    let started = tx.initiate(&order("futurepay", "ORDER-2"), None).await?;
    let initiation = started.initiation_data.unwrap_or_default();
    println!("initiated {} {}", initiation.payment_reference, started.status);

    for reference in ["PAY-future1", "PAY-done", "PAY-new"] {
        let request = QueryPaymentRequest {
            payment_reference: reference.into(),
            gateway: "futurepay".into(),
        };
        match tx.query(&request).await?.status {
            status @ (PaymentStatus::Success
            | PaymentStatus::Reversed
            | PaymentStatus::Failed
            | PaymentStatus::Cancelled) => println!("{reference} {status}"),
            status => println!("{reference} {status} keep waiting"),
        }
    }

    let wallet = InitiatePaymentRequest {
        customer_phone: Some("+254712345678".into()),
        payment_method: Some("apple_pay".into()),
        ..order("mpesa", "ORDER-1")
    };
    if let Err(Error::FeatureNotSupported(refused)) = tx.initiate(&wallet, None).await {
        let alternatives = refused.alternatives.join(",");
        println!("unsupported {} {} {alternatives}", refused.gateway, refused.feature);
    }
    Ok(())
}
