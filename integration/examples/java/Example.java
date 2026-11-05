import co.ke.tinker.Payments;
import co.ke.tinker.enums.PaymentStatus;
import co.ke.tinker.exception.FeatureNotSupportedException;
import co.ke.tinker.model.Transaction;
import co.ke.tinker.model.dto.InitiatePaymentRequestDto;
import co.ke.tinker.model.dto.QueryPaymentRequestDto;
import co.ke.tinker.model.lifecycle.ProviderCapability;

public class Example {
    public static void main(String[] args) {
        Payments client = new Payments(System.getenv("TINKER_PUBLIC_KEY"), System.getenv("TINKER_SECRET_KEY"), null, System.getenv("TINKER_BASE_URL"));

        for (ProviderCapability p : client.transactions().capabilities("KES", "KE").getProviders()) {
            if (p.getGateway().equals("futurepay")) {
                System.out.println("capabilities " + p.getGateway() + " refund=" + p.getCapabilities().get("refund"));
            }
        }

        Transaction started = client.transactions().initiate(new InitiatePaymentRequestDto(100.0, "KES", "futurepay", "ORDER-2", "https://example.com/return"));
        System.out.println("initiated " + started.getInitiationData().getPaymentReference() + " " + started.getStatusValue());

        for (String reference : new String[] {"PAY-future1", "PAY-done", "PAY-new"}) {
            Transaction found = client.transactions().query(new QueryPaymentRequestDto(reference, "futurepay"));
            boolean settled = found.getStatus() == PaymentStatus.SUCCESS || found.getStatus() == PaymentStatus.REVERSED
                    || found.getStatus() == PaymentStatus.FAILED || found.getStatus() == PaymentStatus.CANCELLED;
            System.out.println(reference + " " + found.getStatusValue() + (settled ? "" : " keep waiting"));
        }

        try {
            client.transactions().initiate(new InitiatePaymentRequestDto(100.0, "KES", "mpesa", "ORDER-1", "https://example.com/return", "+254712345678", null, null, null, "apple_pay"));
        } catch (FeatureNotSupportedException error) {
            System.out.println("unsupported " + error.getGateway() + " " + error.getFeature() + " " + String.join(",", error.getAlternatives()));
        }
    }
}
