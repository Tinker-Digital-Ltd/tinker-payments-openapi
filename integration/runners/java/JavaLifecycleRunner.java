import co.ke.tinker.Payments;
import co.ke.tinker.exception.ApiException;
import co.ke.tinker.model.dto.InitiatePaymentRequestDto;
import co.ke.tinker.model.dto.QueryPaymentRequestDto;
import co.ke.tinker.model.lifecycle.*;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.file.Path;
import java.net.URI;
import java.util.Map;

/** Runs the published client against the disposable local backend harness. */
public final class JavaLifecycleRunner {
    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        JsonNode fixture = mapper.readTree(Path.of(System.getenv("TINKER_LOCAL_FIXTURE")).toFile());
        URI server = URI.create(fixture.path("url").asText());
        require("http".equals(server.getScheme()) && ("127.0.0.1".equals(server.getHost()) || "localhost".equals(server.getHost())), "Only the local simulated test server is allowed");
        Payments client = new Payments("public", "secret", null, server.toString());
        if ("verify".equals(System.getenv("TINKER_LOCAL_STAGE"))) {
            require(client.payouts().get(fixture.path("payout_id").asText()).status == PayoutStatus.PAID, "withdrawal was not paid");
            require(client.payouts().get(fixture.path("rejected_payout_id").asText()).status == PayoutStatus.REJECTED, "withdrawal was not rejected");
            System.out.println("{}");
            return;
        }
        String payment = fixture.path("paid_payment_id").asText();
        RefundRequest refund = new RefundRequest(RefundReason.REQUESTED_BY_CUSTOMER);
        refund.amount = 100.0;
        RefundResult requested = client.transactions().refund(payment, refund, "refund");
        RefundResult replay = client.transactions().refund(payment, refund, "refund");
        require(requested.refund.status == RefundStatus.PENDING_REVIEW, "refund acceptance falsely completed");
        require(Boolean.TRUE.equals(replay.replayed) && requested.refund.id.equals(replay.refund.id), "refund replay changed identity");
        require(client.transactions().refunds(payment).refunds.stream().anyMatch(row -> row.id.equals(requested.refund.id)), "refund missing from history");
        require(client.transactions().getRefund(payment, requested.refund.id).id.equals(requested.refund.id), "refund get failed");

        String destination = fixture.path("payout_method_id").asText();
        require(client.payouts().methods().stream().anyMatch(row -> destination.equals(row.id) && Boolean.TRUE.equals(row.isVerified) && row.maskedDestination != null), "verified masked destination missing");
        PayoutQuoteRequest quoteRequest = new PayoutQuoteRequest(destination, 100.0);
        quoteRequest.currency = "JPY";
        PayoutQuote quote = client.payouts().quote(quoteRequest);
        require(quote.feeAmount == 2.0 && quote.netAmount == 98.0, "gross/fee/net quote mismatch");
        PayoutRequest body = new PayoutRequest(destination, 100.0, "JPY", quote.feeAmount);
        PayoutResult payout = client.payouts().requestPayout(body, "payout");
        PayoutResult payoutReplay = client.payouts().requestPayout(body, "payout");
        require(payout.withdrawal.status == PayoutStatus.PENDING_APPROVAL, "withdrawal acceptance falsely completed");
        require(Boolean.TRUE.equals(payoutReplay.replayed) && payout.withdrawal.id.equals(payoutReplay.withdrawal.id), "withdrawal replay changed identity");
        PayoutResult rejected = client.payouts().requestPayout(body, "reject");
        require(client.payouts().list(null).payouts.stream().anyMatch(row -> payout.withdrawal.id.equals(row.id)), "withdrawal missing from list");
        require(client.payouts().get(payout.withdrawal.id).id.equals(payout.withdrawal.id), "withdrawal get failed");

        String unpaid = fixture.path("unpaid_payment_id").asText();
        CancellationResult cancelled = client.transactions().cancelCheckout(unpaid, new CancellationRequest("Customer left checkout"), "cancel");
        require(cancelled.cancellation.status == CancellationStatus.CANCELLED, "provider cancellation not confirmed");
        require(client.transactions().cancellations(unpaid).cancellations.stream().anyMatch(row -> row.id.equals(cancelled.cancellation.id)), "cancellation missing from history");
        require(client.transactions().getCancellation(unpaid, cancelled.cancellation.id).status == CancellationStatus.CANCELLED, "cancellation get failed");
        try {
            client.transactions().cancelCheckout(fixture.path("unsupported_payment_id").asText(), new CancellationRequest("Customer left checkout"), "unsupported");
            throw new AssertionError("unsupported cancellation was accepted");
        } catch (ApiException error) {
            require(error.getHttpStatus() == 422 && "FEATURE_NOT_SUPPORTED".equals(error.getErrorCode()), "unsupported error lost status/code");
            JsonNode details = mapper.valueToTree(error.getDetails());
            require("paystack".equals(details.at("/error/details/gateway").asText()) && "checkout_cancellation".equals(details.at("/error/details/feature").asText()), "unsupported error lost gateway/feature");
        }
        CancellationResult unknown = client.transactions().cancelCheckout(fixture.path("unknown_payment_id").asText(), new CancellationRequest("Customer left checkout"), "unknown");
        require(unknown.cancellation.status == CancellationStatus.OUTCOME_UNKNOWN, "timeout falsely confirmed cancellation");
        ProviderCapability futurepay = client.transactions().capabilities(null, null).providers.stream().filter(p -> "futurepay".equals(p.gateway)).findFirst().orElseThrow();
        require("native".equals(futurepay.capabilities.get("pay_checkout")) && "unavailable".equals(futurepay.capabilities.get("checkout_cancellation")), "futurepay capabilities wrong");
        require("fp-1".equals(client.transactions().initiate(new InitiatePaymentRequestDto(100.0, "KES", "futurepay", "local-futurepay", "https://example.com/return")).getInitiationData().getPaymentReference()), "futurepay initiate failed");
        require(client.transactions().query(new QueryPaymentRequestDto("fp-1", "futurepay")).isSuccessful(), "futurepay query failed");
        System.out.println(mapper.writeValueAsString(Map.of("refund_id", requested.refund.id, "payout_id", payout.withdrawal.id, "rejected_payout_id", rejected.withdrawal.id)));
    }
}
