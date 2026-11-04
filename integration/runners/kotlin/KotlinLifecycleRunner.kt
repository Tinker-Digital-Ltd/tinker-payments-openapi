import co.ke.tinker.Payments
import co.ke.tinker.exception.ApiException
import co.ke.tinker.model.dto.InitiatePaymentRequestDto
import co.ke.tinker.model.dto.QueryPaymentRequestDto
import co.ke.tinker.model.lifecycle.CancellationRequest
import co.ke.tinker.model.lifecycle.CancellationStatus
import co.ke.tinker.model.lifecycle.PayoutQuoteRequest
import co.ke.tinker.model.lifecycle.PayoutRequest
import co.ke.tinker.model.lifecycle.PayoutStatus
import co.ke.tinker.model.lifecycle.RefundReason
import co.ke.tinker.model.lifecycle.RefundRequest
import co.ke.tinker.model.lifecycle.RefundStatus
import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import java.io.File
import java.net.URI

/** Uses the actual Kotlin SDK against a disposable local backend. */
fun main() {
    val mapper = jacksonObjectMapper()
    val fixture = mapper.readTree(File(requireNotNull(System.getenv("TINKER_LOCAL_FIXTURE"))))
    val server = URI.create(fixture.path("url").asText())
    check(server.scheme == "http" && server.host in listOf("127.0.0.1", "localhost")) { "Only the local simulated test server is allowed" }
    val client = Payments("public", "secret", baseUrl = server.toString())
    if (System.getenv("TINKER_LOCAL_STAGE") == "verify") {
        check(client.payouts().get(fixture.path("payout_id").asText()).status == PayoutStatus.PAID)
        check(client.payouts().get(fixture.path("rejected_payout_id").asText()).status == PayoutStatus.REJECTED)
        println("{}")
        return
    }
    val payment = fixture.path("paid_payment_id").asText()
    val refundBody = RefundRequest(amount = 100.0, reason = RefundReason.REQUESTED_BY_CUSTOMER)
    val requested = client.transactions().refund(payment, refundBody, "refund")
    val replay = client.transactions().refund(payment, refundBody, "refund")
    check(requested.refund.status == RefundStatus.PENDING_REVIEW)
    check(replay.replayed && requested.refund.id == replay.refund.id)
    check(client.transactions().refunds(payment).refunds.any { it.id == requested.refund.id })
    check(client.transactions().getRefund(payment, requested.refund.id).id == requested.refund.id)

    val destination = fixture.path("payout_method_id").asText()
    check(client.payouts().methods().any { it.id == destination && it.isVerified && it.maskedDestination.isNotEmpty() })
    val quote = client.payouts().quote(PayoutQuoteRequest(destination, 100.0, "JPY"))
    check(quote.feeAmount == 2.0 && quote.netAmount == 98.0)
    val body = PayoutRequest(destination, 100.0, "JPY", quote.feeAmount)
    val payout = client.payouts().requestPayout(body, "payout")
    val payoutReplay = client.payouts().requestPayout(body, "payout")
    check(payout.withdrawal.status == PayoutStatus.PENDING_APPROVAL)
    check(payoutReplay.replayed && payout.withdrawal.id == payoutReplay.withdrawal.id)
    val rejected = client.payouts().requestPayout(body, "reject")
    check(client.payouts().list().payouts.any { it.id == payout.withdrawal.id })
    check(client.payouts().get(payout.withdrawal.id).id == payout.withdrawal.id)

    val unpaid = fixture.path("unpaid_payment_id").asText()
    val cancelled = client.transactions().cancelCheckout(unpaid, CancellationRequest("Customer left checkout"), "cancel")
    check(cancelled.cancellation.status == CancellationStatus.CANCELLED)
    check(client.transactions().cancellations(unpaid).cancellations.any { it.id == cancelled.cancellation.id })
    check(client.transactions().getCancellation(unpaid, cancelled.cancellation.id).status == CancellationStatus.CANCELLED)
    try {
        client.transactions().cancelCheckout(fixture.path("unsupported_payment_id").asText(), CancellationRequest("Customer left checkout"), "unsupported")
        error("Unsupported cancellation was accepted")
    } catch (error: ApiException) {
        check(error.httpStatus == 422 && error.errorCode == "FEATURE_NOT_SUPPORTED")
        val details = mapper.valueToTree<com.fasterxml.jackson.databind.JsonNode>(error.details)
        check(details.at("/error/details/gateway").asText() == "paystack")
        check(details.at("/error/details/feature").asText() == "checkout_cancellation")
    }
    val unknown = client.transactions().cancelCheckout(fixture.path("unknown_payment_id").asText(), CancellationRequest("Customer left checkout"), "unknown")
    check(unknown.cancellation.status == CancellationStatus.OUTCOME_UNKNOWN)
    val futurepay = client.transactions().capabilities().providers.first { it.gateway == "futurepay" }
    check(futurepay.capabilities["pay_checkout"] == "native" && futurepay.capabilities["checkout_cancellation"] == "unavailable")
    check(client.transactions().initiate(InitiatePaymentRequestDto(100.0, "KES", "futurepay", "local-futurepay", "https://example.com/return")).initiationData?.paymentReference == "fp-1")
    check(client.transactions().query(QueryPaymentRequestDto("fp-1", "futurepay")).isSuccessful)
    println(mapper.writeValueAsString(mapOf("refund_id" to requested.refund.id, "payout_id" to payout.withdrawal.id, "rejected_payout_id" to rejected.withdrawal.id)))
}
