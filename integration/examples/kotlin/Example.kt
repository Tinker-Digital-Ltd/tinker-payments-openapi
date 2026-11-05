import co.ke.tinker.Payments
import co.ke.tinker.enums.PaymentStatus
import co.ke.tinker.exception.FeatureNotSupportedException
import co.ke.tinker.model.dto.InitiatePaymentRequestDto
import co.ke.tinker.model.dto.QueryPaymentRequestDto

fun main() {
    val client = Payments(System.getenv("TINKER_PUBLIC_KEY"), System.getenv("TINKER_SECRET_KEY"), baseUrl = System.getenv("TINKER_BASE_URL"))
    val tx = client.transactions()

    for (p in tx.capabilities("KES", "KE").providers.filter { it.gateway == "futurepay" }) {
        println("capabilities ${p.gateway} refund=${p.capabilities["refund"]}")
    }

    val started = tx.initiate(InitiatePaymentRequestDto(100.0, "KES", "futurepay", "ORDER-2", "https://example.com/return"))
    println("initiated ${started.initiationData?.paymentReference} ${started.rawStatus}")

    for (reference in listOf("PAY-future1", "PAY-done", "PAY-new")) {
        val found = tx.query(QueryPaymentRequestDto(reference, "futurepay"))
        val settled = found.status in listOf(PaymentStatus.SUCCESS, PaymentStatus.REVERSED, PaymentStatus.FAILED, PaymentStatus.CANCELLED)
        println("$reference ${found.rawStatus}${if (settled) "" else " keep waiting"}")
    }

    try {
        tx.initiate(InitiatePaymentRequestDto(100.0, "KES", "mpesa", "ORDER-1", "https://example.com/return", customerPhone = "+254712345678", paymentMethod = "apple_pay"))
    } catch (error: FeatureNotSupportedException) {
        println("unsupported ${error.gateway} ${error.feature} ${error.alternatives.joinToString(",")}")
    }
}
